"""Daemon-free deployment/secret/lock safety checks; no downloads or AI."""
import io
from importlib import metadata
from pathlib import Path
import re

import pytest
import yaml
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

from deploy import entrypoint
from deploy.validate import validate_images, validate_secrets
from tests.deployment.pg_support import acceptance_url, UnsafeAcceptanceTarget

ROOT = Path(__file__).resolve().parents[2]


def test_compose_is_single_worker_private_database_persistent_and_no_media_bypass():
    config = yaml.safe_load((ROOT / 'deploy/compose.beta.yml').read_text())
    services = config['services']
    assert set(services) == {'backend', 'postgres', 'caddy'}
    assert services['backend']['scale'] == services['backend']['deploy']['replicas'] == 1
    assert services['backend']['container_name'] == 'assorti-beta-backend'
    assert services['backend'].get('ports') is None and services['postgres'].get('ports') is None
    assert config['networks']['database']['internal'] is True
    assert services['postgres']['networks'] == ['database']
    assert 'uploads:/opt/assorti/uploads' in services['backend']['volumes']
    assert 'postgres_data:/var/lib/postgresql/data' in services['postgres']['volumes']
    assert all('uploads' not in mount for mount in services['caddy']['volumes'])
    assert services['backend']['environment']['ALLOW_PUBLIC_UPLOADS'] == 'false'
    assert services['backend']['read_only'] and services['backend']['cap_drop'] == ['ALL']
    assert all(isinstance(mount, str) and '/tmp:' in mount for mount in services['backend']['tmpfs'])
    caddy = '\n'.join(line for line in (ROOT / 'deploy/Caddyfile').read_text().splitlines() if not line.lstrip().startswith('#'))
    assert 'reverse_proxy backend:8000' in caddy and 'flush_interval -1' in caddy
    assert not re.search(r'\b(file_server|root|redir)\b', caddy)


def test_fixed_command_has_one_worker_no_reload_and_no_automatic_migration():
    serve = entrypoint.command('serve')
    assert serve[serve.index('--workers') + 1] == '1'
    assert '--reload' not in serve and 'alembic' not in serve
    assert entrypoint.command('migrate')[-2:] == ['upgrade', '0013']
    with pytest.raises(ValueError):
        entrypoint.command('shell')


def test_secrets_are_loaded_without_cli_arguments_or_sensitive_error_output(tmp_path, monkeypatch, capsys):
    values = ['synthetic-' + 'a' * 40, 'synthetic-' + 'b' * 40, 'synthetic-' + 'c' * 40]
    for name, value in zip(['app_db_password', 'postgres_admin_password', 'jwt_secret'], values, strict=True):
        (tmp_path / name).write_text(value)
    validate_secrets(tmp_path)
    monkeypatch.setenv('POSTGRES_PASSWORD_FILE', str(tmp_path / 'app_db_password'))
    monkeypatch.setenv('SECRET_KEY_FILE', str(tmp_path / 'jwt_secret'))
    monkeypatch.setenv('BETA_RESTORE_MODE', '0')
    monkeypatch.setenv('DATABASE_URL', 'sqlite:///:memory:')
    monkeypatch.setenv('SECRET_KEY', 'synthetic-before')
    entrypoint.configure_environment()
    assert all(value not in ' '.join(entrypoint.command('serve')) for value in values)
    (tmp_path / 'jwt_secret').write_text('sensitive-short-marker')
    monkeypatch.setattr(entrypoint.sys, 'argv', ['entrypoint.py', 'serve'])
    assert entrypoint.main() == 78
    output = capsys.readouterr()
    assert 'sensitive-short-marker' not in output.err and not output.out


def test_immutable_images_required_and_no_secrets_or_data_in_build_context():
    values = {key: prefix + '@sha256:' + 'a' * 64 for key, prefix in [
        ('BETA_PYTHON_IMAGE', 'python:3.12-slim-bookworm'),
        ('BETA_POSTGRES_IMAGE', 'postgres:16-bookworm'), ('BETA_CADDY_IMAGE', 'caddy:2')]}
    validate_images(values)
    values['BETA_PYTHON_IMAGE'] = 'python:latest'
    with pytest.raises(ValueError):
        validate_images(values)
    rules = (ROOT / '.dockerignore').read_text().splitlines()
    assert '**' in rules and not any(rule.startswith('!uploads') or rule.startswith('!database') or rule.startswith('!.env') for rule in rules)
    dockerfile = (ROOT / 'backend/Dockerfile').read_text()
    assert 'COPY . ' not in dockerfile and 'USER 10001:10001' in dockerfile
    assert '--no-deps --only-binary=:all:' in dockerfile and 'pip check' in dockerfile


