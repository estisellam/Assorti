"""Opt-in synthetic PostgreSQL infrastructure. Never use application DATABASE_URL."""
import os
import re
from uuid import uuid4

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url


class UnsafeAcceptanceTarget(ValueError):
    pass


def acceptance_url(raw, enabled):
    if enabled != '1':
        raise UnsafeAcceptanceTarget('synthetic_postgres_opt_in_required')
    try:
        url = make_url(raw)
    except Exception:
        raise UnsafeAcceptanceTarget('invalid_synthetic_target') from None
    if (url.drivername not in {'postgresql', 'postgresql+psycopg2'} or
            url.database != 'assorti_qa_control' or url.host not in {'localhost', '127.0.0.1', '::1'} or
            url.username != 'assorti_qa_admin' or url.query):
        raise UnsafeAcceptanceTarget('dedicated_local_control_database_required')
    return url.set(drivername='postgresql+psycopg2')


class SyntheticPostgres:
    def __init__(self, url):
        self.url = url
        self.created = set()
        self.admin = create_engine(url, isolation_level='AUTOCOMMIT', connect_args={'connect_timeout': 3, 'options': '-c statement_timeout=10000 -c lock_timeout=5000'},
                                   hide_parameters=True)

    def create(self):
        name = 'assorti_qa_' + uuid4().hex
        with self.admin.connect() as conn:
            version = int(conn.execute(text('SHOW server_version_num')).scalar_one())
            if not 160000 <= version < 170000:
                raise UnsafeAcceptanceTarget('postgresql_16_required')
            conn.execute(text('CREATE DATABASE "' + name + '"'))
        self.created.add(name)
        return self.url.set(database=name).render_as_string(hide_password=False)

    def close(self):
        try:
            if not self.created:
                return
            with self.admin.connect() as conn:
                for name in tuple(self.created):
                    if not re.fullmatch(r'assorti_qa_[a-f0-9]{32}', name):
                        raise UnsafeAcceptanceTarget('unowned_cleanup_target')
                    conn.execute(text('DROP DATABASE "' + name + '" WITH (FORCE)'))
                    self.created.remove(name)
        finally:
            self.admin.dispose()


def configured_target():
    return acceptance_url(os.environ.get('ASSORTI_QA_POSTGRES_ADMIN_URL', ''),
                          os.environ.get('ASSORTI_ALLOW_SYNTHETIC_PG', ''))
