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
3.5. Visual and UX polish (after Phase 3, before Phase 4): align every web screen with mobile's theme
   (colors, typography, spacing, radii) via shared CSS design tokens; consistent components (buttons,
   inputs, selects, modals, cards, badges, toasts); loading skeletons, empty states with a clear next
   action, friendly errors, pending/success feedback; clear image previews, status badges, smooth
   review/confirm flow; responsive layout and basic accessibility (focus states, contrast, labels,
   keyboard navigation); before/after screenshots of key screens in docs/screenshots/ (synthetic data
   only). No backend behavior changes in this phase.

   Large phase — split into 3.5a/3.5b/3.5c (see docs/LAUNCH_PROGRESS.md checklist for status):
   - 3.5a: shared design foundation — CSS design tokens aligned with mobile's theme (colors.ts,
     spacing.ts, typography.ts) and consistent base components (buttons, inputs, selects, modals,
     cards, badges, toasts). Mobile-first and responsive from the start.
   - 3.5b: apply the foundation across all web screens (login/register, dashboard, wardrobe,
     analysis/review, outfits, stylist, profile), including the new main-screen figure below.
   - 3.5c: loading skeletons, empty states, friendly errors, responsive QA on phone/tablet/laptop
     widths, basic accessibility, before/after screenshots in docs/screenshots/ (synthetic only).

   Owner design notes (apply across 3.5a-c):
   - Overall feel: luxurious, elegant, calm and user-friendly — premium fashion-brand quality.
     Generous whitespace, refined typography, subtle motion; never cluttered.
   - Fully responsive: works beautifully on phone, tablet and laptop; mobile-first layouts.
   - Main-screen figure (3.5b): find the current figure/mannequin illustration on the main/home
     screen and replace it with a more realistic female body silhouette — an elegant
     fashion-illustration (croquis) style SVG with natural, realistic proportions (not a doll, not
     an extreme runway figure), refined continuous line work, tasteful and respectful (not
     sexualized), inclusive of real women. It should look premium, work in the dark theme, scale
     crisply at all sizes, and be designed so outfits/garments can later be layered on it.
     Original artwork only — no copied or traced images. Document in OWNER_DECISIONS.md that a
     professionally commissioned illustration could replace it later.
4. Cloud AI provider for chat + vision via the existing provider architecture (providers/*_remote.py,
   provider factory), selectable by env. Implement ONE concrete provider, record the choice and reasons
   in OWNER_DECISIONS.md. Mocks only in tests. Timeouts, retries/backoff, per-user rate limits and daily
   caps, clear UI errors, no logging of images or full prompts. In-app disclosure + privacy policy draft
   note that photos and wardrobe/chat context go to a third-party AI provider.
   Cost efficiency without reducing quality:
   - Model routing: cheap fast model for garment vision tagging and intent detection; stronger model
     only for Adèle's conversational replies. Both configurable by env.
   - Use the existing rule-based outfit engine to generate/rank candidates; the LLM explains and converses.
   - Downscale images before sending to the vision model (smallest size that keeps accuracy).
   - Never re-analyze an image with confirmed metadata unless the user asks.
   - Send Adèle a relevant wardrobe shortlist (reuse existing shortlist logic), not the whole wardrobe.
   - Use provider prompt caching for the static system prompt and fashion knowledge.
   - Summarize long conversation history instead of resending it all.
   - Log token usage per request type (no content) to measure real cost per user.
   - Evaluation set: ≈20 synthetic garment images + ≈10 typical Adèle prompts (no real personal data)
     and a script comparing a cheap vs a stronger model side by side. Record results in
     OWNER_DECISIONS.md.
5. Closed-beta gating and security: invite-only registration (codes or env allowlist) + CLI to create
   invites; strict CORS from env, secure headers, SECRET_KEY required in prod, auth rate limiting,
   upload limits, safe errors; privacy/terms pages from docs/compliance drafts marked DRAFT, linked from
   login/register/footer; password reset behind a config flag or logged as an owner decision.
   Consent and future custom model:
   - Optional opt-in (default OFF) allowing garment photos and metadata corrections to be used to
     improve Assorti's recognition model; changeable anytime in settings; turning it off excludes data
     going forward; account deletion removes it. Matching clause in the privacy policy draft (DRAFT).
   - Store user corrections to AI metadata in a structured, exportable way (review
     backend/app/ai/styling/correction_dataset.py), only for opted-in users. Don't build or train a
     model now.
   - OWNER_DECISIONS.md: "Custom model: revisit after beta, once enough opted-in corrections exist."
6. Production config (no deploy): Docker with backend + PostgreSQL + web built and served by Caddy
   (HTTPS); migrations on deploy; health checks; structured logs; .env.example documented;
   backup + restore scripts with a restore tested on a disposable Postgres container;
   docs/DEPLOY.md for managed platform and VPS paths. Reuse/clean the existing deploy/ package.
   Logging hygiene: make sure image tokens (?token=...) and other secrets are redacted from access
   logs (backend and Caddy).
7. Quality gate: CI green (backend, frontend tests + build, mobile tsc, scoped lint; desktop non-blocking);
   Playwright e2e smoke with mocked AI: invite register → login → add item with photo → review/confirm →
   outfit → chat → logout → delete account. Move root design docs into docs/, update FEATURES.md.
8. Handoff: docs/BETA_READINESS.md — done checklist with evidence; what only the owner can do
   (hosting, accounts, AI key, domain, legal review, first invites); 15-minute manual test script;
   risks and next steps (mobile, Hebrew/RTL, accessibility). Then stop and summarize.


### Remaining order (handoff 2026-12-02)

Follow this order for everything still ahead. It supersedes the leftover sequence of phases 3.5c–8 where they disagree. Requirements already written under phases 4, 5, 6, and 8 still apply to the matching step below.

1. Batch upload (see `docs/features/BATCH_UPLOAD.md`).
2. Onboarding screen.
3. Cloud AI provider (phase 4) — see `docs/features/PHASE4_CLOUD_AI.md` and the phase 4 requirements above.
4. Invites + consent (phase 5).
5. Production server (phase 6).
6. Manual QA — the short manual test script from phase 8, not an automated suite.
7. Launch — phase 8 handoff (`docs/BETA_READINESS.md`). Then stop.

### Deferred

Not on the path to launch. Do not start these before Launch.

- Calendar (the route stays; it is hidden from navigation).
- Weather and the City field.
- More dark mode.
- Full Playwright. Phase 7's CI gate and its one smoke journey are not this item; a large end-to-end suite is deferred.
