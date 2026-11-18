"""Real PostgreSQL acceptance only; skips explicitly when no isolated server exists."""
import os
import shutil
import subprocess
import sys
from uuid import uuid4

from alembic import command
import pytest
from sqlalchemy import inspect, select

from app.models.account_lifecycle import AccountLifecycle
from app.models.stored_file import StoredFile
from app.repositories.user_repository import UserRepository
from app.storage.file_inventory import publish_file, recover_owner_files
from tests.qa.test_durable_account_erasure import (
    test_concurrent_write_and_delete_both_orderings as verify_ordering,
    test_original_independent_process_cannot_retrieve_or_republish as verify_stale,
    test_restart_and_stale_json_are_not_imported_or_rewritten as verify_restart,
    test_process_crash_after_fence_is_fail_closed_and_retryable as verify_fence_crash,
    test_final_database_failure_keeps_committed_fence_and_allows_retry as verify_commit_failure,
    delete_account,
)
from tests.qa.test_file_inventory import WORKER


def migrate(case):
    command.upgrade(case[5], '0011')
    # Existing account before fence migration must be seeded by actual 0012.
    owner = uuid4()
    from app.models.user import User
    with case[2].begin() as conn:
        conn.execute(User.__table__.insert().values(id=owner, email=f'{owner}@example.test',
            password_hash='synthetic', display_name='Synthetic', is_active=True))
    command.upgrade(case[5], '0012')
    with case[3]() as session:
        assert session.get(AccountLifecycle, owner).state == 'active'
    command.upgrade(case[5], '0013')
    assert {'stored_files', 'private_rag_documents', 'account_lifecycle'} <= set(inspect(case[2]).get_table_names())
    with case[3]() as session:
        other = UserRepository(session).create('other@example.test', 'synthetic', 'Synthetic').id
    return owner, other


def test_postgres_migrations_inventory_and_account_deletion(postgres_case):
    owner, other = migrate(postgres_case)
    _, _, _, factory, root, _ = postgres_case
    a = publish_file(owner, f'clothing-items/{owner}/a.jpg', b'synthetic')
    b = publish_file(other, f'user-avatars/{other}/b.jpg', b'synthetic')
    delete_account(factory, owner)
    with factory() as session:
        assert session.get(StoredFile, a).state == 'deleted'
        assert session.get(StoredFile, b).state == 'available'
    assert not (root / f'clothing-items/{owner}/a.jpg').exists()
    assert (root / f'user-avatars/{other}/b.jpg').exists()


@pytest.mark.parametrize('ordering', ['write_first', 'delete_first'])
def test_postgres_independent_process_rag_orderings(postgres_case, ordering):
    owner, other = migrate(postgres_case)
    _, url, _, factory, root, _ = postgres_case
    verify_ordering((url, factory, owner, other, root.parent / 'shared.json'), ordering)


def test_postgres_stale_independent_process_cannot_republish(postgres_case):
    owner, other = migrate(postgres_case)
    _, url, _, factory, root, _ = postgres_case
    verify_stale((url, factory, owner, other, root.parent / 'shared.json'))


@pytest.mark.parametrize('scenario', ['restart', 'fence_crash', 'commit_failure'])
def test_postgres_account_restart_and_failed_finalization(postgres_case, monkeypatch, scenario):
    owner, other = migrate(postgres_case)
    _, url, _, factory, root, _ = postgres_case
    shared = (url, factory, owner, other, root.parent / 'shared.json')
    if scenario == 'restart':
        verify_restart(shared)
    elif scenario == 'fence_crash':
        verify_fence_crash(shared)
    else:
        verify_commit_failure(shared, monkeypatch)


def test_postgres_inventory_downgrade_preserves_evidence(postgres_case):
    owner, _ = migrate(postgres_case)
    _, _, engine, factory, _, config = postgres_case
    file_id = publish_file(owner, f'clothing-items/{owner}/evidence.jpg', b'synthetic')
    delete_account(factory, owner)
    with pytest.raises(RuntimeError, match='Unsafe downgrade'):
        command.downgrade(config, '0012')
    with factory() as session:
        assert session.get(AccountLifecycle, owner).state == 'deleted'
        assert session.get(StoredFile, file_id).state == 'deleted'
    assert {'stored_files', 'private_rag_documents', 'account_lifecycle'} <= set(inspect(engine).get_table_names())


