"""Reproduce the existing-suite audit without live DB, uploads, or Ollama access."""
import os
import tempfile
from pathlib import Path
root=Path(tempfile.mkdtemp(prefix='assorti-qa-'))
os.environ.update(DATABASE_URL='sqlite:///:memory:', DEBUG='false', QT_QPA_PLATFORM='offscreen',
                  RAG_VECTOR_STORE_PATH=str(root/'rag.json'), OLLAMA_BASE_URL='http://127.0.0.1:9')
import app.utils.clothing_item_image_storage as storage
storage.get_uploads_root=lambda: root/'uploads'
import pytest
raise SystemExit(pytest.main(['tests','--ignore=tests/qa','-m','not integration','-q','--tb=short',
 '--junitxml=docs/qa/evidence/existing-tests.xml']))
