"""New-file inventory only: synthetic storage and isolated relational databases."""
from sqlalchemy import inspect


def test_new_file_has_durable_inventory_before_return(primary_user, db_session, tmp_path, monkeypatch):
    import app.utils.clothing_item_image_storage as storage
    monkeypatch.setattr(storage, 'get_uploads_root', lambda: tmp_path / 'uploads')
    storage.save_clothing_item_image(primary_user.id, 'synthetic.jpg', b'synthetic')
    assert 'stored_files' in inspect(db_session.get_bind()).get_table_names(), 'Upload has no durable ownership inventory'

import importlib.util
import os
from pathlib import Path
import subprocess
import sys

import pytest
from sqlalchemy import select

from app.ai.cache.durable_erasure import begin_erasure
from app.api.uploads import serve_upload
from app.config.settings import settings
from app.models.stored_file import StoredFile
from app.models.account_lifecycle import AccountLifecycle
from app.storage.file_inventory import (
    FileReconciliationError, publish_file, recover_owner_files,
    request_file_deletion, tracked_file_available,
)
from tests.qa.test_durable_account_erasure import shared as shared
from tests.qa.test_durable_account_erasure import delete_account


@pytest.fixture
def files(shared, monkeypatch):
    import app.utils.clothing_item_image_storage as storage
    url, factory, owner, other, legacy = shared
    root = legacy.parent / 'uploads'
    monkeypatch.setattr(storage, 'get_uploads_root', lambda: root)
    return url, factory, owner, other, root


def key(owner, filename='synthetic.jpg', purpose='garment'):
    return ('user-avatars' if purpose == 'avatar' else 'clothing-items') + f'/{owner}/{filename}'


def get_row(factory, file_id):
    with factory() as session:
        return session.get(StoredFile, file_id)


@pytest.mark.parametrize('purpose', ['garment', 'avatar'])
def test_successful_publication_has_immutable_owned_metadata(files, purpose):
    _, factory, owner, _, root = files
    storage_key = key(owner, purpose=purpose)
    file_id = publish_file(owner, storage_key, b'synthetic')
    row = get_row(factory, file_id)
    assert row.id == file_id and row.owner_id == owner and row.storage_key == storage_key
    assert row.purpose == purpose and row.provenance == 'authenticated_upload'
    assert row.created_at and row.available_at and row.state == 'available'
    assert row.deleted_at is None and row.attempts == 0
    assert tracked_file_available(root / storage_key)
    from app.core.exceptions import InvalidImageReferenceError
    with pytest.raises(InvalidImageReferenceError):
        publish_file(owner, storage_key, b'different')
    assert get_row(factory, file_id).id == file_id
    assert (root / storage_key).read_bytes() == b'synthetic'


def test_intent_is_committed_before_any_bytes_and_pending_is_not_served(files, monkeypatch):
    import app.storage.file_inventory as module
    _, factory, owner, _, root = files
    storage_key = key(owner)
    original = module._write_bytes
    def check(path, content):
        with factory() as session:
            row = session.scalar(select(StoredFile).where(StoredFile.storage_key == storage_key))
            assert row and row.state == 'pending'
        original(path, content)
        assert not tracked_file_available(path)
        monkeypatch.setattr(settings, 'allow_public_uploads', True)
        from fastapi import HTTPException
        with pytest.raises(HTTPException) as caught:
            serve_upload(storage_key, None, authorization=None)
        assert caught.value.status_code == 404
    monkeypatch.setattr(module, '_write_bytes', check)
    publish_file(owner, storage_key, b'synthetic')
    assert tracked_file_available(root / storage_key)


def test_failed_partial_upload_is_tracked_and_recoverable(files, monkeypatch):
    import app.storage.file_inventory as module
    _, factory, owner, other, root = files
    other_id = publish_file(other, key(other), b'other')
    def partial(path, _):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b'partial synthetic')
        raise OSError('synthetic write failure')
    monkeypatch.setattr(module, '_write_bytes', partial)
    with pytest.raises(OSError):
        publish_file(owner, key(owner), b'synthetic')
    with factory() as session:
        row = session.scalar(select(StoredFile).where(StoredFile.owner_id == owner))
        assert row.state == 'pending'
        file_id = row.id
    assert not tracked_file_available(root / key(owner))
    assert recover_owner_files(owner) == 1
    assert get_row(factory, file_id).state == 'deleted'
    assert not (root / key(owner)).exists()
    assert recover_owner_files(owner) == 0
    assert get_row(factory, other_id).state == 'available'
    assert (root / key(other)).read_bytes() == b'other'


