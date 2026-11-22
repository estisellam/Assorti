# Session 1 of a multi-session mission. Do ONLY Phase 0 and Phase 1 in this session.

Efficiency rules (apply to every session):
- Read only the files you need. Don't scan the whole repo.
- While iterating, run targeted tests; run the full relevant suites once at the end of the phase.
- Don't paste long logs into the conversation — summarize.
- When the phase is committed and pushed, update docs/LAUNCH_PROGRESS.md and STOP.

## Mission: make Assorti ready for a closed web beta
Save this entire mission (everything from this heading to the end) verbatim into
docs/LAUNCH_PLAN.md, so future sessions can read it after /clear.

### Product context
Assorti: personal wardrobe app. FastAPI backend (backend/), React/Vite web (frontend/),
Expo mobile (mobile/), PySide6 desktop (desktop/, FROZEN — only keep its tests non-blocking).
Read README.md and docs/PARITY.md. Python venv: ~/Development/assorti-py312. Node 24.

### Owner decisions (fixed)
- CLOSED BETA, 10–50 invited users. WEB ONLY for this launch (mobile out of scope, but mobile tsc
  must still pass).
- AI: a CLOUD provider for Adèle chat and garment vision in production; keep Ollama for local dev.
- Hosting NOT decided: portable Docker config for a managed platform AND a VPS with Caddy. Never deploy.
- Hebrew/RTL and accessibility settings: out of scope for this launch.

### Hard rules
- Work on branch `beta-launch` (create it from fix/web-upload-photo-first if it doesn't exist).
  Never commit to or push main. Never force-push. Never rewrite history.
- After each phase: run its tests, commit, then `git push origin beta-launch`.
- Never commit secrets, .env files, *.db, database/, uploads/, or real API keys. Placeholders in
  .env.example only. Run gitleaks (if installed) before each push.
- Don't remove user-facing features; where web is richer than mobile, keep web behavior.
- No real personal data or third-party copyrighted images in tests/fixtures.
- When something needs an owner decision: record it in docs/OWNER_DECISIONS.md, pick the safest
  reasonable default, continue. STOP and ask only if a change would delete data, needs paid
  accounts/keys that can't be mocked, or contradicts the decisions above.

### Phases
0. Setup: CLAUDE.md (rules, structure, how to run/test, "read docs/LAUNCH_PLAN.md and
   docs/LAUNCH_PROGRESS.md at session start"); docs/LAUNCH_PROGRESS.md with a checklist of phases 0–8.
1. Finish WIP upload fix: last commit is an unfinished WIP. Root cause: shared Axios instance sets
   Content-Type: application/json globally → FormData upload to POST /api/v1/clothing-items/{id}/image
   got 422; File appended without filename. A 1-line edit in frontend/src/pages/WardrobePage.tsx was
   never saved — work out what's missing. Complete photo-first flow matching mobile: pick photo →
   Analyze (no required fields) → progress → review prefilled from fashion_metadata → validation only on
   Confirm; failure → Retry + manual fallback; separate "Add without photo"; closing mid-analysis
   continues in background. Verify live against a local backend (SQLite, alembic upgrade head) with a real JPG.
2. Account basics in web: visible logout; real persistence for profile and password change (remove
   "saved locally" stubs); account deletion with confirmation (DELETE /api/v1/auth/me) clearing local
   state. Style preferences: persist if backend supports it, else hide and log in OWNER_DECISIONS.md.
3. Real Adèle in web: replace the mock (AIService.ts / useStylist.ts) with backend conversations + SSE,
   matching mobile ChatScreen: Stop (abort + server cancel), persisted conversations
   (list/open/rename/delete), backend outfit cards with save + feedback, graceful errors.
4. Cloud AI provider for chat + vision via the existing provider architecture (providers/*_remote.py,
   provider factory), selectable by env. Implement ONE concrete provider, record the choice and reasons
   in OWNER_DECISIONS.md. Mocks only in tests. Timeouts, retries/backoff, per-user rate limits and daily
   caps, clear UI errors, no logging of images or full prompts. In-app disclosure + privacy policy draft
   note that photos and wardrobe/chat context go to a third-party AI provider.
5. Closed-beta gating and security: invite-only registration (codes or env allowlist) + CLI to create
   invites; strict CORS from env, secure headers, SECRET_KEY required in prod, auth rate limiting,
   upload limits, safe errors; privacy/terms pages from docs/compliance drafts marked DRAFT, linked from
   login/register/footer; password reset behind a config flag or logged as an owner decision.
6. Production config (no deploy): Docker with backend + PostgreSQL + web built and served by Caddy
   (HTTPS); migrations on deploy; health checks; structured logs; .env.example documented;
   backup + restore scripts with a restore tested on a disposable Postgres container;
   docs/DEPLOY.md for managed platform and VPS paths. Reuse/clean the existing deploy/ package.
7. Quality gate: CI green (backend, frontend tests + build, mobile tsc, scoped lint; desktop non-blocking);
   Playwright e2e smoke with mocked AI: invite register → login → add item with photo → review/confirm →
   outfit → chat → logout → delete account. Move root design docs into docs/, update FEATURES.md.
8. Handoff: docs/BETA_READINESS.md — done checklist with evidence; what only the owner can do
   (hosting, accounts, AI key, domain, legal review, first invites); 15-minute manual test script;
   risks and next steps (mobile, Hebrew/RTL, accessibility). Then stop and summarize.
