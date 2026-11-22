# Launch Progress

Tracks phase-by-phase progress toward the closed web beta. See `docs/LAUNCH_PLAN.md` for the
full mission text and hard rules, and `docs/OWNER_DECISIONS.md` for defaults picked along the way.

Branch: `beta-launch`.

## Checklist

- [x] Phase 0 — Setup: CLAUDE.md, docs/LAUNCH_PLAN.md, docs/LAUNCH_PROGRESS.md.
- [x] Phase 1 — Finish WIP web photo-first upload fix.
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

**Phase 1 (done)**
- Root cause of the 422: the shared Axios instance (`frontend/src/services/http.ts`) sets a
  global `Content-Type: application/json` default. Axios's default `transformRequest` checks
  `headers.getContentType()`; when it resolves to an `application/json` content type and the
  request body is a `FormData`, axios serializes the FormData to a JSON string instead of sending
  it as multipart (`node_modules/axios/lib/defaults/index.js`, the `isFormData` branch). That is
  why the backend's `UploadFile = File(...)` dependency failed FastAPI's request validation (422).
  Reproduced this directly against the real backend using the repo's actual `axios` package
  (`/tmp/verify_upload.mjs`, not committed): posting the same `FormData` with the default
  `Content-Type: application/json` header reproduced the exact `422 {"loc": ["body", "image"]}`
  error; overriding `Content-Type: undefined` on that same request returned `200` with a
  populated `image_path` and `analysis_status: "queued"`.
  Note: the WIP commit's theory that the `File` was "appended without filename" did not hold up
  under testing — a `File` object already carries its own `.name`, so `formData.append("image", file)`
  sends the correct filename even without a third argument, as long as the Content-Type is not
  forced to JSON. The explicit `image.name || "garment.jpg"` filename argument added in
  `frontend/src/services/clothingItemService.ts` is harmless but was not the actual fix; the
  `Content-Type: undefined` override is what fixes the 422.
- The missing piece was the "1-line edit" in `frontend/src/pages/WardrobePage.tsx`: the WIP
  commit added a `submitError` prop to `AddClothingModal` (to surface `getApiErrorMessage` failures
  inside the modal, e.g. a failed analyze-photo submit) but never passed `submitError={mutationError}`
  when rendering `<AddClothingModal>`. Added that prop wiring.
- Confirmed the photo-first flow in `AddClothingModal`/`WardrobePage`/`GarmentAnalysisDialog`
  already matches the mission's description by reading the code: pick photo → "Analyze photo"
  with no required fields → `GarmentAnalysisDialog` shows upload/queued/analyzing progress →
  review prefilled from `fashion_metadata` on Confirm → validation only applies in manual/edit
  mode → analysis failure offers Retry and "Fill in details manually" (routes to the edit form) →
  a separate "Add without photo" path requires name+category → closing the `AddClothingModal`
  mid-analysis is safe because `analysisItem`/upload state live in `WardrobePage` (the parent),
  not in the modal that unmounts.
- Live-verified the upload step against a local SQLite backend (`alembic upgrade head`,
  `uvicorn` on 127.0.0.1:8000) using a real JPEG: registered a throwaway user via the API, created
  a placeholder clothing item, and drove the exact `ClothingService.uploadImage` request shape
  through the repo's real `axios` dependency — `200 OK`, file written under `uploads/`,
  `analysis_status` transitioned to `queued`. Cleaned up the throwaway user/items afterward.
  No browser-automation tool was available in this environment, so this verifies the network-layer
  fix end-to-end rather than a full UI click-through; Phase 7's Playwright e2e smoke will cover the
  UI path.
- Ran `cd frontend && npm test` (11 passed) and `npm run build` (tsc -b + vite build): both green.

**Phase 1 manual-test fixups (same session, 2026-11-22, done)**
- Manual click-through of Phase 1 surfaced two real bugs (full write-up in
  `docs/OWNER_DECISIONS.md`):
  1. Images rendered as broken-image icons: `GET /uploads/...` required an `Authorization`
     header, which `<img>` tags can't send. Fixed with a short-lived scoped image token
     (`GET /api/v1/auth/image-token`, `?token=` query param on `/uploads/...`), cached in
     memory on the web client and refreshed before expiry; mobile's header-based auth is
     unchanged.
  2. Garment vision analysis failed with truncated JSON: the hardcoded `num_ctx=1024` /
     `num_predict=256` left no room for the model's prompt+image (~2000 tokens) plus its
     JSON output, so Ollama returned `done_reason=length`. Replaced with configurable
     `VISION_NUM_CTX` (4096) / `VISION_MAX_OUTPUT_TOKENS` (768), and truncation is now a
     distinct, clearly logged failure (`garment_analysis_vision_truncated`) instead of a
     generic JSON parse error.
- Added backend tests (`tests/api/test_image_access.py`, truncation regression in
  `tests/ai/test_garment_analyzer.py`) and frontend tests (`utils/imageToken.test.ts`,
  `utils/imageUrl.test.ts`). Full backend suite (1476 passed), frontend `npm test`/`npm run
  build`, and the CQRS-scoped `ruff check` are green.
- Live-verified against the real local backend + Ollama (`qwen3-vl:2b-instruct`) with a
  real garment photo already present in the local dev `uploads/` tree (not committed): the
  image loaded via the scoped token (200, correctly 401 with no credentials), and analysis
  reached `pending_review` with populated `fashion_metadata` (`num_ctx=4096`,
  `done=True reason=stop`, no truncation). Cleaned up the throwaway accounts afterward.
