"""Synthetic selected-file reconciliation; never scans existing stores."""
import json
import os
import subprocess
import sys
from uuid import uuid4

import pytest
from sqlalchemy import update

from app.ai.rag.historical_erasure import HistoricalErasureError, reconcile_snapshot
from app.ai.rag.vector_store import LocalVectorStore
from app.models.account_lifecycle import AccountLifecycle
from tests.qa.test_durable_account_erasure import shared as shared
from tests.qa.test_durable_account_erasure import document, delete_account


def snapshot(path, *documents):
    path.write_text(json.dumps([d.model_dump(mode='json') for d in documents]))
    return path.read_bytes()


def test_selected_historical_copy_erased_and_other_owner_preserved(shared):
    _, factory, owner, other, path = shared
    before = snapshot(path, document(owner), document(other, 'other'))
    delete_account(factory, owner)
    dry = reconcile_snapshot(path, factory=factory)
    assert dry.removed == 1 and not dry.applied
    assert path.read_bytes() == before
    assert not path.with_name(path.name + '.erasure.lock').exists()
    result = reconcile_snapshot(path, factory=factory, apply=True)
    assert result.removed == 1 and result.retained == 1
    assert json.loads(path.read_text())[0]['user_id'] == str(other)
    assert reconcile_snapshot(path, factory=factory, apply=True).removed == 0


def test_unknown_owner_is_not_erasure_authority(shared):
    _, factory, _, _, path = shared
    before = snapshot(path, document(uuid4()))
    result = reconcile_snapshot(path, factory=factory, apply=True)
    assert result.removed == 0 and result.unresolved == 1
    assert path.read_bytes() == before


def test_interrupted_deletion_retained_until_finalized(shared):
    _, factory, owner, _, path = shared
    before = snapshot(path, document(owner))
    with factory.begin() as session:
        session.execute(update(AccountLifecycle).where(AccountLifecycle.user_id == owner).values(state='erasing'))
    assert reconcile_snapshot(path, factory=factory, apply=True).unresolved == 1
    assert path.read_bytes() == before
    delete_account(factory, owner)
    assert reconcile_snapshot(path, factory=factory, apply=True).removed == 1


def test_database_failure_preserves_snapshot_and_safe_error(shared):
    _, _, owner, _, path = shared
    before = snapshot(path, document(owner))
    def unavailable():
        raise RuntimeError('SYNTHETIC_SECRET_DATABASE_ERROR')
    with pytest.raises(HistoricalErasureError) as caught:
        reconcile_snapshot(path, factory=unavailable, apply=True)
    assert str(caught.value) == 'reconciliation_failed'
    assert caught.value.__suppress_context__
    assert path.read_bytes() == before


@pytest.mark.parametrize('kind', ['symlink', 'hardlink', 'invalid', 'oversize'])
def test_unsafe_or_invalid_snapshot_never_rewritten(shared, kind):
    _, factory, owner, _, path = shared
    original = snapshot(path, document(owner))
    if kind == 'symlink':
        target = path.with_name('target.json')
        path.rename(target)
        path.symlink_to(target)
    elif kind == 'hardlink':
        os.link(path, path.with_name('alias.json'))
    elif kind == 'invalid':
        path.write_text('SYNTHETIC_SECRET_INVALID_JSON')
    before = path.read_bytes()
    with pytest.raises(HistoricalErasureError) as caught:
        reconcile_snapshot(path, factory=factory, apply=True, max_bytes=1 if kind == 'oversize' else 8192)
    assert 'SYNTHETIC_SECRET' not in str(caught.value)
    assert path.read_bytes() == before
    assert original


def test_restart_and_stale_independent_process_cannot_republish_cleaned_snapshot(shared):
    url, factory, owner, _, path = shared
    snapshot(path, document(owner))
    # Independent process loads a legacy copy before deletion, then waits.
    code = '''
import sys
from pathlib import Path
from app.ai.rag.vector_store import LocalVectorStore
from app.ai.rag.schemas import IndexedDocument
import json
path=Path(sys.argv[1]); stale=IndexedDocument.model_validate(json.loads(path.read_text())[0])
store=LocalVectorStore(storage_path=path)
print('ready',flush=True);sys.stdin.readline()
store.upsert([stale])
assert store.get_document(stale.id) is None
assert LocalVectorStore(storage_path=path).get_document(stale.id) is None
print('blocked',flush=True)
'''
    p = subprocess.Popen([sys.executable, '-u', '-c', code, str(path)], stdin=subprocess.PIPE,
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                         env=dict(os.environ, DATABASE_URL=url))
    try:
        import select
        assert select.select([p.stdout], [], [], 10)[0]
        assert p.stdout.readline().strip() == 'ready'
        delete_account(factory, owner)
        assert reconcile_snapshot(path, factory=factory, apply=True).removed == 1
        out, _ = p.communicate('\n', timeout=10)
        assert p.returncode == 0 and out.strip() == 'blocked'
        assert json.loads(path.read_text()) == []
        assert LocalVectorStore(storage_path=path).get_document('private') is None
    finally:
        if p.poll() is None:
            p.kill(); p.communicate(timeout=3)