WORKER = r'''
import os,sys
from pathlib import Path
from uuid import UUID
import app.utils.clothing_item_image_storage as storage
import app.storage.file_inventory as inventory
from app.ai.cache.durable_erasure import session_factory
from app.services.auth_service import AuthService
from app.repositories.user_repository import UserRepository
storage.get_uploads_root=lambda:Path(sys.argv[1])
owner=UUID(sys.argv[2]); action=sys.argv[3]; key='clothing-items/'+str(owner)+'/synthetic.jpg'
if action=='write_crash':
 original=inventory._write_bytes
 def crash(path,content):
  original(path,content);os._exit(23)
 inventory._write_bytes=crash
 inventory.publish_file(owner,key,b'synthetic crash')
elif action=='unlink_crash':
 inventory.request_file_deletion(key,owner)
 inventory._sync_directory=lambda _:os._exit(24)
 inventory.recover_owner_files(owner)
elif action=='delete_crash':
 storage.delete_user_image_files=lambda _:os._exit(25)
 with session_factory()() as session:
  repo=UserRepository(session);AuthService(repo).delete_account(repo.get_by_id(owner))
elif action=='recover':
 print(inventory.recover_owner_files(owner),flush=True)
'''


def worker(files, action, expected):
    url, _, owner, _, root = files
    result = subprocess.run([sys.executable, '-c', WORKER, str(root), str(owner), action],
                            env=dict(os.environ, DATABASE_URL=url), capture_output=True, text=True, timeout=12)
    assert result.returncode == expected
    return result.stdout.strip()


def test_hard_crash_after_write_restart_recovery(files):
    _, factory, owner, _, root = files
    worker(files, 'write_crash', 23)
    with factory() as session:
        row = session.scalar(select(StoredFile).where(StoredFile.owner_id == owner))
        assert row.state == 'pending'
        file_id = row.id
    assert (root / key(owner)).exists()
    assert not tracked_file_available(root / key(owner))
    assert worker(files, 'recover', 0) == '1'
    assert worker(files, 'recover', 0) == '0'
    assert get_row(factory, file_id).state == 'deleted'
    assert not (root / key(owner)).exists()


def test_hard_crash_after_unlink_before_completion(files):
    _, factory, owner, _, root = files
    file_id = publish_file(owner, key(owner), b'synthetic')
    worker(files, 'unlink_crash', 24)
    assert get_row(factory, file_id).state == 'delete_pending'
    assert not (root / key(owner)).exists()
    assert worker(files, 'recover', 0) == '1'
    assert get_row(factory, file_id).state == 'deleted'


def test_crash_after_account_fence_then_restart(files):
    _, factory, owner, _, root = files
    file_id = publish_file(owner, key(owner), b'synthetic')
    worker(files, 'delete_crash', 25)
    assert get_row(factory, file_id).state == 'delete_pending'
    with factory() as session:
        assert session.get(AccountLifecycle, owner).state == 'erasing'
    assert not tracked_file_available(root / key(owner))
    assert worker(files, 'recover', 0) == '1'
    delete_account(factory, owner)
    assert get_row(factory, file_id).state == 'deleted'


def test_account_erasure_preserves_inventory_and_other_account(files):
    _, factory, owner, other, root = files
    a = publish_file(owner, key(owner), b'synthetic')
    b = publish_file(other, key(other), b'other')
    delete_account(factory, owner)
    row = get_row(factory, a)
    assert row.owner_id == owner and row.state == 'deleted'
    assert row.deletion_requested_at and row.deleted_at
    assert get_row(factory, b).state == 'available'
    assert not (root / key(owner)).exists() and (root / key(other)).exists()
    assert worker(files, 'recover', 0) == '0'
    from app.core.exceptions import InvalidTokenError
    with pytest.raises(InvalidTokenError):
        publish_file(owner, key(owner, 'late.jpg'), b'late')


def test_unlink_failure_has_safe_durable_progress_then_retry(files, monkeypatch):
    _, factory, owner, _, root = files
    storage_key = key(owner)
    file_id = publish_file(owner, storage_key, b'synthetic')
    request_file_deletion(storage_key, owner)
    original = Path.unlink
    def fail(path, *args, **kwargs):
        if path == root / storage_key:
            raise OSError('SYNTHETIC_PRIVATE_ERROR')
        return original(path, *args, **kwargs)
    monkeypatch.setattr(Path, 'unlink', fail)
    with pytest.raises(FileReconciliationError) as caught:
        recover_owner_files(owner)
    assert str(caught.value) == 'file_cleanup_failed'
    row = get_row(factory, file_id)
    assert row.state == 'delete_pending' and row.attempts == 1 and row.last_error_code == 'file_cleanup_failed'
    assert not tracked_file_available(root / storage_key)
    monkeypatch.setattr(Path, 'unlink', original)
    assert recover_owner_files(owner) == 1
    assert get_row(factory, file_id).attempts == 2
    assert recover_owner_files(owner) == 0


def test_recovery_is_bounded_and_never_discovers_legacy_files(files):
    _, factory, owner, _, root = files
    a = publish_file(owner, key(owner), b'new')
    b = publish_file(owner, key(owner, 'second.jpg'), b'new2')
    legacy = root / key(owner, 'historical-not-in-inventory.jpg')
    legacy.write_bytes(b'synthetic historical: must remain untouched')
    begin_erasure(owner)
    assert recover_owner_files(owner, limit=1) == 1
    assert recover_owner_files(owner, limit=1) == 1
    assert {get_row(factory, a).state, get_row(factory, b).state} == {'deleted'}
    assert legacy.read_bytes() == b'synthetic historical: must remain untouched'


