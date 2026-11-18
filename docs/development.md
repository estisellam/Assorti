# Development

Use repository root for Python commands. Backend import root is `backend/`; desktop import root is `desktop/`. Follow [README](../README.md) for fresh setup and never replace an existing `.env`.

## Environment and dependencies

Target Python 3.12 (manifest requires >=3.11). `requirements.txt` is the complete current development list; `pyproject.toml` omits several auth/database packages. `backend/requirements.beta.txt` is the separate pinned beta runtime selection. Do not regenerate either lockfile or install large models during cleanup.

Mobile Node requirements are in `mobile/package.json`; the shell default may be too old. Frontend and mobile each use their own `npm ci` and package lock. Mobile's existing `AGENTS.md` references Expo 57 documentation despite the current manifest being 58; resolve this version discrepancy before future mobile implementation work.

Root settings read root `.env`, with process environment overriding it. Web reads `VITE_API_BASE_URL`; mobile reads `EXPO_PUBLIC_API_URL` or configured Expo extras, with development simulator defaults. Only public values belong in `VITE_`/`EXPO_PUBLIC_` configuration. Desktop `API_BASE_URL` must be exported to its process.

Relative SQLite URLs resolve beneath `backend/`. Shared RAG JSON is configured by `RAG_VECTOR_STORE_PATH`, and uploads use the repository root. Do not consolidate these directories without migration/path-reference review.

## Commands

| Task | Command from root |
| --- | --- |
| Backend | `PYTHONPATH=backend python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000` |
| Desktop | `PYTHONPATH=desktop python desktop/app.py` |
| Web | `cd frontend && npm run dev` |
| Mobile | `cd mobile && npm start` |
| Expo web target | `cd mobile && npm run web` |
| Startup/route/migration-graph smoke | `python scripts/validate_offline.py --smoke` |
| Existing non-QA Python suite | `python scripts/validate_offline.py` |
| Existing QA Python suite | `python scripts/validate_offline.py --qa` |
| CI lint scope plus runner | `python -m ruff check backend/app/cqrs tests/cqrs scripts/validate_offline.py --ignore E501` |
| Dependency consistency | `python -m pip check` |
| Mobile types | `cd mobile && ./node_modules/.bin/tsc --noEmit` |
| Web types + production build | `cd frontend && npm run build` |
| Local Compose schema | `docker compose config --quiet` |
| Beta Compose with fake inputs | `python tests/deployment/validate_compose.py` |

Offline Expo dependency check with a supported Node runtime, from `mobile/`:

```sh
EXPO_NO_DOTENV=1 EXPO_OFFLINE=1 EXPO_NO_TELEMETRY=1 EXPO_NO_DEPENDENCY_VALIDATION=0 ./node_modules/.bin/expo install --check
```

This reads installed/bundled compatibility data and does not replace a full online Expo Doctor/native build. Neither JavaScript application configures an ESLint script. Existing JS QA tests under `tests/qa/` are separate harnesses; Python source-contract coverage does not prove native rendering.

## Safe test execution

`scripts/validate_offline.py` sets synthetic process settings before importing the application, redirects uploads/RAG/evidence into a temporary directory and uses SQLite in memory. Default mode runs existing `tests/` except `tests/qa`, matching the established suite boundary. `--qa` runs that suite separately. Both exclude `integration`; PostgreSQL, network E2E and erasure opt-ins are disabled. Smoke mode uses TestClient with actual lifespan, in-memory DB health, OpenAPI generation and mocked Ollama startup warmup, then validates the Alembic graph without migrating anything.

The runner changes only its own process environment and disposable storage. It does not sandbox arbitrary new tests; inspect future test additions before assuming they are isolated. It preserves user environments, uploads, databases and saved benchmark evidence. Temporary generated data is removed when the runner exits normally. Existing service-dependent tests can skip; report them separately.

Use the existing test runner rather than claiming a test passes from an old saved log. Test outcomes from cleanup are in [validation.md](maintenance/validation.md).

## Maintenance boundaries

Benchmark CLIs under `scripts/` and migration CLIs under `scripts/`/`backend/scripts/` are real entry points. They can write data or contact external services and were not executed as cleanup checks. Saved benchmark results remain in their current local paths. Do not delete paired JS/TS sources, the alternate desktop tree or experimental scripts on the basis of import searches alone.

Existing CI lacks frontend/mobile jobs and synthetic-storage configuration; improvements should reuse the isolated runner after review. The cleanup does not silently replace CI or application behavior. No MCP command exists.