def test_shared_and_ambiguous_rows_survive_reconciliation(shared):
    from app.ai.rag.schemas import IndexedDocument, RagCollection
    _, factory, owner, other, path = shared
    public = IndexedDocument(id='global', collection=RagCollection.FASHION_GUIDES, text='Synthetic shared')
    ambiguous = IndexedDocument(id='unknown', collection=RagCollection.WARDROBE_METADATA, text='Synthetic unowned')
    snapshot(path, document(owner), document(other, 'other'), public, ambiguous)
    delete_account(factory, owner)
    result = reconcile_snapshot(path, factory=factory, apply=True)
    rows = json.loads(path.read_text())
    assert result.removed == 1 and result.unresolved == 1
    assert {row['id'] for row in rows} == {'other', 'global', 'unknown'}


def test_interrupted_atomic_replace_preserves_original_and_retry_succeeds(shared, monkeypatch):
    import app.ai.rag.historical_erasure as module
    _, factory, owner, _, path = shared
    before = snapshot(path, document(owner))
    delete_account(factory, owner)
    replace = module.os.replace
    def fail(*_):
        raise OSError('SYNTHETIC_PRIVATE_FILESYSTEM_ERROR')
    monkeypatch.setattr(module.os, 'replace', fail)
    with pytest.raises(HistoricalErasureError, match='^reconciliation_failed$'):
        reconcile_snapshot(path, factory=factory, apply=True)
    assert path.read_bytes() == before
    assert not list(path.parent.glob('.rag-erasure-*'))
    monkeypatch.setattr(module.os, 'replace', replace)
    assert reconcile_snapshot(path, factory=factory, apply=True).removed == 1


def test_busy_reconciler_fails_promptly_without_rewrite(shared):
    import fcntl
    _, factory, owner, _, path = shared
    before = snapshot(path, document(owner))
    delete_account(factory, owner)
    with path.with_name(path.name + '.erasure.lock').open('w') as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        with pytest.raises(HistoricalErasureError, match='^reconciliation_failed$'):
            reconcile_snapshot(path, factory=factory, apply=True)
    assert path.read_bytes() == before


@pytest.mark.parametrize('kind', ['garment', 'avatar'])
def test_deleted_owner_cannot_recreate_files_from_stale_request(shared, monkeypatch, kind):
    import app.utils.clothing_item_image_storage as storage
    from app.core.exceptions import InvalidTokenError
    _, factory, owner, other, path = shared
    root = path.parent / 'uploads'
    monkeypatch.setattr(storage, 'get_uploads_root', lambda: root)
    save = storage.save_clothing_item_image if kind == 'garment' else storage.save_user_avatar
    save(owner, 'private.jpg', b'synthetic private image')
    save(other, 'other.jpg', b'synthetic other image')
    delete_account(factory, owner)
    with pytest.raises(InvalidTokenError):
        save(owner, 'late.jpg', b'synthetic stale upload')
    assert not list(root.glob('*/' + str(owner) + '/*'))
    assert list(root.glob('*/' + str(other) + '/*'))


@pytest.mark.parametrize('ordering', ['write_first', 'delete_first'])
def test_independent_filesystem_writer_serializes_with_deletion(shared, monkeypatch, ordering):
    import select
    import threading
    import app.utils.clothing_item_image_storage as storage
    url, factory, owner, _, path = shared
    root = path.parent / 'uploads'
    monkeypatch.setattr(storage, 'get_uploads_root', lambda: root)
    code = '''
import sys
from pathlib import Path
from uuid import UUID
import app.utils.clothing_item_image_storage as storage
from app.core.exceptions import InvalidTokenError
storage.get_uploads_root=lambda:Path(sys.argv[1])
import app.storage.file_inventory as inventory
original=inventory._write_bytes
def pause(path, data):
 print('locked',flush=True);sys.stdin.readline();return original(path,data)
inventory._write_bytes=pause
try:
 storage.save_clothing_item_image(UUID(sys.argv[2]), 'late.jpg', b'synthetic')
 print('written',flush=True)
except InvalidTokenError:
 print('denied',flush=True)
'''
    if ordering == 'delete_first':
        delete_account(factory, owner)
    p = subprocess.Popen([sys.executable, '-u', '-c', code, str(root), str(owner)],
                         stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         text=True, env=dict(os.environ, DATABASE_URL=url))
    errors, finished = [], threading.Event()
    def erase():
        try:
            delete_account(factory, owner)
        except Exception as exc:
            errors.append(type(exc).__name__)
        finally:
            finished.set()
    thread = None
    try:
        assert select.select([p.stdout], [], [], 10)[0]
        first = p.stdout.readline().strip()
        if ordering == 'write_first':
            assert first == 'locked'
            thread = threading.Thread(target=erase)
            thread.start()
            assert not finished.wait(.15)
            out, _ = p.communicate('\n', timeout=10)
            assert out.strip() == 'written'
            thread.join(timeout=10)
            assert finished.is_set() and not errors
        else:
            assert first == 'denied'
            p.communicate(timeout=10)
        assert p.returncode == 0
        assert not list(root.glob('*/' + str(owner) + '/*'))
    finally:
        if p.poll() is None:
            p.kill();p.communicate(timeout=3)
        if thread is not None:
            thread.join(timeout=10)


def test_malformed_owner_claim_is_retained_without_content_diagnostics(shared, caplog):
    _, factory, owner, _, path = shared
    delete_account(factory, owner)
    path.write_text(json.dumps([{'user_id': str(owner), 'text': 'SYNTHETIC_SECRET_INVALID_RECORD'}]))
    before = path.read_bytes()
    result = reconcile_snapshot(path, factory=factory, apply=True)
    assert result.removed == 0 and result.unresolved == 1
    assert path.read_bytes() == before
    assert 'SYNTHETIC_SECRET' not in caplog.text
    assert 'SYNTHETIC_SECRET' not in repr(result)
