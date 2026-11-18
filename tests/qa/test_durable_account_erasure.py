"""Independent-process privacy tests; only temporary databases/files, no AI."""
import importlib.util
import json
import os
from pathlib import Path
import select
import subprocess
import sys
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, event, select as sql_select
from sqlalchemy.orm import sessionmaker
from alembic.migration import MigrationContext
from alembic.operations import Operations

from app.database.database import Base
from app.models.account_lifecycle import AccountLifecycle, PrivateRagDocument
from app.repositories.user_repository import UserRepository
from app.services.auth_service import AuthService
from app.ai.rag.vector_store import LocalVectorStore
from app.ai.rag.schemas import IndexedDocument, RagCollection
from app.ai.cache import durable_erasure


def migration():
    path = Path('backend/alembic/versions/0012_account_erasure_and_private_rag.py')
    spec = importlib.util.spec_from_file_location('erasure_revision', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def shared(tmp_path, monkeypatch):
    url = 'sqlite:///' + str(tmp_path/'synthetic.db')
    engine = create_engine(url, connect_args={'timeout': 5, 'check_same_thread': False})
    @event.listens_for(engine, 'connect')
    def configure(conn, _):
        conn.execute('PRAGMA foreign_keys=ON')
        conn.execute('PRAGMA journal_mode=WAL')
    # Apply the actual new migration only to this synthetic DB.
    tables = [t for t in Base.metadata.sorted_tables if t.name not in {'account_lifecycle', 'private_rag_documents', 'stored_files'}]
    Base.metadata.create_all(engine, tables=tables)
    with engine.begin() as conn:
        with Operations.context(MigrationContext.configure(conn)):
            migration().upgrade()
            spec = importlib.util.spec_from_file_location('file_revision', 'backend/alembic/versions/0013_stored_file_inventory.py')
            file_revision = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(file_revision)
            file_revision.upgrade()
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    monkeypatch.setattr(durable_erasure, 'session_factory', lambda: factory)
    with factory() as session:
        repo = UserRepository(session)
        a = repo.create('synthetic-a@example.test', 'synthetic-not-a-real-hash', 'Synthetic A').id
        b = repo.create('synthetic-b@example.test', 'synthetic-not-a-real-hash', 'Synthetic B').id
    path = tmp_path/'legacy.json'
    yield url, factory, a, b, path
    engine.dispose()


def document(owner, name='private'):
    return IndexedDocument(id=name, user_id=owner, collection=RagCollection.WARDROBE_METADATA,
                           text='Synthetic private garment', embedding=(1.0,))


WORKER = r'''
import json,sys
from pathlib import Path
from uuid import UUID
from app.ai.rag.vector_store import LocalVectorStore
from app.ai.rag.schemas import IndexedDocument, RagCollection
from app.ai.cache import durable_erasure
from app.repositories.user_repository import UserRepository
from app.services.auth_service import AuthService
owner=UUID(sys.argv[2])
store=LocalVectorStore(storage_path=Path(sys.argv[1]))
doc=store.get_document('private')
print(json.dumps({'ready':doc is not None}),flush=True)
for line in sys.stdin:
 cmd=line.strip()
 if cmd=='read':
  print(json.dumps({'found':store.get_document('private') is not None}),flush=True)
 elif cmd=='publish':
  store.upsert([doc]);print(json.dumps({'done':True}),flush=True)
 elif cmd.startswith('other:'):
  other=UUID(cmd.split(':',1)[1])
  foreign=IndexedDocument(id='other-new',user_id=other,collection=RagCollection.WARDROBE_METADATA,text='Synthetic other')
  public=IndexedDocument(id='global-new',collection=RagCollection.FASHION_GUIDES,text='Synthetic global')
  store.upsert([doc,foreign,public]);print(json.dumps({'done':True}),flush=True)
 elif cmd=='write_pause':
  import app.ai.rag.private_store as module
  original=module.lock_active
  def pause(session,user_id):
   allowed=original(session,user_id)
   print(json.dumps({'write_locked':allowed}),flush=True)
   sys.stdin.readline()
   return allowed
  module.lock_active=pause
  store.upsert([doc]);print(json.dumps({'written':True}),flush=True)
 elif cmd in ('delete','delete_pause','delete_crash'):
  import app.utils.clothing_item_image_storage as storage
  def cleanup(_):
   if cmd=='delete_crash':
    import os;os._exit(23)
   if cmd=='delete_pause':
    print(json.dumps({'fenced':True}),flush=True);sys.stdin.readline()
  storage.delete_user_image_files=cleanup
  print(json.dumps({'deleting':True}),flush=True)
  with durable_erasure.session_factory()() as session:
   repo=UserRepository(session)
   AuthService(repo).delete_account(repo.get_by_id(owner))
  print(json.dumps({'deleted':True}),flush=True)
 elif cmd=='stop':break
'''


class Worker:
    def __init__(self, url, path, owner):
        self.p = subprocess.Popen([sys.executable, '-u', '-c', WORKER, str(path), str(owner)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            env=dict(os.environ, DATABASE_URL=url, PYTHONPATH='backend:.', DEBUG='false',
                     OLLAMA_BASE_URL='http://127.0.0.1:9', PYTHONDONTWRITEBYTECODE='1'))
        self.ready = self.read()
    def send(self, command):
        self.p.stdin.write(command+'\n');self.p.stdin.flush()
    def read(self):
        assert select.select([self.p.stdout], [], [], 10)[0], 'bounded worker deadline exceeded'
        line = self.p.stdout.readline()
        assert line, 'worker exited unexpectedly'
        return json.loads(line)
    def close(self):
        if self.p.poll() is None:
            self.p.terminate()
        try:
            self.p.wait(timeout=3)
        except subprocess.TimeoutExpired:
            self.p.kill();self.p.wait(timeout=3)
        for stream in (self.p.stdin, self.p.stdout, self.p.stderr):
            stream.close()


def delete_account(factory, owner):
    with factory() as session:
        repo = UserRepository(session)
        AuthService(repo).delete_account(repo.get_by_id(owner))


def test_original_independent_process_cannot_retrieve_or_republish(shared):
    url, factory, owner, other, path = shared
    store = LocalVectorStore(storage_path=path)
    private = document(owner)
    foreign = document(other, 'other')
    public = IndexedDocument(id='global', collection=RagCollection.FASHION_GUIDES, text='Synthetic public guidance')
    store.upsert([private, foreign, public])
    worker = Worker(url, path, owner)
    try:
        assert worker.ready['ready']
        delete_account(factory, owner)
        worker.send('read');assert worker.read() == {'found': False}
        worker.send('publish');assert worker.read()['done']
        assert store.get_document('private') is None
        assert store.get_document('other') == foreign
        assert store.get_document('global') == public
        assert all(row['user_id'] is None for row in json.loads(path.read_text()))
        with factory() as session:
            assert not list(session.scalars(sql_select(PrivateRagDocument).where(PrivateRagDocument.user_id == owner)))
            assert session.get(AccountLifecycle, owner).state == 'deleted'
    finally:
        worker.close()


@pytest.mark.parametrize('ordering', ['write_first', 'delete_first'])
def test_concurrent_write_and_delete_both_orderings(shared, ordering):
    url, factory, owner, _, path = shared
    store = LocalVectorStore(storage_path=path)
    store.upsert([document(owner)])
    writer, deleter = Worker(url, path, owner), Worker(url, path, owner)
    try:
        if ordering == 'write_first':
            writer.send('write_pause');assert writer.read()['write_locked']
            deleter.send('delete');assert deleter.read()['deleting']
            assert not select.select([deleter.p.stdout], [], [], 0.2)[0]
            writer.send('release');assert writer.read()['written']
            assert deleter.read()['deleted']
        else:
            deleter.send('delete_pause');assert deleter.read()['deleting'];assert deleter.read()['fenced']
            writer.send('publish');assert writer.read()['done']
            writer.send('read');assert not writer.read()['found']
            deleter.send('release');assert deleter.read()['deleted']
        writer.send('read');assert not writer.read()['found']
        assert store.get_document('private') is None
    finally:
        writer.close();deleter.close()


def test_restart_and_stale_json_are_not_imported_or_rewritten(shared):
    url, factory, owner, _, path = shared
    private = document(owner)
    original = json.dumps([private.model_dump(mode='json')])
    path.write_text(original)
    # Private legacy content is ignored even before deletion.
    assert LocalVectorStore(storage_path=path).get_document('private') is None
    delete_account(factory, owner)
    worker = Worker(url, path, owner)
    try:
        assert not worker.ready['ready']
        worker.send('read');assert not worker.read()['found']
    finally:
        worker.close()
    store = LocalVectorStore(storage_path=path)
    store._documents[private.id] = private  # adversarial stale in-memory snapshot
    store.upsert([private])
    assert path.read_text() == original  # no cleanup of historical files implied
    with factory() as session:
        assert session.get(AccountLifecycle, owner).state == 'deleted'
        assert session.get(PrivateRagDocument, (owner, private.id)) is None


def test_process_crash_after_fence_is_fail_closed_and_retryable(shared):
    url, factory, owner, _, path = shared
    store = LocalVectorStore(storage_path=path)
    store.upsert([document(owner)])
    worker = Worker(url, path, owner)
    try:
        worker.send('delete_crash');assert worker.read()['deleting']
        assert worker.p.wait(timeout=10) == 23
    finally:
        worker.close()
    with factory() as session:
        assert session.get(AccountLifecycle, owner).state == 'erasing'
        assert UserRepository(session).get_by_id(owner) is not None
    assert store.get_document('private') is None
    store.upsert([document(owner)])
    delete_account(factory, owner)
    with factory() as session:
        assert session.get(AccountLifecycle, owner).state == 'deleted'
        assert UserRepository(session).get_by_id(owner) is None


def test_database_failure_never_falls_back_to_snapshot(shared):
    _, factory, owner, _, path = shared
    from sqlalchemy.exc import OperationalError
    def unavailable():
        raise OperationalError('synthetic', {}, Exception('synthetic unavailable'))
    private = document(owner)
    path.write_text(json.dumps([private.model_dump(mode='json')]))
    store = LocalVectorStore(storage_path=path, session_factory=unavailable)
    for operation in [lambda: store.get_document('private'), lambda: store.upsert([private]),
                      lambda: store.search_lexical(query='Synthetic', top_k=5,
                       allowed_collections=frozenset([RagCollection.WARDROBE_METADATA]), user_id=owner)]:
        with pytest.raises(OperationalError):
            operation()
    with pytest.raises(OperationalError):
        durable_erasure.begin_erasure(owner, unavailable)
    with factory() as session:
        assert session.get(AccountLifecycle, owner).state == 'active'


def test_migration_seeds_existing_users_and_refuses_unsafe_downgrade(tmp_path):
    from app.models.user import User
    engine = create_engine('sqlite:///'+str(tmp_path/'migration.db'))
    Base.metadata.create_all(engine, tables=[User.__table__])
    owner = uuid4()
    with engine.begin() as conn:
        conn.execute(User.__table__.insert().values(id=owner, email='synthetic@example.test',
                     password_hash='synthetic', display_name='Synthetic', is_active=True))
        with Operations.context(MigrationContext.configure(conn)):
            migration().upgrade()
            with pytest.raises(RuntimeError, match='Unsafe downgrade'):
                migration().downgrade()
        assert conn.execute(sql_select(AccountLifecycle.state)).scalar_one() == 'active'
    engine.dispose()


def test_stale_process_unrelated_write_cannot_restore_erased_owner(shared):
    url, factory, owner, other, path = shared
    store = LocalVectorStore(storage_path=path)
    store.upsert([document(owner)])
    worker = Worker(url, path, owner)
    try:
        assert worker.ready['ready']
        delete_account(factory, owner)
        worker.send('other:'+str(other));assert worker.read()['done']
        assert store.get_document('private') is None
        assert store.get_document('other-new').user_id == other
        reloaded = LocalVectorStore(storage_path=path)
        assert reloaded.get_document('global-new').user_id is None
        assert all(row['user_id'] is None for row in json.loads(path.read_text()))
    finally:
        worker.close()


def test_final_database_failure_keeps_committed_fence_and_allows_retry(shared, monkeypatch):
    _, factory, owner, other, path = shared
    from sqlalchemy.exc import OperationalError
    store = LocalVectorStore(storage_path=path)
    store.upsert([document(owner),document(other,'other')])
    with factory() as session:
        repo = UserRepository(session)
        user = repo.get_by_id(owner)
        def fail_commit():
            raise OperationalError('synthetic', {}, Exception('synthetic commit failure'))
        monkeypatch.setattr(session,'commit',fail_commit)
        with pytest.raises(OperationalError):
            AuthService(repo).delete_account(user)
        session.rollback()
    with factory() as session:
        assert session.get(AccountLifecycle,owner).state == 'erasing'
        assert UserRepository(session).get_by_id(owner) is not None
    assert store.get_document('private') is None
    assert store.get_document('other') is not None
    delete_account(factory,owner)
    with factory() as session:
        assert session.get(AccountLifecycle,owner).state == 'deleted'


def test_missing_lifecycle_and_database_outage_deny_cached_snapshots(shared, monkeypatch):
    _, factory, owner, _, _ = shared
    from app.ai.cache.account_erasure import require_snapshot_access
    from app.core.exceptions import InvalidTokenError
    from sqlalchemy.exc import OperationalError
    with pytest.raises(InvalidTokenError):
        require_snapshot_access(uuid4())
    def unavailable():
        raise OperationalError('synthetic', {}, Exception('synthetic unavailable'))
    monkeypatch.setattr(durable_erasure,'session_factory',lambda:unavailable)
    with pytest.raises(OperationalError):
        require_snapshot_access(owner)


def test_fence_transaction_failure_rolls_back_without_starting_file_cleanup(shared, monkeypatch):
    _, factory, owner, _, path = shared
    from sqlalchemy.exc import OperationalError
    import app.utils.clothing_item_image_storage as storage
    store = LocalVectorStore(storage_path=path)
    store.upsert([document(owner)])
    cleanup = []
    monkeypatch.setattr(storage, 'delete_user_image_files', lambda _: cleanup.append(True))
    engine = factory.kw['bind']
    def fail_private_delete(conn, cursor, statement, parameters, context, executemany):
        if statement.startswith('DELETE FROM private_rag_documents'):
            raise OperationalError('synthetic', {}, Exception('synthetic transaction failure'))
    event.listen(engine, 'before_cursor_execute', fail_private_delete)
    try:
        with pytest.raises(OperationalError):
            delete_account(factory, owner)
    finally:
        event.remove(engine, 'before_cursor_execute', fail_private_delete)
    assert not cleanup
    with factory() as session:
        assert session.get(AccountLifecycle, owner).state == 'active'
    assert store.get_document('private') is not None
    delete_account(factory, owner)
    assert store.get_document('private') is None
