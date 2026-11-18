"""Run erasure regressions with synthetic DB/files and no live AI endpoint."""
import os
import sys
import tempfile
from pathlib import Path


def main():
    with tempfile.TemporaryDirectory(prefix='assorti-erasure-regressions-') as directory:
        root = Path(directory)
        os.environ.update(
            DATABASE_URL='sqlite:///:memory:', DEBUG='false',
            RAG_VECTOR_STORE_PATH=str(root/'rag.json'),
            OLLAMA_BASE_URL='http://127.0.0.1:9', QT_QPA_PLATFORM='offscreen',
            ASSORTI_RUN_ERASURE_PROBES='1', PYTHONDONTWRITEBYTECODE='1',
        )
        import app.utils.clothing_item_image_storage as storage
        storage.get_uploads_root = lambda: root/'uploads'
        import pytest
        return pytest.main([*sys.argv[1:], '-q', '--tb=short', '-p', 'no:cacheprovider',
                            '-m', 'not integration'])


if __name__ == '__main__':
    raise SystemExit(main())
