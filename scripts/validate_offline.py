"""Run existing checks with disposable storage and live integrations disabled.

From the repository root: python scripts/validate_offline.py [--smoke | --qa]
Requires the project's existing Python dependencies. Installs nothing.
"""

from __future__ import annotations

import argparse
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--smoke", action="store_true", help="API startup and migration graph")
    modes.add_argument("--qa", action="store_true", help="existing QA tests only")
    modes.add_argument("--backend", action="store_true", help="backend/non-Qt tests only")
    modes.add_argument("--desktop", action="store_true", help="desktop/Qt tests only; uses offscreen Qt")
    args = parser.parse_args()
    repository = Path(__file__).resolve().parents[1]
    os.chdir(repository)
    import_roots = [str(repository / "backend"), str(repository / "desktop"), str(repository)]
    sys.path[:0] = import_roots
    # Subprocess regression tests need the same import roots as this process.
    os.environ["PYTHONPATH"] = os.pathsep.join(import_roots)

    with tempfile.TemporaryDirectory(prefix="assorti-offline-") as directory:
        root = Path(directory)
        # Override before importing app settings; never point at a user's DB/RAG/uploads.
        os.environ.update(
            DATABASE_URL="sqlite:///:memory:",
            ENVIRONMENT="test",
            DEBUG="false",
            QT_QPA_PLATFORM="offscreen",
            RAG_VECTOR_STORE_PATH=str(root / "rag.json"),
            OLLAMA_BASE_URL="http://127.0.0.1:9",
            VISION_PROVIDER="none",
            FASHION_REASONING_PROVIDER="deterministic",
            REMOTE_AI_API_KEY="",
            LLM_API_KEY="",
            SECRET_KEY="synthetic-offline-validation-only",
            ALLOW_PUBLIC_UPLOADS="false",
            ALLOW_MODEL_TRAINING_EXPORT="false",
            ASSORTI_QA_EVIDENCE_DIR=str(root / "evidence"),
        )
        for name in (
            "ASSORTI_QA_POSTGRES_ADMIN_URL",
            "ASSORTI_ALLOW_SYNTHETIC_PG",
            "ASSORTI_RUN_NETWORK_E2E",
            "ASSORTI_RUN_ERASURE_PROBES",
        ):
            os.environ.pop(name, None)

        import app.utils.clothing_item_image_storage as storage

        with patch.object(storage, "get_uploads_root", return_value=root / "uploads"):
            if args.smoke:
                return smoke()
            import pytest

            if args.qa:
                selection = ["tests/qa"]
            elif args.desktop:
                os.environ["QT_QPA_PLATFORM"] = "offscreen"
                selection = ["tests/desktop"]
            elif args.backend:
                selection = ["tests", "--ignore=tests/qa", "--ignore=tests/desktop"]
            else:
                selection = ["tests", "--ignore=tests/qa"]
            return pytest.main([*selection, "-m", "not integration", "-q", "--tb=short"])


def smoke() -> int:
    import app.main as entry
    from alembic.config import Config
    from alembic.script import ScriptDirectory
    from fastapi.testclient import TestClient

    with patch.object(entry, "warmup_ollama", return_value=True) as warmup:
        with TestClient(entry.app) as client:
            health = client.get("/api/v1/health")
            schema = client.get("/openapi.json")
            if health.status_code != 200 or schema.status_code != 200:
                raise RuntimeError("Synthetic health/OpenAPI check failed")
            paths = schema.json()["paths"]
            if "/api/v1/health" not in paths:
                raise RuntimeError("Health route missing")
            print(f"Backend startup, DB health and OpenAPI passed: {len(paths)} paths")
        if warmup.call_count != 1:
            raise RuntimeError("Expected exactly one mocked Ollama startup warmup")

    scripts = ScriptDirectory.from_config(Config("backend/alembic.ini"))
    heads = scripts.get_heads()
    revisions = list(scripts.walk_revisions())
    if len(heads) != 1:
        raise RuntimeError("Expected a single Alembic head")
    print(f"Migration graph passed: head {heads[0]}, {len(revisions)} revisions")
    print("Ollama warmup mocked; no migrations or live inference executed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
