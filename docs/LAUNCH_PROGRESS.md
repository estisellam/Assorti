# Launch Progress

Tracks phase-by-phase progress toward the closed web beta. See `docs/LAUNCH_PLAN.md` for the
full mission text and hard rules, and `docs/OWNER_DECISIONS.md` for defaults picked along the way.

Branch: `beta-launch`.

## Checklist

- [x] Phase 0 — Setup: CLAUDE.md, docs/LAUNCH_PLAN.md, docs/LAUNCH_PROGRESS.md.
- [ ] Phase 1 — Finish WIP web photo-first upload fix.
- [ ] Phase 2 — Account basics in web (logout, profile/password persistence, account deletion).
- [ ] Phase 3 — Real Adèle in web (backend conversations + SSE, replacing the mock).
- [ ] Phase 4 — Cloud AI provider for chat + vision in production.
- [ ] Phase 5 — Closed-beta gating and security (invites, CORS, headers, rate limits, legal pages).
- [ ] Phase 6 — Production config (Docker + Postgres + Caddy, backups, DEPLOY.md). No deploy.
- [ ] Phase 7 — Quality gate: CI green, Playwright e2e smoke, docs cleanup.
- [ ] Phase 8 — Handoff: docs/BETA_READINESS.md, manual test script, risks and next steps.

## Session log

### Session 1 — 2026-11-22

**Phase 0 (done)**
- Created branch `beta-launch` from `fix/web-upload-photo-first`.
- Added `docs/LAUNCH_PLAN.md` (verbatim mission), `CLAUDE.md`, this file.
