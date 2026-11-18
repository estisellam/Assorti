"""Daemon-free input checks; does not contact services or display secret values."""
import os
from pathlib import Path
import re


def validate_images(values):
    for key, prefix in [('BETA_PYTHON_IMAGE', 'python:3.12'),
                        ('BETA_POSTGRES_IMAGE', 'postgres:16'), ('BETA_CADDY_IMAGE', 'caddy:2')]:
        value = values.get(key, '')
        if re.fullmatch(re.escape(prefix) + r'(?:[.-][^\s@]+)?@sha256:[a-f0-9]{64}', value) is None:
            raise ValueError('immutable_image_required')


def validate_secrets(directory):
    values = []
    for name in ['app_db_password', 'postgres_admin_password', 'jwt_secret']:
        path = Path(directory) / name
        if path.is_symlink() or not path.is_file():
            raise ValueError('regular_secret_required')
        value = path.read_text().strip()
        if len(value) < 32 or '\n' in value or '\r' in value:
            raise ValueError('secret_invalid')
        values.append(value)
    if len(set(values)) != 3:
        raise ValueError('secrets_must_be_distinct')


def main():
    try:
        validate_images(os.environ)
        validate_secrets(os.environ['BETA_SECRETS_DIR'])
    except Exception:
        print('BLOCKED: verify immutable image references and protected secret files.')
        return 1
    print('Static inputs valid; runtime/build/restore acceptance is still required.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
