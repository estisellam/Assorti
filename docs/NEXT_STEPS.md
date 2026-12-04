# Assortie: handoff for a new chat (updated 2026-12-02)

## Project
- Repo: ~/Development/assorti-public, branch `beta-launch` (GitHub estisellam/Assorti, private). Never push to main.
- ~/Development/Assorti = OLD original repo. Do NOT work there. Its push URL must be disabled.
- Web app = frontend/ (React/Vite). Backend = FastAPI + SQLite/Alembic. Mobile/desktop frozen.
- Design spec: docs/design/DESIGN_SPEC.md (REVISION 3 "Quiet luxury" block at top wins). Mockups: docs/design/mockups/ (01-home, 02-wardrobe, 11-profile, 12-chat).
- Feature specs: docs/features/BATCH_UPLOAD.md, docs/features/PHASE4_CLOUD_AI.md.
- Progress log: docs/LAUNCH_PROGRESS.md. Plan: docs/LAUNCH_PLAN.md. Decisions: docs/OWNER_DECISIONS.md.

## Run locally
1. Open the Ollama app first.
2. Backend (repo root): `source ~/Development/assorti-py312/bin/activate`, `export DATABASE_URL="sqlite:///./database/assorti.db"`, `PYTHONPATH=backend python -m alembic -c backend/alembic.ini upgrade head`, `PYTHONPATH=backend python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload`
3. Web: `cd frontend && npm run dev` → http://localhost:5173

## Tools
- Cursor (Premium, included models only, additional usage limit 0) for small tasks; Claude Code (Pro) for hard ones.
- Every Cursor prompt starts with: `First run: pwd && git branch --show-current — stop unless it is assorti-public / beta-launch.`
- New chat per task.

## Done
- Revision 3 design, all 9 items (incl. crop/replace/remove photo).
- Fix pass 1: chat card images, no internal "C1/C2" labels, mix-blend-mode on garment photos (local commits, not pushed yet).

## Next (in order)
1. Fix pass 2 (Cursor chat 2): Today's look fixed-size frames + "Show another look" + specific Adèle note; Outfits cards 2×2 collage, no table; saved crop applied everywhere.
2. Fix pass 3 (Cursor chat 3): record decisions + reorder LAUNCH_PLAN; hide Calendar from nav; greeting without weather; run full tests; push beta-launch.
3. MUST before beta: Batch upload → Onboarding screen → Cloud AI provider (phase 4) → Invites + consent → Production server → Manual QA → launch.
4. DEFERRED: Calendar, weather/City field, more dark mode, full Playwright.

## Open items for the owner
- Disable push from the old repo: `cd ~/Development/Assorti && git remote set-url --push origin DISABLED-do-not-push`, then remove Cursor's stray commit (`git branch cursor-mistake-backup b028009 && git reset --keep HEAD~1`) and the temp worktree (`git worktree remove /private/tmp/assorti-beta && git branch -D beta-launch`).
- ~10 test photos of clothes laid flat in ~/Development/assorti-private-assets/batch-test/ (for batch upload).
- Before launch: check the terms of the tool that generated Adèle's images; trademark check for "Assortie"; real accessibility contact email.
