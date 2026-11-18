import os
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from tests.deployment.pg_support import SyntheticPostgres, configured_target


@pytest.fixture
def postgres_case(tmp_path, monkeypatch):
    if not os.environ.get('ASSORTI_QA_POSTGRES_ADMIN_URL'):
        pytest.skip('BLOCKED: no explicitly dedicated PostgreSQL 16 acceptance endpoint')
    # Invalid/unsafe opt-in is a failure, not permission to fall back to real DBs.
    monkeypatch.setenv('PGOPTIONS', '-c statement_timeout=10000 -c lock_timeout=5000')
    sandbox = SyntheticPostgres(configured_target())
    try:
        url = sandbox.create()
    except Exception:
        sandbox.close()
        raise
    engine = create_engine(url, connect_args={'connect_timeout': 3}, hide_parameters=True)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    from app.config.settings import settings
    from app.ai.cache import durable_erasure
    import app.utils.clothing_item_image_storage as storage
    monkeypatch.setattr(settings, 'database_url', url)
    monkeypatch.setattr(durable_erasure, 'session_factory', lambda: factory)
    root = tmp_path / 'uploads'
    monkeypatch.setattr(storage, 'get_uploads_root', lambda: root)
    from alembic.config import Config
    config = Config(str(Path('backend/alembic.ini').resolve()))
    try:
        yield sandbox, url, engine, factory, root, config
    finally:
        engine.dispose()
        sandbox.close()
