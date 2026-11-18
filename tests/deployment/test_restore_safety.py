"""A raw old backup resurrects data; activation must stay BLOCKED without a journal."""
import shutil

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.ai.cache.durable_erasure import owner_allowed
from app.storage.file_inventory import publish_file, tracked_file_available
from deploy.restore_guard import RestoreBlocked, require_restore_authority
from tests.deployment.synthetic_backup import snapshot
from tests.qa.test_file_inventory import files as files
from tests.qa.test_file_inventory import key
from tests.qa.test_durable_account_erasure import shared as shared, delete_account


def test_raw_backup_has_newer_deletion_gap_and_restore_activation_is_blocked(files, monkeypatch):
    _, factory, owner, _, root = files
    publish_file(owner, key(owner), b'synthetic backup image')
    source_db = factory.kw['bind'].url.database
    backup = snapshot(source_db, root, root.parent / 'snapshot', workspace=root.parent)
    delete_account(factory, owner)
    assert not owner_allowed(owner, factory)
    restored = root.parent / 'restored'
    shutil.copytree(backup, restored)
    engine = create_engine('sqlite:///' + str(restored / 'synthetic.db'))
    restored_factory = sessionmaker(bind=engine)
    import app.utils.clothing_item_image_storage as storage
    monkeypatch.setattr(storage, 'get_uploads_root', lambda: restored / 'uploads')
    try:
        # This is evidence of a blocker, NOT successful deletion reconciliation.
        assert owner_allowed(owner, restored_factory)
        assert tracked_file_available(restored / 'uploads' / key(owner), factory=restored_factory)
        assert (restored / 'uploads' / key(owner)).exists()
        with pytest.raises(RestoreBlocked, match='durable_deletion_journal_unavailable'):
            require_restore_authority()
    finally:
        engine.dispose()


def test_restore_mode_cannot_launch_the_backend(monkeypatch, capsys):
    from deploy import entrypoint
    calls = []
    monkeypatch.setenv('BETA_RESTORE_MODE', '1')
    monkeypatch.setattr(entrypoint.os, 'execv', lambda *args: calls.append(args))
    monkeypatch.setattr(entrypoint.sys, 'argv', ['entrypoint.py', 'serve'])
    assert entrypoint.main() == 78
    assert calls == []
    assert 'blocked' in capsys.readouterr().err


def test_complete_restore_acceptance_requires_real_durable_deletion_journal():
    pytest.skip('BLOCKED: no authoritative off-host deletion journal or verified restore reconciler exists')