def test_postgres_lifecycle_downgrade_preserves_evidence(postgres_case):
    _, _, engine, factory, _, config = postgres_case
    command.upgrade(config, '0012')
    owner = uuid4()
    with factory.begin() as session:
        session.add(AccountLifecycle(user_id=owner, generation=1, state='deleted'))
    with pytest.raises(RuntimeError, match='Unsafe downgrade'):
        command.downgrade(config, '0011')
    with factory() as session:
        assert session.get(AccountLifecycle, owner).state == 'deleted'
    assert {'private_rag_documents', 'account_lifecycle'} <= set(inspect(engine).get_table_names())


@pytest.mark.parametrize('action,exit_code', [('write_crash', 23), ('unlink_crash', 24), ('delete_crash', 25)])
def test_postgres_file_process_crash_and_recovery(postgres_case, action, exit_code):
    owner, _ = migrate(postgres_case)
    _, url, _, factory, root, _ = postgres_case
    if action != 'write_crash':
        publish_file(owner, f'clothing-items/{owner}/synthetic.jpg', b'synthetic')
    result = subprocess.run([sys.executable, '-c', WORKER, str(root), str(owner), action],
        env=dict(os.environ, DATABASE_URL=url), capture_output=True, timeout=15)
    assert result.returncode == exit_code
    assert recover_owner_files(owner) == 1
    assert recover_owner_files(owner) == 0
    assert not (root / f'clothing-items/{owner}/synthetic.jpg').exists()
    with factory() as session:
        assert list(session.scalars(select(StoredFile.state).where(StoredFile.owner_id == owner))) == ['deleted']


def test_postgres_synthetic_dump_restore_requires_newer_erasure_authority(postgres_case):
    from deploy.restore_guard import RestoreBlocked, require_restore_authority
    if not shutil.which('pg_dump') or not shutil.which('pg_restore'):
        pytest.skip('BLOCKED: PostgreSQL dump/restore tools unavailable')
    owner, _ = migrate(postgres_case)
    sandbox, url, _, factory, root, _ = postgres_case
    publish_file(owner, f'clothing-items/{owner}/synthetic.jpg', b'synthetic')
    from sqlalchemy.engine import make_url
    def env_for(target):
        target = make_url(target)
        return dict(os.environ, PGHOST=target.host, PGPORT=str(target.port or 5432),
                    PGUSER=target.username, PGPASSWORD=target.password or '', PGDATABASE=target.database)
    backup = root.parent / 'synthetic.dump'
    subprocess.run(['pg_dump', '--format=custom', '--file', str(backup)], env=env_for(url),
                   capture_output=True, check=True, timeout=30)
    delete_account(factory, owner)
    restored_url = sandbox.create()
    subprocess.run(['pg_restore', '--exit-on-error', '--no-owner', '--dbname', make_url(restored_url).database,
                    str(backup)], env=env_for(restored_url), capture_output=True, check=True, timeout=30)
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session
    restored = create_engine(restored_url, hide_parameters=True)
    try:
        with Session(restored) as session:
            # Demonstrate resurrection in the raw backup, NOT successful erasure.
            assert session.get(AccountLifecycle, owner).state == 'active'
        with pytest.raises(RestoreBlocked, match='durable_deletion_journal_unavailable'):
            require_restore_authority()
    finally:
        restored.dispose()


@pytest.mark.parametrize('ordering', ['write_first', 'delete_first'])
def test_postgres_independent_upload_and_deletion(postgres_case, monkeypatch, ordering):
    from tests.qa.test_historical_erasure_task6 import (
        test_independent_filesystem_writer_serializes_with_deletion as verify,
    )
    owner, other = migrate(postgres_case)
    _, url, _, factory, root, _ = postgres_case
    verify((url, factory, owner, other, root.parent / 'shared.json'), monkeypatch, ordering)
