"""Container-only bootstrap: mounted secrets, fixed worker count, explicit DDL.

No app import before environment configuration; no migration on normal startup.
"""
import os
from pathlib import Path
import sys
from urllib.parse import quote


def _secret(name):
    path = os.environ.get(name, '')
    if not path:
        raise ValueError('required_secret_file_missing')
    value = Path(path).read_text(encoding='utf-8').strip()
    if len(value) < 32 or '\n' in value or '\r' in value:
        raise ValueError('secret_invalid')
    return value


def configure_environment():
    if os.environ.get('BETA_RESTORE_MODE', '0') != '0':
        from deploy.restore_guard import require_restore_authority
        require_restore_authority()
    password, jwt = _secret('POSTGRES_PASSWORD_FILE'), _secret('SECRET_KEY_FILE')
    if password == jwt:
        raise ValueError('secrets_must_be_distinct')
    host = os.environ.get('POSTGRES_HOST', 'postgres')
    user = os.environ.get('POSTGRES_USER', 'assorti')
    database = os.environ.get('POSTGRES_DB', 'assorti_beta')
    if any(not item.replace('_', '').replace('-', '').isalnum() for item in (host, user, database)):
        raise ValueError('database_identity_invalid')
    os.environ['DATABASE_URL'] = f'postgresql+psycopg2://{quote(user, safe="")}:{quote(password, safe="")}@{host}:5432/{database}'
    os.environ['SECRET_KEY'] = jwt


def command(mode):
    if mode == 'serve':
        return [sys.executable, '-m', 'uvicorn', 'app.main:app', '--host', '0.0.0.0',
                '--port', '8000', '--workers', '1', '--proxy-headers',
                '--forwarded-allow-ips', '*', '--timeout-graceful-shutdown', '400']
    if mode == 'migrate':
        return [sys.executable, '-m', 'alembic', '-c', '/opt/assorti/backend/alembic.ini', 'upgrade', '0013']
    raise ValueError('unsupported_container_command')



def verify_schema():
    from sqlalchemy import create_engine, inspect, text
    engine = create_engine(os.environ['DATABASE_URL'], hide_parameters=True,
                          connect_args={'connect_timeout': 3, 'options': '-c statement_timeout=5000'})
    try:
        with engine.connect() as connection:
            revisions = set(connection.execute(text('SELECT version_num FROM alembic_version')).scalars())
            tables = set(inspect(connection).get_table_names())
            if revisions != {'0013'} or not {'account_lifecycle', 'private_rag_documents', 'stored_files'} <= tables:
                raise ValueError('schema_acceptance_required')
    finally:
        engine.dispose()


def main():
    try:
        configure_environment()
        mode = sys.argv[1] if len(sys.argv) == 2 else ''
        args = command(mode)
        if mode == 'serve':
            verify_schema()
    except Exception:
        # Never print secret contents, DSNs or sensitive exception strings.
        print('Beta startup blocked: verify secrets, schema revision and restore authorization.', file=sys.stderr)
        return 78
    os.execv(args[0], args)


if __name__ == '__main__':
    raise SystemExit(main())
