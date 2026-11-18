"""Test-only SQLite/file snapshot fixture. Never a production backup command."""
from pathlib import Path
import shutil
import sqlite3
import tempfile


def snapshot(source_db, uploads, destination, *, workspace):
    workspace = Path(workspace).resolve()
    if not workspace.is_relative_to(Path(tempfile.gettempdir()).resolve()):
        raise ValueError('temporary_synthetic_workspace_required')
    paths = [Path(source_db), Path(uploads), Path(destination)]
    if any(path.is_symlink() or not path.resolve().is_relative_to(workspace) for path in paths):
        raise ValueError('synthetic_path_outside_workspace')
    if paths[0].name not in {'synthetic.db', 'synthetic-test.db'} or paths[2].exists():
        raise ValueError('fresh_synthetic_destination_required')
    entries = list(paths[1].rglob('*'))
    if len(entries) > 1000 or any(p.is_symlink() for p in entries):
        raise ValueError('unsafe_synthetic_file_tree')
    paths[2].mkdir(mode=0o700)
    with sqlite3.connect(paths[0].as_uri() + '?mode=ro', uri=True) as source:
        with sqlite3.connect(paths[2] / 'synthetic.db') as target:
            source.backup(target)
    shutil.copytree(paths[1], paths[2] / 'uploads')
    return paths[2]