def test_runtime_lock_is_fully_pinned_and_closes_python312_linux_dependencies():
    requirements = [Requirement(line) for line in (ROOT / 'backend/requirements.beta.txt').read_text().splitlines()
                    if line and not line.startswith('#')]
    pins = {canonicalize_name(r.name): next(iter(r.specifier)).version for r in requirements}
    assert len(pins) == len(requirements)
    assert all(len(list(r.specifier)) == 1 and next(iter(r.specifier)).operator == '==' for r in requirements)
    assert not {'pyside6', 'pytest', 'pyodbc', 'black', 'ruff'} & pins.keys()
    environment = {'python_version': '3.12', 'python_full_version': '3.12.12', 'sys_platform': 'linux',
                   'platform_system': 'Linux', 'platform_machine': 'x86_64', 'platform_python_implementation': 'CPython',
                   'implementation_name': 'cpython', 'extra': ''}
    for requirement in requirements:
        if requirement.name == 'greenlet':
            continue  # Linux-only package not installed in this macOS environment.
        installed = metadata.distribution(requirement.name)
        assert installed.version == pins[canonicalize_name(requirement.name)]
        for raw in installed.requires or []:
            dependency = Requirement(raw)
            if dependency.marker is None or dependency.marker.evaluate(environment):
                name = canonicalize_name(dependency.name)
                assert name in pins, f'unpinned dependency: {name}'
                assert pins[name] in dependency.specifier


@pytest.mark.parametrize('url,enabled', [
    ('postgresql://localhost/assorti_db', '1'),
    ('postgresql://remote.example/assorti_qa_control', '1'),
    ('sqlite:///synthetic.db', '1'), ('postgresql://localhost/assorti_qa_control', ''),
])
def test_pg_acceptance_refuses_non_dedicated_or_unapproved_targets(url, enabled):
    with pytest.raises(UnsafeAcceptanceTarget):
        acceptance_url(url, enabled)


def test_actual_0012_and_0013_compile_as_postgresql_without_connection():
    import importlib.util
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    buffer = io.StringIO()
    context = MigrationContext.configure(dialect_name='postgresql', opts={'as_sql': True, 'output_buffer': buffer})
    with Operations.context(context):
        for revision in ['0012_account_erasure_and_private_rag', '0013_stored_file_inventory']:
            spec = importlib.util.spec_from_file_location(revision, ROOT / f'backend/alembic/versions/{revision}.py')
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            module.upgrade()
    sql = buffer.getvalue()
    assert 'CREATE TABLE account_lifecycle' in sql and 'CREATE TABLE stored_files' in sql
    assert 'REFERENCES account_lifecycle' in sql and 'INSERT INTO account_lifecycle' in sql
    assert not re.search(r'\b(DROP|TRUNCATE)\b', sql)


def test_pg_target_has_no_driver_host_override_and_requires_test_role():
    assert acceptance_url('postgresql://assorti_qa_admin:synthetic@127.0.0.1:55432/assorti_qa_control', '1').database == 'assorti_qa_control'
    for raw in ['postgresql://postgres@localhost/assorti_qa_control',
                'postgresql://assorti_qa_admin@localhost/assorti_qa_control?host=other-host']:
        with pytest.raises(UnsafeAcceptanceTarget):
            acceptance_url(raw, '1')


@pytest.mark.parametrize('revision', ['0011', '0013'])
def test_serve_schema_gate_refuses_missing_privacy_migrations(tmp_path, monkeypatch, revision):
    import sqlalchemy
    engine = sqlalchemy.create_engine('sqlite:///' + str(tmp_path / 'synthetic-schema.db'))
    with engine.begin() as connection:
        connection.execute(sqlalchemy.text('CREATE TABLE alembic_version (version_num VARCHAR(32))'))
        connection.execute(sqlalchemy.text('INSERT INTO alembic_version VALUES (:revision)'), {'revision': revision})
        for table in ['account_lifecycle', 'private_rag_documents', 'stored_files']:
            connection.execute(sqlalchemy.text('CREATE TABLE ' + table + ' (id INTEGER)'))
    monkeypatch.setenv('DATABASE_URL', 'synthetic-unused')
    monkeypatch.setattr(sqlalchemy, 'create_engine', lambda *args, **kwargs: engine)
    if revision != '0013':
        with pytest.raises(ValueError, match='schema_acceptance_required'):
            entrypoint.verify_schema()
    else:
        entrypoint.verify_schema()


@pytest.mark.parametrize('schema_ok', [True, False])
def test_serving_exec_requires_schema_gate_and_preserves_fixed_worker(monkeypatch, schema_ok, capsys):
    calls = []
    monkeypatch.setattr(entrypoint, 'configure_environment', lambda: None)
    def schema():
        calls.append('schema')
        if not schema_ok:
            raise ValueError('synthetic invalid schema')
    monkeypatch.setattr(entrypoint, 'verify_schema', schema)
    monkeypatch.setattr(entrypoint.sys, 'argv', ['entrypoint.py', 'serve'])
    monkeypatch.setattr(entrypoint.os, 'execv', lambda executable, args: calls.append(args))
    result = entrypoint.main()
    if schema_ok:
        assert calls[0] == 'schema' and calls[1][calls[1].index('--workers') + 1] == '1'
        assert result is None
    else:
        assert calls == ['schema'] and result == 78
        assert 'synthetic invalid schema' not in capsys.readouterr().err