def test_cross_account_and_legacy_path_cannot_be_adopted_or_overwritten(files):
    _, _, owner, other, root = files
    from app.core.exceptions import InvalidImageReferenceError
    with pytest.raises(InvalidImageReferenceError):
        publish_file(owner, key(other), b'attack')
    publish_file(other, key(other), b'other')
    assert request_file_deletion(key(other), owner) is None
    assert (root / key(other)).read_bytes() == b'other'
    legacy = root / key(owner)
    legacy.parent.mkdir(parents=True, exist_ok=True)
    legacy.write_bytes(b'legacy')
    with pytest.raises(InvalidImageReferenceError):
        publish_file(owner, key(owner), b'replacement')
    assert legacy.read_bytes() == b'legacy'


def test_migration_is_additive_and_inventory_survives_user_deletion(files):
    _, factory, owner, _, _ = files  # shared fixture applied actual 0012 and 0013
    schema = inspect(factory.kw['bind'])
    fks = schema.get_foreign_keys('stored_files')
    assert {fk['referred_table'] for fk in fks} == {'account_lifecycle'}
    assert schema.get_unique_constraints('stored_files')
    file_id = publish_file(owner, key(owner), b'synthetic')
    delete_account(factory, owner)
    assert get_row(factory, file_id) is not None
    spec = importlib.util.spec_from_file_location('file_revision_check', 'backend/alembic/versions/0013_stored_file_inventory.py')
    revision = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(revision)
    assert revision.down_revision == '0012'
    with pytest.raises(RuntimeError, match='Unsafe downgrade'):
        revision.downgrade()


@pytest.mark.parametrize('stage', ['intent', 'available'])
def test_database_failure_does_not_publish_untracked_or_available_bytes(files, stage):
    from sqlalchemy import event
    _, factory, owner, _, root = files
    engine = factory.kw['bind']
    def fail(_, __, statement, ___, ____, _____):
        normalized = statement.lower()
        if stage == 'intent' and normalized.startswith('insert into stored_files'):
            raise RuntimeError('synthetic database failure')
        if stage == 'available' and normalized.startswith('update stored_files'):
            raise RuntimeError('synthetic database failure')
    event.listen(engine, 'before_cursor_execute', fail)
    try:
        with pytest.raises(RuntimeError, match='synthetic database failure'):
            publish_file(owner, key(owner), b'synthetic')
    finally:
        event.remove(engine, 'before_cursor_execute', fail)
    if stage == 'intent':
        assert not (root / key(owner)).exists()
        with factory() as session:
            assert session.scalar(select(StoredFile.id)) is None
    else:
        assert (root / key(owner)).exists()
        assert not tracked_file_available(root / key(owner))
        assert recover_owner_files(owner) == 1


def test_targeted_delete_does_not_abort_another_pending_upload(files):
    from app.storage.file_inventory import delete_tracked_file
    from uuid import uuid4
    _, factory, owner, _, _ = files
    publish_file(owner, key(owner), b'synthetic')
    pending_id = uuid4()
    with factory.begin() as session:
        session.add(StoredFile(id=pending_id, owner_id=owner, storage_key=key(owner, 'pending.jpg'),
                    purpose='garment', provenance='authenticated_upload', state='pending'))
    assert delete_tracked_file(key(owner), owner)
    assert get_row(factory, pending_id).state == 'pending'


def test_recovery_wins_before_paused_independent_writer_publishes(files):
    import select as readiness
    url, factory, owner, _, root = files
    code = r'''
import sys
from pathlib import Path
from uuid import UUID
from contextlib import contextmanager
import app.utils.clothing_item_image_storage as storage
import app.storage.file_inventory as inventory
from app.core.exceptions import InvalidImageReferenceError
storage.get_uploads_root=lambda:Path(sys.argv[1])
original=inventory.transaction
phase=0
@contextmanager
def pause(*args, **kwargs):
 global phase
 with original(*args, **kwargs) as session:yield session
 phase+=1
 if phase==1:
  print('intent',flush=True);sys.stdin.readline()
inventory.transaction=pause
try:
 inventory.publish_file(UUID(sys.argv[2]), 'clothing-items/'+sys.argv[2]+'/synthetic.jpg', b'synthetic')
 raise AssertionError('late publication')
except InvalidImageReferenceError:
 print('denied',flush=True)
'''
    p = subprocess.Popen([sys.executable, '-u', '-c', code, str(root), str(owner)],
                         stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         text=True, env=dict(os.environ, DATABASE_URL=url))
    try:
        assert readiness.select([p.stdout], [], [], 10)[0]
        assert p.stdout.readline().strip() == 'intent'
        assert recover_owner_files(owner) == 1
        out, _ = p.communicate('\n', timeout=10)
        assert p.returncode == 0 and out.strip() == 'denied'
        assert not (root / key(owner)).exists()
        with factory() as session:
            assert session.scalar(select(StoredFile.state).where(StoredFile.owner_id == owner)) == 'deleted'
    finally:
        if p.poll() is None:
            p.kill(); p.communicate(timeout=3)
