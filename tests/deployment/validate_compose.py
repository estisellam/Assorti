"""Render Compose offline with temporary SYNTHETIC secrets, no daemon calls."""
from pathlib import Path
import os
import subprocess
import tempfile


def main():
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix='assorti-compose-static-') as directory:
        path = Path(directory)
        for name in ['app_db_password', 'postgres_admin_password', 'jwt_secret']:
            (path / name).write_text('synthetic-only-' + name + '-' * 40)
        values = dict(os.environ, BETA_RELEASE='synthetic-static', BETA_DOMAIN='api.example.invalid',
                      BETA_ACME_EMAIL='operator@example.invalid', BETA_SECRETS_DIR=str(path),
                      BETA_OLLAMA_BASE_URL='http://127.0.0.1:9',
                      BETA_PYTHON_IMAGE='python:3.12-slim-bookworm@sha256:' + 'a' * 64,
                      BETA_POSTGRES_IMAGE='postgres:16-bookworm@sha256:' + 'b' * 64,
                      BETA_CADDY_IMAGE='caddy:2@sha256:' + 'c' * 64)
        result = subprocess.run(['docker', 'compose', '-f', str(root / 'deploy/compose.beta.yml'),
                                 'config', '--quiet'], env=values, capture_output=True, text=True, timeout=15)
        # Never print interpolated configuration or private ambient environment.
        print('Compose offline schema validation: ' + ('PASS' if result.returncode == 0 else 'FAIL'))
        return result.returncode


if __name__ == '__main__':
    raise SystemExit(main())
