# CLAUDE.md

Guidance for Claude Code sessions working in this repository.

## Session start

At the start of every session on the beta launch effort, read, in order:
1. `docs/LAUNCH_PLAN.md` — the full mission and hard rules.
2. `docs/LAUNCH_PROGRESS.md` — what's done, what's next, open questions.
3. `docs/OWNER_DECISIONS.md` (if present) — defaults picked on the owner's behalf.

Resume at the first unchecked phase in `docs/LAUNCH_PROGRESS.md`. Do not redo completed phases.

## Hard rules (see docs/LAUNCH_PLAN.md for full text)

- Work on branch `beta-launch`. Never commit to or push `main`. Never force-push or rewrite history.
- After each phase: run its tests, commit, then `git push origin beta-launch`.
- Never commit secrets, `.env` files, `*.db`, `database/`, `uploads/`, or real API keys.
  Placeholders only in `.env.example`. Run `gitleaks` before each push if installed.
- Don't remove user-facing features. Where web is richer than mobile, keep the web behavior.
- No real personal data or third-party copyrighted images in tests/fixtures.
- Record owner-level defaults in `docs/OWNER_DECISIONS.md`; only stop and ask if a change would
  delete data, needs paid accounts/keys that can't be mocked, or contradicts a fixed owner decision.
- `desktop/` is frozen: don't add features there, keep its tests non-blocking.

## Repository structure

| Path | Purpose |
| --- | --- |
| `backend/app/` | FastAPI/Pydantic API, JWT auth, CQRS/services/repositories, SQLAlchemy, Adèle styling |
| `backend/alembic/` | Alembic migrations (PostgreSQL, SQLite, SQL Server supported) |
| `frontend/` | React 19 / TypeScript / Vite web client (this launch's primary target) |
| `mobile/` | Expo / React Native client (out of scope for this launch; `tsc` must still pass) |
| `desktop/` | PySide6 desktop client — frozen, reference only |
| `tests/` | Root-level backend/integration/desktop regression suites |
| `scripts/` | Offline validation and maintenance scripts |
| `deploy/` | Beta Docker/Caddy deployment package |
| `docs/` | Architecture, launch, deployment and maintenance docs |

## Environment

- Python venv: `~/Development/assorti-py312` (Python 3.12). Activate before backend work.
- Node 24. Web and mobile have separate lockfiles; `cd <frontend|mobile> && npm ci`.
- SQLite is the default local database; Postgres/SQL Server only if explicitly configured.
- Ollama is used for local dev AI; a cloud provider is used in production (see Phase 4).

## Run

Backend (from repo root, venv active):
```sh
export DATABASE_URL="sqlite:///./database/assorti.db"
PYTHONPATH=backend python -m alembic -c backend/alembic.ini upgrade head   # once, or after new migrations
PYTHONPATH=backend python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Web:
```sh
cd frontend && npm run dev
```

Mobile (not run during this launch, but kept working):
```sh
cd mobile && npm start
```

## Test

- Backend (fast, offline): `make test-backend` (wraps `python scripts/validate_offline.py --backend`)
- Backend (full, as in CI): `PYTHONPATH=backend:desktop pytest tests/ --ignore=tests/desktop --ignore=tests/ai/test_ollama_gateway.py --ignore=tests/ai/test_rag_pipeline.py -q`
- Backend lint: `ruff check backend/app/cqrs tests/cqrs --ignore E501`
- Frontend: `cd frontend && npm test` (vitest) and `npm run build` (tsc -b + vite build)
- Mobile type-check only: `cd mobile && npx tsc --noEmit`
- Desktop (non-blocking by owner decision): `make test-desktop`
- QA script: `make test-qa`

CI (`.github/workflows/ci.yml`) runs frontend tests+build, backend pytest+ruff, and desktop tests
(continue-on-error). Keep all of these green except desktop.

## Testing standard (lean)

Apply to every remaining phase:

- Add focused tests for the main new behavior of each phase: the happy path plus the 1–2 most
  likely failures (e.g. API error, invalid input). Don't aim for exhaustive edge-case coverage.
- Every bug fix gets one regression test.
- Keep tests small and fast; reuse existing fixtures and helpers; no duplicate tests.
- While iterating, run only the tests related to the change; run full suites once at the end of
  the phase.
- Never weaken, skip, or delete an existing test to make a phase pass.
- In `docs/LAUNCH_PROGRESS.md`, per phase: tests added (one line), suite results, and a short
  manual test checklist for the owner.
- Phase 7 adds a small Playwright smoke test of the core journey; no large e2e suite.

## Efficiency

- Read only the files needed for the task at hand; don't scan the whole repo speculatively.
- Read only the relevant line ranges of files, not whole files, when possible.
- Run targeted tests while iterating; run the full relevant suite once per phase before committing.
- Run tests quietly and report only the summary line (e.g. `pytest -q --no-header -p no:warnings
  | tail -3`; `vitest --reporter=dot`). Never paste full test output.
- Live verification against running servers: at most once, at the end of the phase.
- Keep phase commits scoped to that phase's changes.
- No background agents or `/loop` for this mission's work; investigate and fix directly in this
  session.
- Keep each session short: if a phase is large, split it into parts and stop after each part.

## Token budget

- Read only what the current item needs. In `docs/design/DESIGN_SPEC.md` read only the REVISION 3
  block plus the section for the current item. Never read `PUBLICATION_REPORT.md` or the other
  large root docs unless asked.
- Open at most the one mockup image relevant to the current item.
- Tests: run only the tests for the area you changed, with quiet output (`pytest -q`, `vitest
  --reporter=dot`), and show only failures. Run the full suites once, at the end of a phase.
- Don't re-read files you already read in this session. Use grep/targeted reads instead of
  reading whole files.
- Keep summaries short.
- After each commit, update `docs/LAUNCH_PROGRESS.md` so a fresh session can resume with no extra
  context.
- One item per session; the owner will `/clear` between items.
