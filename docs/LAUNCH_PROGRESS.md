# Launch Progress

Tracks phase-by-phase progress toward the closed web beta. See `docs/LAUNCH_PLAN.md` for the
full mission text and hard rules, and `docs/OWNER_DECISIONS.md` for defaults picked along the way.

Branch: `beta-launch`.

Calendar is no longer a placeholder: a month view assigns one saved outfit to a day
(`calendar_entries`) and the sidebar link is back. `docs/features/` had no calendar spec.

Playwright covers register, upload, Adèle, language direction, and first-login consent (`npm run test:e2e`).

Production stack: `docker-compose.prod.yml` builds the backend and the Nginx web image. Secrets stay in an uncommitted `.env`. Health is `GET /api/v1/health`.

VPS Ollama: `scripts/setup_vps.sh` installs Docker on Ubuntu 24.04, clones the repo, copies `.env.example`, installs Ollama, and pulls `gemma3:4b`. `scripts/check_vps_health.sh` checks `GET /api/v1/health` and `localhost:11434`. See `docs/VPS_SETUP.md`.

Security: image tokens are not account sessions, rate limits use the proxy-appended client address, Nginx redirects HTTP to HTTPS, and Ollama listens on localhost. Invites are single-use, owner-only, and kept out of the Nginx log. Wardrobe, chat, and uploads require terms acceptance.

## Checklist

- [x] Phase 0 — Setup: CLAUDE.md, docs/LAUNCH_PLAN.md, docs/LAUNCH_PROGRESS.md.
- [x] Phase 1 — Finish WIP web photo-first upload fix.
- [x] Phase 2 — Account basics in web (logout, profile/password persistence, account deletion).
- Phase 3 — Real Adèle in web (backend conversations + SSE, replacing the mock). Split into parts
  (large phase; see "Efficiency" in CLAUDE.md):
  - [x] Phase 3a — Replace the web mock with the real backend conversation API + SSE streaming;
    Stop (abort + server cancel); graceful errors.
  - [x] Phase 3b — Persisted conversation list (list/open/rename/delete).
  - [x] Phase 3c — Backend outfit cards in chat with save + feedback.
- Phase 3.5 — Visual and UX polish (web/mobile theme parity, consistent components, screenshots).
  Split into parts (large phase; see "Efficiency" in CLAUDE.md):
  - [x] Phase 3.5a — Shared design foundation: CSS design tokens aligned with mobile's theme
    (colors/spacing/typography), consistent base components (buttons, inputs, selects, modals,
    cards, badges, toasts); mobile-first and responsive from the start.
  - Phase 3.5b — Apply the foundation across all web screens, including a new main-screen figure
    (realistic croquis-style silhouette replacing the current mannequin illustration). Split into
    two parts:
    - [x] Phase 3.5b-1 — Main/home (dashboard) screen, including the new main-screen figure, plus
      login and register screens.
    - [x] Phase 3.5x — Garment classification quality (inserted ahead of 3.5b-2 by owner request;
      see its own session log entry below). Owner bug report: a denim A-line midi skirt classified
      with Subtype "Maxi Skirt", Wardrobe category "Dresses", material at a fabricated 45%
      confidence, and seasons/occasions/secondary colors left empty.
    - [x] Phase 3.5-direction — Three design directions (static pages, screenshots, comparison
      in `docs/design/DIRECTIONS.md`) after owner feedback that the UI looks unprofessional;
      plus the sidebar "View profile" and birth-date-default bugs. **Waiting for the owner to pick
      A, B, or C before 3.5b-2.**
    - [x] Phase 3.5b-2, part 1 — Approved `docs/design/DESIGN_SPEC.md` applied: design tokens,
      self-hosted fonts, logo/branding/renaming, navigation (sidebar + phone bottom bar +
      Calendar placeholder page), evening mode setting, accessibility (skip link, landmarks,
      heading order, `/accessibility` page), and a deeper restyle of Home, Wardrobe, and the
      wardrobe empty state (arch tiles, olive chips, Adèle note, no flat-lay). Birth date and
      account-ID small fixes. App-wide token/colour/font cleanup, but **not** yet a structural
      restyle of: Outfits, Stylist, the garment analysis/review dialog, or login/register beyond
      the logo swap. See `docs/OWNER_DECISIONS.md` ("Phase 3.5b-2 (part 1)") for scope decisions.
    - [x] Phase 3.5b-2, part 2 (revision 2) — the owner rejected part 1's implementation as
      "dated and SaaS-like" and revised `docs/design/DESIGN_SPEC.md` directly (§11 "Luxury
      rules", mandatory) with regenerated mockups (no arches, olive-khaki, Adèle photo, simple
      profile). Fixed, in the order given: (1) tokens synced to the revised palette/radii; (2)
      every gradient and hard-coded rgba()/hex colour removed app-wide, plus a CSS guard test;
      (3) every arch-shaped tile replaced with 3:4 `var(--radius-frame)` frames; (4) uppercase
      letter-spaced labels stripped everywhere, eyebrows converted to Cormorant italic, oversized
      page titles capped at 44px; (5) Adèle's real photos wired into the stylist chat and Home;
      (6) Home rebuilt to the spec's information architecture (greeting, Today's Look, Add a
      piece, pieces to review, Ask Adèle, wardrobe colour palette, recently added), replacing the
      old filters/search/stats dashboard entirely; (7) Profile rebuilt to the compact mockup
      (About you, Your style, Appearance, Account); (8) wardrobe card Edit/Delete moved into a
      keyboard-accessible ⋯ menu, colour badges got a full accessible name; (9) the stylist
      assistant bubble's dark-on-dark contrast bug fixed, plus several related Evening-mode
      contrast regressions caught during review; (10) Outfits' empty state, Login, and Register
      brought onto the same flat/sentence-case/token-only rules; (11) sidebar logo resized to spec.
      Full decision log in `docs/OWNER_DECISIONS.md` ("Phase 3.5b-2 (part 2, revision 2)").
      **Not done:** a full component-pattern restyle of Outfits/Stylist/the garment analysis
      dialog beyond token cleanup and the specific fixes above (their layouts/components are
      token-compliant and visually consistent, but not redesigned to new spec-specific patterns
      the way Home and Profile were); the first-visit/empty-wardrobe screen's content still
      doesn't match mockup `08-phone-first-visit.png`'s "3 steps" layout (`adele-full.jpg` is
      unused). Neither was named in the owner's 11-item punch list for this pass.
    - Phase 3.5b-2, part 3 (revision 3, "Quiet luxury") — the owner rejected revision 2 as "too
      big, not luxurious, fussy" and sent a new REVISION 3 block in `docs/design/DESIGN_SPEC.md`
      (overrides everything below it) with four new mockups (`01-home`, `02-wardrobe`,
      `11-profile`, `12-chat`) as the reference for every page: 38/40px controls, 2px radius
      everywhere (no pills except chat suggestion chips), no shadows, hairline-separated sections,
      English-only copy, a plain-text sidebar. In progress, one commit per item:
      - [x] Item 1 — Tokens and scale synced; CSS guard still passing.
      - [x] Item 2 — Language: every French eyebrow string removed app-wide; greeting is now
        time-of-day English ("Good morning/afternoon/evening, {name}"); theme labels are "Match
        device/Light/Dark" (values unchanged, labels only).
      - [x] Item 3 — Sidebar rebuilt: 24px wordmark, plain-text nav rows with a 2px bordeaux
        active-line (no icons, no pill fill), footer is just name/Log out/Accessibility.
        AppLayout content width narrowed to ~1000px per the new scale. Bottom bar flattened.
      - [x] Item 4 — Home rebuilt: Today's Look is now a two-column layout (garment frames +
        a side-by-side Adèle note), Add a piece/pieces-to-review/Ask Adèle merged into a
        two-column hairline section, wardrobe colours are one stacked bar + dot legend, and
        empty sections (colours, recently added) hide outright.
      - [x] Item 5 — Wardrobe rebuilt: underline search + Filter/Add-a-piece buttons, new
        CategoryTabs (text + live counts + underline active state), cards use
        object-fit: contain frames with a real favourite toggle, clickable "To review"
        badge, and just name/category under the image (no metadata table).
      - [x] Item 6 — Chat rebuilt: asymmetric bubbles (Adèle plain text + avatar/name/time, user
        in a noir bubble), role="log", real backend follow_up_suggestions wired into the
        suggestion chips, right rail now adele-full.jpg + Conversations list. SSE/streaming/
        persistence logic untouched. ⚠️ Flagged: outfit-card Like/Dislike removed per the
        mockup — see OWNER_DECISIONS.md.
      - [x] Item 7 — Profile rebuilt: two-column hairline sections (Personal details/Style
        preferences/Appearance/Account), new ChipGroup (square chips + colour dot + ✓ +
        "add your own") for colours/styles/occasions/brands. Backend: style-preference lists
        already accepted free text (no enum, no migration needed) — added trim/40-char/
        30-per-list/case-insensitive-dedup normalization + one backend test. Dropped the
        "seasons" chip group from the UI (not in the mockup) — see OWNER_DECISIONS.md.
      - [x] Item 8 — Remaining pages restyled to the same scale/radius/pill rules: Outfits
        (toolbar/filters mirror Wardrobe's pattern, sort moved into the filter panel),
        garment review + Add/Create-outfit dialogs (found and fixed a real dark-on-dark
        header contrast bug pre-dating this revision, not just a style pass), Calendar
        placeholder, Login/Register (title/logo resized to the new caps). Accessibility page
        was already compliant. Re-audited Evening mode for the "theme-locked token paired
        with the wrong half of a flipping pair" bug class — no further instances found.
      - [x] Item 9 — Garment photos: every garment frame (GarmentFrame, WardrobeCard,
        ClothingSelector, OutfitCard/Preview, Add-piece preview, review dialog) uses
        object-fit: contain with ~8% padding on --color-tile, never cropping/overflowing.
        Backend: `image_crop` (JSON) added to `clothing_items` (migration 0015), threaded
        through the event-sourced aggregate/projection field whitelists;
        `ClothingItemService.update_image_crop`/`remove_image` + their CQRS commands/handlers +
        `PUT /clothing-items/{id}/image/crop` and `DELETE /clothing-items/{id}/image` routes;
        replacing a photo clears any stale crop; removing a photo deletes stored files but keeps
        the item (shows "Add a photo"). Frontend: a non-destructive crop tool in the review
        dialog (3:4 frame, drag-to-pan, zoom slider, 90° rotate, reset, keyboard-accessible via
        arrow keys + native range/button controls), plus Replace photo / Remove photo (with a
        confirm dialog). The pan/zoom/rotate ↔ saved-crop math is pure and unit-tested
        (`utils/garmentCrop.ts`). ⚠️ Flagged: the saved crop is only rendered in the review
        dialog, and the same saved crop is now re-applied on wardrobe, home, outfit,
        and chat garment images. Tests added: 3 backend (crop set/clear, crop requires an existing
        image, remove keeps the item) + 1 migration up/down check + 12 frontend (8 pure-math
        cases incl. a 90°-rotation round trip, 4 cropper-component cases) + 3 dialog
        photo-action cases (no-image placeholder, remove-confirm flow, replace-photo flow).
        `ruff check backend/app/cqrs tests/cqrs --ignore E501`, `make test-backend`, `tsc -b`,
        `vitest run`, and `npm run build` all green.
  - [ ] Phase 3.5c — Loading skeletons, empty states, friendly errors, responsive QA on
    phone/tablet/laptop widths, basic accessibility, before/after screenshots in
    docs/screenshots/ (synthetic data only).
- [x] Phase 4 — Production AI stays Ollama (no third-party API, no API key).
  `OLLAMA_BASE_URL` defaults to `http://localhost:11434`; production sets it to the private VPS.
- [ ] Phase 5 — Closed-beta gating and security (invites, CORS, headers, rate limits, legal pages).
- [ ] Phase 6 — Production config (Docker + Postgres + Caddy, backups, DEPLOY.md). No deploy.
- [ ] Phase 7 — Quality gate: CI green, Playwright e2e smoke, docs cleanup.
- [ ] Phase 8 — Handoff: docs/BETA_READINESS.md, manual test script, risks and next steps.

## Session log

### Phase 4 — 2026-12-02

Production chat and vision stay on Ollama. `OLLAMA_BASE_URL` selects the endpoint:
local `http://localhost:11434` when unset, or the private VPS URL in production.
Docker Compose hostnames `ollama` and `host.docker.internal` still map to the local
default so a host-side backend does not call them. No API key.

Tests: `tests/ai/test_ollama_gateway.py` (unset default, remote URL kept, docker hosts).
Suites: `npm test` 116 passed; `pytest tests/ -q` 1628 passed, 35 skipped.
The pytest process then exits 139 during interpreter shutdown, after the pass summary.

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

### Session 1 — Phase 2 — 2026-11-22

**Phase 2 (done)**
- Found three stubs on `ProfilePage`: `ProfileForm` only set a "Profile details saved locally."
  message (no API call at all), `ChangePasswordCard` only validated locally ("Backend
  integration is pending."), and `StylePreferences`'s "Save Preferences" button just set a
  "...saved locally." message — none of the three ever reached the backend. There was also no
  logout button anywhere in the web app (`AuthContext.logout()` existed and worked, but no
  component called it) and no account-deletion UI at all, despite `DELETE /api/v1/auth/me`
  already being fully implemented and heavily tested at the service layer
  (`tests/privacy/test_account_and_isolation.py`, `tests/qa/test_*erasure*`).
- Backend: added `PUT /api/v1/auth/me/style-preferences` (new `StylePreferencesRequest` schema,
  `UpdateStylePreferencesCommand`/handler, `AuthService.update_style_preferences`, registered in
  `cqrs/registration.py`), storing the brand/color/occasion/season/style chips under a new
  `style_preferences["taste"]` key so they never collide with the existing `"profile"` key
  (`update_profile`) or the AI-learned keys `recommendations.py` writes on the same JSON column.
  Added a `bio` field to `UpdateProfileRequest`, persisted into
  `style_preferences["profile"]["bio"]` (web's Personal Information form has a Bio field that
  mobile's does not — kept per "web richer than mobile" rather than dropped). Full design/reasoning
  in `docs/OWNER_DECISIONS.md`.
- Frontend: `authService.ts` gained `updateProfile`, `updateStylePreferences`, `changePassword`,
  `deleteAccount`; `AuthContext` exposes all four (wrapping errors via `getApiErrorMessage` like
  the existing `login`/`register`). `ProfileForm` now reads its initial values back out of
  `user.style_preferences.profile` (previously always reset phone/birth date/city/bio to `""` on
  reload, even though nothing was ever saved) and its submit handler calls the real
  `updateProfile` instead of only lifting local state. Because `update_profile` replaces the
  whole `"profile"` sub-dict and web has no UI for gender/address/postal_code (mobile does),
  `ProfilePage.handleProfileSave` reads those three fields back out of the user's existing saved
  profile and resends them unchanged, so saving from web can't silently erase values set from
  mobile. `ChangePasswordCard` and `StylePreferences` now call the real endpoints with
  loading/error/success state. Added a visible "Log out" button to `Sidebar` and a new
  `DeleteAccountCard` (type-your-email-to-confirm gate before the destructive call fires) on
  `ProfilePage`.
- Tests added: backend — extended `tests/api/test_authentication_flow.py`'s router-level fixture
  to dispatch `UpdateProfileCommand`/`ChangePasswordCommand`/`UpdateStylePreferencesCommand`, plus
  5 new tests (profile persists across reload, duplicate-email rejection, password change + old
  password rejected after, wrong-current-password rejection, style preferences merge without
  clobbering the profile key). Frontend — `authService.test.ts` (4 tests: each new service call
  hits the right endpoint/payload) and `DeleteAccountCard.test.tsx` (3 tests: button disabled
  until the typed email matches, confirmed deletion calls `deleteAccount`, failure re-enables the
  button and shows the error).
- Suite results: backend full suite `1481 passed, 31 skipped` (up from 1476 passed); backend
  CI-scoped `ruff check backend/app/cqrs tests/cqrs --ignore E501` clean; frontend `npm test`
  `9 files / 28 passed` and `npm run build` (tsc -b + vite build) clean; mobile `npx tsc --noEmit`
  clean (no mobile files touched — sanity check only, per the hard rule that mobile tsc must keep
  passing). `gitleaks protect --staged` found no leaks.
- Live-verified end-to-end against the real local SQLite backend with a throwaway account
  (register → login → `PUT /auth/me` with profile+bio, confirmed via `GET /auth/me` after →
  `PUT /auth/me/style-preferences`, confirmed the `"profile"` key was untouched →
  `PUT /auth/me/password`, confirmed the old password then gets `401` and the new one `200` →
  `DELETE /auth/me`, confirmed `204` then the old token gets `401`). No browser-automation tool
  available in this environment, so this verifies the full HTTP-layer flow rather than a UI
  click-through; Phase 7's Playwright e2e smoke will cover the UI path.

**Manual test checklist for the owner (web, local dev):**
1. Log in, go to Profile. Edit first/last name, phone, birth date, city, and bio; click
   "Save Information". Reload the page — all fields should still show the saved values (not
   reset to blank).
2. Try saving with an email already used by another account — should show a clear inline error,
   not a silent failure.
3. In Style Preferences, toggle a few chips and click "Save Preferences"; reload — selections
   should persist. Re-check the Personal Information fields are still intact after this (should
   not be reset).
4. In Change Password, submit the wrong current password — should show an inline error. Then
   submit the correct current password with a valid new one — should succeed; log out and log
   back in with the new password.
5. Click "Log out" in the sidebar — should return to the login screen.
6. On Profile, click "Delete Account" — the destructive button should stay disabled until you
   type your exact account email into the confirmation field. Confirm deletion on a throwaway
   test account only — this is irreversible and erases the wardrobe, outfits, and conversations.

### Session 1 — Phase 3a — 2026-11-22

**Phase 3a (done)**
- Replaced the client-side mock (`frontend/src/services/aiService.ts`, deleted) with a real
  `frontend/src/services/conversationService.ts` that talks to the existing, already-fully-built
  backend conversation/SSE API (`backend/app/ai/routers/conversations.py` — `POST /conversations`,
  `POST /conversations/{id}/chat/stream`, `POST /conversations/{id}/chat/cancel`). The web client
  uses a raw `fetch` + `ReadableStream` reader for the SSE stream (axios doesn't stream cleanly in
  the browser) and a hand-rolled `parseSseChunk`/`appendStreamingToken` pair ported from mobile's
  `mobile/src/api/sse.ts`/`chatUtils.ts` to read `event: <kind>\ndata: <json>\n\n` frames and
  dedupe cumulative-vs-incremental token transports identically to the mobile client.
- `useStylist.ts` keeps the existing within-session multi-conversation shape (`conversations[]`,
  `activeConversation`, rename/delete — all still local-only, unchanged from before) so nothing
  user-facing regresses, but each conversation now lazily creates a real backend conversation
  (`POST /conversations`) on its first message (matching mobile's `ensureConversation` pattern)
  instead of always being backend-less. Sending a message streams tokens into an optimistic
  assistant placeholder and finalizes it with the server's real message once a `done` event
  arrives; live verification showed this particular model/intent path emits only `status` +
  `done` (no `token` events), and the implementation already falls back correctly to the full
  `done` content in that case.
- Added a Stop control to `ChatWindow` (replaces the send button while a reply is generating):
  aborts the local `fetch` via `AbortController` *and* calls the server's
  `POST /chat/cancel?request_id=...` — matching mobile's "abort + server cancel" parity
  requirement exactly, not just a client-side abort. On cancellation the in-progress assistant
  reply is discarded entirely (not kept as a partial answer), same as mobile's ChatScreen.
  Errors with no streamed content are shown inline and discard the empty placeholder; errors that
  arrive after some tokens already streamed keep the partial reply visible instead of wiping it.
- Recommendations stay an empty array for now — rendering backend-driven outfit cards from
  `structured_response`/`structured_payload` is explicitly Phase 3c's job; `RecommendationPanel`
  already has a correct empty state, so this isn't a regression.
- Tests added: `conversationService.test.ts` (5 tests — SSE frame parsing with a trailing partial
  frame, token dedup for both cumulative and incremental transports, a full stream-to-`done` happy
  path, a server-side `cancelled` event throwing `StreamCancelledError`, a non-OK response mapping
  to a friendly message) and `useStylist.test.tsx` (3 tests — lazy conversation creation + token
  streaming + finalization, an empty-placeholder-removed-with-error failure path, and Stop calling
  both the local abort and `cancelGeneration` while discarding the in-flight reply without an
  error).
- Suite results (reported quietly per the new Efficiency rules — summary lines only): frontend
  `npx vitest run --reporter=dot` → `11 files / 36 passed`; `npm run build` (tsc -b + vite build)
  clean. No backend files changed this phase, so the backend suite was not re-run. Mobile
  `npx tsc --noEmit` clean (sanity check only; no mobile files touched).
- Live-verified once, at the end of the phase, against the real local backend (SQLite + the local
  Ollama `llama3.2` model, no mocks): registered a throwaway account, created a conversation,
  streamed `POST /conversations/{id}/chat/stream` via `curl -N` and confirmed well-formed
  `status`/`done` SSE frames with a real Adèle reply and `intent: outfit_recommendation`, called
  `POST /chat/cancel` (200), then deleted the throwaway account (204) to clean up. No
  browser-automation tool is available in this environment, so this verifies the HTTP/SSE
  contract the frontend code depends on rather than a UI click-through; Phase 7's Playwright
  smoke test will cover the browser path, and this phase's own vitest suite covers the
  frontend-side streaming/cancel/error logic directly.

**Manual test checklist for the owner (web, local dev, with a local Ollama model running):**
1. Open the AI Stylist page, send a message with no prior conversation — a new backend
   conversation should be created transparently (check `GET /api/v1/conversations` returns it
   afterward) and Adèle's real reply should appear (not the old canned mock text).
2. While Adèle is replying, click the Stop button — the in-progress reply should disappear
   (not be left half-written), and no error should appear.
3. Turn off the local backend (or Ollama) and send a message — a clear inline error should
   appear instead of a silent hang or a crash.
4. Click "New Session" a few times and switch between sessions in the history sidebar — each
   should keep its own message history for the rest of the browser session (full persistence
   across reloads is Phase 3b).

### Session 1 — Phase 3b — 2026-11-22

**Phase 3b (done)**
- Mobile's `ChatScreen`/`chatService` only persists a single active conversation id (AsyncStorage)
  and has `listConversations`/`getConversation` but no rename/delete UI at all — the backend
  (`backend/app/ai/routers/conversations.py`) already fully implements `GET /conversations`
  (paginated, ordered by `updated_at desc`), `GET /conversations/{id}` (with messages), `PATCH
  /conversations/{id}` (rename), and `DELETE /conversations/{id}`. The web UI
  (`ConversationHistory.tsx`) already had rename/delete controls wired to `useStylist`, but every
  one of `conversations`/`openConversation`/`renameConversation`/`deleteConversation` was
  in-memory-only (Phase 3a's lazy-create-on-first-message was the only backend touchpoint) — the
  mission's "list/open/rename/delete" requirement for web is explicitly richer than mobile here,
  which the hard rules allow.
- `conversationService.ts`: added `listConversations`, `getConversation`, `renameConversation`,
  `deleteConversation` thin wrappers over the four endpoints above.
- `useStylist.ts`: on mount, fetches the persisted conversation list in parallel with the wardrobe
  snapshot; if any conversations exist, replaces the default local-only session with the real
  list and auto-opens the most recently updated one (list messages are fetched lazily, not in the
  list call). `StylistConversation` gained a `messagesLoaded` flag so `openConversation` fetches a
  conversation's messages via `GET /conversations/{id}` only the first time it's opened, not on
  every click. `renameConversation`/`deleteConversation` now call the backend
  (`PATCH`/`DELETE`) when the conversation has a `backendId`; rename applies optimistically and
  reverts the title + surfaces an error on failure, and delete only removes the conversation
  locally after the backend confirms the delete (keeping it, with an error, if the request fails)
  so a failed delete can't silently desync the UI from the server. Conversations that are still
  local-only (not yet backend-persisted, e.g. a brand new "New Session" with no message sent yet)
  keep the pre-existing local-only rename/delete behavior, unchanged.
- Tests added (`useStylist.test.tsx`, new `describe` block, 5 tests): loads the persisted list on
  mount and auto-opens the most recently updated conversation; lazily fetches a conversation's
  messages the first time it's opened and does not refetch on a second open; renames a persisted
  conversation on the backend (happy path); reverts the title and surfaces an error when the
  rename request fails; deletes a persisted conversation on the backend, keeping it locally (with
  an error) if the delete request fails, then succeeding on retry. Also added
  `listConversations`/`getConversation`/`renameConversation`/`deleteConversation` to the existing
  mock of `conversationService` (with a default empty-list resolution) so Phase 3a's three
  existing tests, which don't exercise history loading, keep passing.
- Suite results: frontend `npx vitest run --reporter=dot` → `11 files / 41 passed`; `npm run
  build` (tsc -b + vite build) clean. No backend files changed this phase, so the backend suite
  was not re-run. Mobile `npx tsc --noEmit` clean (sanity check only; no mobile files touched).
- Live-verified once, at the end of the phase, against the real local backend (SQLite, no mocks):
  registered a throwaway account, created two conversations, sent a message to the first (so it
  has real content), confirmed `GET /conversations` lists both ordered by `updated_at desc`,
  `GET /conversations/{id}` returns the full message history for the first, `PATCH
  /conversations/{id}` renames the second and bumps its `updated_at`, and `DELETE
  /conversations/{id}` returns `204` and removes it from a subsequent list call. Deleted the
  throwaway account (`204`) to clean up. No browser-automation tool is available in this
  environment, so this verifies the HTTP contract the frontend code depends on rather than a UI
  click-through; Phase 7's Playwright smoke test will cover the browser path, and this phase's own
  vitest suite covers the frontend-side list/open/rename/delete logic directly.

**Manual test checklist for the owner (web, local dev):**
1. Have at least two existing styling sessions with messages in them (from a prior login).
   Reload the AI Stylist page — the history sidebar should show both sessions, and the most
   recently used one should open automatically with its full message history (not reset to the
   empty welcome message).
2. Click an older session in the history sidebar the first time — its messages should load (brief
   moment is fine); clicking it again should feel instant (no repeated loading).
3. Rename a session via the pencil icon — reload the page and confirm the new name stuck.
4. Delete a session via the trash icon — it should disappear immediately and stay gone after a
   reload.
5. Turn off the local backend, then try renaming or deleting a session — it should show a clear
   inline error and the sidebar should not silently lose the session.

### Session 1 — Phase 3c — 2026-11-22

**Phase 3c (done)**
- Backend already fully supported this: `AdelleStructuredResponse.generated_outfit`
  (`backend/app/ai/schemas/structured_response.py`) is attached to every assistant message
  (`structured_payload`) and to the per-turn result (`structured_response`), `POST /outfits` +
  `POST /outfits/{id}/items` (`backend/app/api/outfits.py`) already supported `generated_by`/
  `source_conversation_id`/`style_label`/`color_strategy`, and `POST /recommendations/feedback`
  (`backend/app/api/recommendations.py`) already recorded up/down/heart ratings — none of these
  needed backend changes. Mobile's `OutfitRecommendationCard`/`chatUtils.ts` (save by
  create-outfit-then-add-each-item; feedback by rating + item ids) was the reference
  implementation for web.
- Added `frontend/src/types/stylistResponse.ts` (typed `AdelleStructuredResponse`/
  `GeneratedOutfitRecommendation`, mirroring the backend schema) and used it to replace the
  loose `Record<string, unknown>` typing on `conversationService.ts`'s `structured_payload`/
  `structured_response`.
- `useStylist.ts`: each `StylistMessage` now carries an optional `outfit` field, extracted via a
  new `extractGeneratedOutfit` (prefers `structured.generated_outfit`; falls back to a minimal
  card from `recommended_item_ids` + the explanation summary when only the older recommendation
  fields are populated, mirroring mobile's fallback) — wired into both the live streaming
  finalize step and historical message loading, so outfit cards reappear correctly after a page
  reload.
- New `frontend/src/components/stylist/OutfitRecommendationCard.tsx`, rendered inline under each
  assistant chat bubble (`ChatMessage.tsx`) exactly where mobile's `ChatScreen` renders its card —
  not in a side panel. Save calls new `OutfitService.saveGeneratedOutfit` (creates the outfit
  with `generated_by: "adele"` + `source_conversation_id`, then loops `OutfitService.addItem` per
  item id — new methods on `outfitService.ts`, `types/outfit.ts` extended with the 4 new
  backend-supported fields). Like/dislike calls a new `recommendationService.ts`
  (`RecommendationService.sendFeedback`). A "Suggest another" button resends a canned prompt via
  the existing `onSendMessage` path.
- Removed the pre-existing `RecommendationPanel`/`RecommendationCard` side-panel components from
  `StylistPage.tsx` and deleted their files: `activeConversation.recommendations` was hardcoded to
  `[]` everywhere (confirmed in Phase 3a's notes) and the "Save outfit"/"Open outfit" buttons only
  ever showed a "will connect when styling endpoints are available." placeholder — this panel
  never rendered real data, unlike the mocked `AIService.ts` Phase 3a already deleted outright.
  Its one working action, "Generate another", is preserved as each real card's "Suggest another"
  button, so no functioning capability was lost.
- Tests added: `recommendationService.test.ts` (2 — correct payload shape posted, error
  propagation), `outfitService.test.ts` (2 — `saveGeneratedOutfit`'s create-then-add-each-item
  sequence with the right payload, error propagation when adding an item fails),
  `OutfitRecommendationCard.test.tsx` (4 — save success/failure, feedback posts the right
  rating+item ids, "Suggest another" resends the canned prompt), and 2 new `useStylist.test.tsx`
  cases (outfit attached to a freshly streamed assistant message; outfit re-extracted from a
  reloaded conversation's `structured_payload`).
- Suite results: frontend `npx vitest run --reporter=dot` → `14 files / 51 passed` (10 new);
  `npm run build` (tsc -b + vite build) clean. No backend files changed this phase, so the backend
  suite was not re-run. Mobile `npx tsc --noEmit` clean (sanity check only; no mobile files
  touched). `gitleaks protect --staged` found no leaks.
- Live-verified once, at the end of the phase, against the real local backend (SQLite, no
  mocks, no browser-automation tool available): registered a throwaway account, created a
  clothing item and a conversation, drove the exact `OutfitService.saveGeneratedOutfit` request
  sequence through curl (`POST /outfits` with all 4 new fields echoed back correctly, then
  `POST /outfits/{id}/items` showing the item attached), confirmed `POST /recommendations/feedback`
  returns `201 {"success": true}`, and sent a real chat message confirming
  `structured_response`'s JSON shape matches the new TS types field-for-field (this particular
  throwaway item had no fashion metadata, so `generated_outfit` itself was `null` this run — the
  shape match, not a populated card, was what this step verified). Deleted the throwaway account
  (`204`) and stopped the server afterward. Phase 7's Playwright smoke test will cover the
  browser path.

**Manual test checklist for the owner (web, local dev, with real wardrobe items present):**
1. Ask Adèle to put together an outfit (e.g. "What should I wear to a casual brunch?"). Once she
   replies, an outfit card with item thumbnails should appear directly under her message.
2. Click "Save outfit" on the card — it should show a "Saved" confirmation and the outfit should
   appear on the Outfits page with its items attached.
3. Click "Like" or "Not for me" on the card — the button should highlight; no error should
   appear.
4. Click "Suggest another" — Adèle should respond with a new suggestion (and, if one is
   generated, a new card below it).
5. Reload the page and reopen that conversation from the history sidebar — the outfit card should
   still appear under the same message (not lost on reload).
6. Turn off the local backend, then try "Save outfit" or a feedback button — a clear inline error
   should appear on the card without losing the card itself.

### Session 1 — Phase 3.5a — 2026-11-22

Owner asked for Phase 3.5 to be split into 3.5a/3.5b/3.5c (recorded in the checklist above and in
`docs/LAUNCH_PLAN.md`'s Phase 3.5 entry, along with the owner's design notes — overall luxurious/
calm/responsive feel, and a 3.5b main-screen figure replacement) and for only 3.5a this session.

**Phase 3.5a (done)**
- Compared `frontend/src/styles/global.css`'s existing `:root` tokens against mobile's actual
  theme source (`mobile/src/theme/colors.ts`/`spacing.ts`/`typography.ts`). Found real mismatches
  (`--color-border-strong` 0.16 vs mobile's 0.12 alpha, `--color-elevated` `#202020` vs mobile's
  `#1c1c1e`, `--color-warning` `#d4a35f` vs mobile's `#c4a574`, `--radius-control` 9px vs mobile's
  8px, `--radius-card` 10px vs mobile's 18px) and fixed them to match mobile's values exactly;
  added tokens mobile has that web didn't (`--radius-toast`/`--radius-empty`/`--radius-pill`,
  `--color-disabled`, `--color-input-background`, `--color-card-background`, 4 `--color-button-*`
  state colors, a `--space-xs..xl` scale, `--control-height`/`--control-height-lg` touch targets).
  Also discovered the `:root` font-family referenced `Inter`, which was never actually loaded
  anywhere (no `@font-face`, no font link in `index.html`) — replaced it with mobile's real
  typeface, Rubik, self-hosted via the `@fontsource/rubik` npm package (bundled by Vite, no new
  third-party font-CDN network dependency, mirroring how mobile bundles Rubik via
  `@expo-google-fonts/rubik`). Added a `--font-display` token for the existing Georgia/Times serif
  heading treatment (currently hardcoded independently in ~24 page `.module.css` files) so 3.5b
  can migrate those files to reference it instead of re-hardcoding it. Full rationale in
  `docs/OWNER_DECISIONS.md`.
- `frontend/src/components/common/` already had `Button`, `Input`, `Card`, `Skeleton`, and
  `FullPageLoader`, but no `Select`, `Modal`, `Badge`, or `Toast` — and the app had no shared
  modal primitive at all (4 separate ad-hoc backdrop+dialog implementations across
  `AddClothingModal`/`DeleteClothingModal`/`DeleteOutfitDialog`/`CreateOutfitModal`, each
  reimplementing the same backdrop, `role="dialog"`/`aria-modal`/`aria-labelledby` wiring, close
  button, and Escape-to-close). Added the 4 missing primitives:
  - `Select` — mirrors `Input`'s label/error/wrapper styling with a native `<select>` + chevron.
  - `Modal` — generalizes the existing ad-hoc pattern (backdrop click only closes when the click
    target is the backdrop itself, not bubbled from content; Escape closes; focuses the dialog
    panel on open; `role="dialog"`/`aria-modal`/auto-generated `aria-labelledby` via `useId`).
    None of the 4 existing ad-hoc modals were migrated to use it yet — that's 3.5b's job.
  - `Badge` — pill-shaped status label, 5 tones (neutral/accent/success/warning/error).
  - `Toast` (presentational) + `contexts/ToastContext.tsx` (`ToastProvider`/`useToast`) — mirrors
    mobile's `FeedbackToast` exactly: a single active toast slot (not a stacking queue), success
    auto-dismisses at 1800ms, error at 4200ms, `role="status"`/`aria-live="polite"`. Wired
    `<ToastProvider>` into `App.tsx` (inside `AuthProvider`) so `useToast()` is available
    app-wide; no existing page calls it yet (adopting it to replace today's per-page inline error
    divs is 3.5b/3.5c's job, not this phase's).
  - Extended the 2 existing components that needed it for a complete variant set: `Button` gained
    `secondary` (mobile's solid `button.secondary` treatment) and `danger` (matching the destructive
    button styling every delete modal already hand-rolls) variants, plus pressed/disabled state
    colors; `Input` gained an `error` prop (red border, `aria-invalid`, inline message via
    `role="alert"`). Both were barely used before this phase (`Button`: 3 call sites, both new
    variants unused anywhere yet) — extending them doesn't change any existing page's appearance.
  - Deliberately did not touch any page/screen code, any existing ad-hoc modal, or the ~24 files
    with hardcoded serif font-family — "apply the foundation across all web screens" is Phase
    3.5b's explicit job, and the mission says 3.5a is foundation-only.
- Tests added: `Modal.test.tsx` (4 — doesn't render when closed, renders title/content when open,
  closes on Escape, closes on a backdrop click but not a click inside the panel) and
  `ToastContext.test.tsx` (3 — success toast shows and auto-dismisses at 1800ms, an error toast
  outlives a success-length timer and dismisses at 4200ms, `useToast` throws outside a
  `ToastProvider`). Matched the existing project convention of not writing dedicated tests for
  purely presentational components with no interactive logic (`Select`/`Badge`/the `Button`
  variant and `Input` error additions are styling/prop additions, consistent with `Card`/
  `Skeleton`/`FullPageLoader` never having had tests either).
- Suite results: frontend `npx vitest run --reporter=dot` → `16 files / 58 passed` (7 new);
  `npm run build` (tsc -b + vite build) clean, including the new `@fontsource/rubik` font assets
  bundling correctly. No backend files changed this phase (none were needed), so the backend
  suite was not re-run. Mobile `npx tsc --noEmit` clean (sanity check only; no mobile files
  touched). `gitleaks protect --staged` found no leaks.
- No live-server verification this phase: this was a pure frontend design-token/component
  foundation change with no backend or API behavior involved (consistent with the mission's "No
  backend behavior changes in this phase" for 3.5), and no browser-automation tool is available in
  this environment to visually verify rendering — the production build (`tsc -b && vite build`,
  which does real module/CSS resolution) and the component test suite are this phase's
  verification. Phase 3.5c's responsive QA pass and Phase 7's Playwright smoke test will cover
  real visual/browser verification once the foundation is actually applied to screens in 3.5b.

**Nothing to manually test yet** — none of this phase's new tokens or components are wired into
any visible screen (that starts in Phase 3.5b). The one exception: body text everywhere should
now render in Rubik instead of the browser's default system sans-serif font if you reload any
page — worth a glance, but not a functional check.

### Session 1 — Phase 3.5b-1 — 2026-11-22

Owner asked to split Phase 3.5b into 3.5b-1 (main/home + login/register) and 3.5b-2 (wardrobe,
analysis/review, outfits, stylist, profile), recorded in the checklist above, and to do only
3.5b-1 this session.

**Phase 3.5b-1 (done)**
- The "current figure/mannequin illustration on the main/home screen" from the owner's design
  notes is `WomanOutline` (`frontend/src/components/dashboard/WomanOutline.tsx`), rendered inside
  the quote card in the dashboard's right rail (`RightRail.tsx`). It was 4 abstract flowing
  curves with no recognizable head, torso, or limbs. Replaced it with an original, elegant
  croquis-style standing figure: a head, neck, torso with a natural waist-to-hip curve, two legs
  (with a crotch notch, not a single abstract blob), and two arms in a relaxed, asymmetric
  stance (one hand resting near the hip) — natural, realistic proportions (not elongated/runway,
  not a doll), tasteful and non-sexualized (plain contour, no facial features), continuous
  flowing line work in two tones (a stronger blush main contour, a softer blush for the arms),
  plus a subtle dashed olive centerline from neck to crotch as a registration guide for a future
  "layer outfits on the figure" feature. All original vector artwork (hand-authored SVG paths),
  no traced or copied images. Still purely decorative (`aria-hidden`), unchanged position (bottom-
  right of the quote card), slightly larger/brighter than before so it reads as an intentional
  illustration rather than background texture; the existing `prefers-reduced-motion`-safe,
  no-animation treatment and the mobile-width opacity/size reduction are kept.
- Applied the Phase 3.5a foundation to the rest of the main/home (dashboard) screen and to
  login/register:
  - Replaced the hardcoded `font-family: Georgia, "Times New Roman", serif` (never actually a
    token reference, just copy-pasted in 6 places) with `var(--font-display)` — the token 3.5a
    added for exactly this — in `QuoteBanner.module.css`, `RightRail.module.css`,
    `StatsOverview.module.css`, `TopHeader.module.css`, `Sidebar.module.css` (the dashboard's
    persistent chrome), and `LoginPage.module.css` (shared by `RegisterPage`, which has no CSS
    module of its own). Purely a token reference swap — same literal font stack, so no visual
    change, but now a single source of truth.
  - Migrated the dashboard's Season/Occasion filter dropdowns (`RightRail.tsx`) from two raw
    `<select>` elements with ~30 lines of duplicated custom CSS to the shared `Select` component
    3.5a added — removing that duplicated CSS (`.field select`/`.field option` in
    `RightRail.module.css`) in favor of the shared control height, chevron icon, and focus-ring
    styling every other form control in the app now uses.
  - Everything else already checked against mobile's theme during a read-through (`DashboardPage`,
    `TopHeader`, `SearchBar`, `StatsOverview`, `CategoryStrip`, `RecentOutfits`, `DashboardSkeleton`,
    `AppLayout`, `LoginPage`/`RegisterPage`'s `Card`/`Input`/`Button` usage) was already
    consistent with 3.5a's tokens and shared components — no other changes were needed there this
    phase.
  - Left the dashboard's small inline text/icon controls (Clear filters, color swatches, the
    favorite-heart toggle, calendar/quote-banner action links, Sidebar's icon buttons) as their
    existing bespoke, already-tokenized styling rather than forcing them onto the shared `Button`,
    whose only variants are built for its own 48px-tall control, not these smaller inline
    affordances — swapping would have changed their size/appearance, not just their source.
  - Left `LoginPage`/`RegisterPage`'s translucent `rgba(23, 23, 23, 0.72)` panel background alone:
    it is a deliberate frosted-glass effect (paired with `backdrop-filter: blur`), a different kind
    of surface than 3.5a's opaque `--color-elevated`/`--color-card-background` tokens, not a
    token-alignment gap.
- Tests added: `RightRail.test.tsx` (2 tests — selecting a season through the new `Select`
  reports the right value via `onChange`; the Clear button is disabled with no active filters and
  enabled once one is set) — covers the one real interactive-behavior change this phase (the
  `<select>` → `Select` migration); the new figure is presentational-only with no interactive
  logic, consistent with the project's existing convention of not writing dedicated tests for
  purely presentational components (`Card`/`Skeleton`/3.5a's `Badge`/`Select` have none either).
- Suite results: frontend `npx vitest run --reporter=dot` → `17 files / 60 passed` (2 new);
  `npm run build` (tsc -b + vite build) clean. No backend files changed this phase, so the backend
  suite was not re-run. Mobile `npx tsc --noEmit` clean (sanity check only; no mobile files
  touched). `gitleaks protect --staged` found no leaks.
- No live-server verification this phase: pure frontend CSS/SVG/component changes with no backend
  or API behavior involved (consistent with the mission's "No backend behavior changes in this
  phase"), and no browser-automation tool is available in this environment to visually render the
  new figure — `npm run build`'s real module/CSS/SVG-in-JSX compilation and the component test
  suite are this phase's verification. See the manual test checklist below for how the owner can
  view the new figure locally.

**Manual test checklist for the owner (web, local dev) — how to view the new main screen and
figure:**
1. `cd frontend && npm run dev`, then open the printed local URL (typically
   `http://localhost:5173`).
2. Log in (or register a throwaway account first) — you'll land on the dashboard, the app's
   main/home screen.
3. Look at the right-hand rail: the quote card ("Simplicity is the keynote of all true
   elegance.") now shows the new croquis-style figure in its bottom-right corner — a simple,
   elegant line drawing of a standing woman (head, torso, two legs, two arms), not the old
   abstract squiggly lines. Resize the browser narrower than ~980px to confirm the rail (and the
   figure with it) moves below the main column and stays legible; narrower than ~560px, the
   figure shrinks and fades slightly but stays visible.
4. In the same rail's Filters card, open the Season and Occasion dropdowns — they should look and
   behave like every other dropdown in the app (same control height, chevron icon, focus ring),
   and selecting a value should still filter the dashboard's categories/outfits as before.
5. Log out and check the Login and Register screens — both should look unchanged (same layout and
   colors), confirming the font-token swap was visual-neutral.

### Session 1 — Phase 3.5x — 2026-11-22

Owner reported a real classification bug (a denim A-line midi skirt showing Subtype "Maxi Skirt",
Wardrobe category "Dresses", material at a fabricated 45% confidence, and seasons/occasions/
secondary colors all empty) and asked to pause Phase 3.5b-2, insert this phase ahead of it, and
diagnose before fixing. Full root-cause breakdown, model-quality-vs-code-bug distinctions, and the
new "Skirts"/"Bags" category decision are in `docs/OWNER_DECISIONS.md` ("Phase 3.5x"); this entry
summarizes what changed and how to test it.

**Phase 3.5x (done)**
- **Diagnosis tooling** (new, reusable for Phase 4's eval set): `scripts/generate_synthetic_garments.py`
  draws 5 original, non-photographic garment fixtures with Pillow into `tests/fixtures/garments/`
  (a denim A-line midi skirt matching the report, a red floral maxi dress, a black leather biker
  jacket, a white cotton button-down shirt, navy wide-leg trousers), each with a hand-authored
  ground-truth `manifest.json` entry. `scripts/diagnose_vision_classification.py` runs the real
  `GarmentAnalyzer` against each fixture through the real local `qwen3-vl:2b-instruct` model (no
  mocks) and prints, side by side: the exact prompt sent, the raw model JSON, the normalized
  `fashion_metadata`, what the review form would pre-fill, and a ground-truth diff.
- **Root-caused and fixed 6 distinct bugs** (full detail in OWNER_DECISIONS.md): (1) the web
  review form's "Wardrobe category" dropdown and `WardrobePage.handleConfirmAnalysis` both trusted
  a stray, never-requested `metadata.category` field as a fallback instead of the authoritative,
  validated `engine_bucket`; removed that dropdown and the fallback, replaced with a shared
  `categorySlugFor`/`category_slug_for` helper (frontend + backend); (2) a skirt could still map to
  "Dresses" when the model's subtype text didn't exactly match the controlled vocabulary — added
  `keyword_bucket_override()`, a hard pre-vocabulary safety net (`garment_vocab.py`); (3) material
  confidence was a fabricated constant 45% whenever the model didn't self-report one — stopped
  synthesizing it, a real self-reported value is still capped at 55%; (4) "silhouette" (e.g.
  A-line) could never be produced — the prompt never asked for it and the field was wrongly
  normalized against the `FITS` (tightness) vocabulary instead of a real shape vocabulary — added a
  `SILHOUETTES` vocab and prompt key; (5) seasons/occasions/style/formality were never requested
  from the model at all, and the seasons/occasions tokens the review form compared against didn't
  even match the casing the AI could ever produce — added all 4 to the prompt and canonicalized the
  season/occasion tokens; (6) "Skirts" and "Bags" were folded into "Bottoms"/"Accessories" with no
  way to separate them — added as new system categories
  (`backend/alembic/versions/0014_skirts_and_bags_categories.py`), with `category_slug_for`
  special-casing skirt subtypes within the shared "bottom" engine bucket (keeping the outfit
  engine's bottoms-are-interchangeable behavior) and bags getting their own slug. Mirrored every
  taxonomy change into `mobile/src/components/wardrobe/garmentTaxonomy.ts` to keep the existing
  `tests/mobile/test_taxonomy_parity.py` green (mobile has no garment review screen of its own, but
  shares this exact vocabulary module).
- **Review form UX** (`GarmentAnalysisDialog.tsx`): added Silhouette (hidden for buckets where it
  doesn't apply, same rule as Fit), Style, and Formality fields, all pre-filled from analysis like
  every other field; replaced the 25-checkbox secondary-colors grid with a compact row of toggle
  chips (same underlying data, just denser/scannable); confidence badges stay the existing subtle
  "Low confidence · NN%" treatment, now only shown when a real confidence exists.
- Confirmed `backend/app/api/clothing.py`'s `/clothing/analyze-image` + `GarmentVisionService` is
  dead, unregistered legacy code (confirmed via `main.py`'s router list and a broken import) —
  unrelated to the real pipeline, left untouched as out of scope for this phase.
- Tests added: backend — `tests/ai/test_garment_vocab.py` (9 tests: `category_slug_for`'s
  skirts/bags routing, `keyword_bucket_override`, `infer_engine_bucket`'s skirt-safety-net
  regression), 4 new cases in `tests/ai/test_garment_analyzer.py` (the exact owner-shaped
  bucket="dress"+out-of-vocab-subtype regression resolves to "bottom"; material confidence is
  absent rather than fabricated when omitted; a real reported material confidence is still capped
  at 0.55; silhouette/seasons/occasions/style/formality all parse end-to-end from one payload), and
  one corrected assertion in `tests/ai/test_garment_analysis_contract.py` that had encoded the old
  fabricated-confidence behavior as "expected" (not a weakened test — tightened to the correct
  invariant). Frontend — `garmentTaxonomy.test.ts` (4 tests for `categorySlugFor`), 3 new
  `GarmentAnalysisDialog.test.tsx` cases (chip toggle reaches `onConfirm`, silhouette/style/
  formality pre-fill and edit, silhouette hidden for an inapplicable bucket) plus added the missing
  `afterEach(cleanup)` this test file lacked (a pre-existing gap that caused cross-test DOM
  collisions once multiple tests queried the same field labels).
- Suite results: backend full suite `1495 passed, 31 skipped` (up from 1481); `ruff check
  backend/app/cqrs tests/cqrs --ignore E501` clean; frontend `npx vitest run --reporter=dot` →
  `18 files / 67 passed` (7 new); `npm run build` (tsc -b + vite build) clean; mobile `npx tsc
  --noEmit` clean. `gitleaks protect --staged` found no leaks. Alembic migration 0014 verified both
  directions (`upgrade head` then `downgrade -1`) against a throwaway SQLite DB.
- Live-verified against the real local backend/Ollama (`qwen3-vl:2b-instruct`, no mocks), twice:
  once before any fix (confirmed the exact symptom shape: fake 45% material confidence, empty
  seasons/occasions/style/formality, and a fragile bucket resolution that only avoided "Dresses" by
  luck of an exact subtype match) and once after, across all 5 fixtures. The owner's exact reported
  shape (denim A-line midi skirt) now returns: category "Skirts" (not "Dresses"), `silhouette:
  a_line`, correct material/color, and populated seasons/occasions/style/formality. Full
  model-quality-vs-bug breakdown (what still doesn't classify perfectly, and why that's a model/
  fixture limit rather than a pipeline bug) is in `docs/OWNER_DECISIONS.md`.

**Manual test checklist for the owner (web, local dev, with a local Ollama vision model running):**
1. Upload a skirt photo (any length/cut) and let it analyze. The review form's "Garment category"
   should show "Bottom", never "Dress"; after confirming, the item should appear on the Wardrobe
   page filed under the new **Skirts** category (not Dresses, not Bottoms).
2. In that same review form, check the new **Silhouette**, **Style**, and **Formality** dropdowns
   appear (for a skirt/top/dress/outerwear item) and are pre-filled when the analysis suggested a
   value; edit each and confirm — reload the item and check the edits stuck.
3. Check **Secondary colors** now renders as a compact row of toggle chips instead of a tall
   checkbox grid; click a few, confirm, reload, and check the selection persisted.
4. Check **Suitable seasons** and **Occasions** checkboxes — for a new analyzed item, see if the AI
   pre-filled any of them (depends on the model's guess; may legitimately be empty for an ambiguous
   garment, but should no longer be *unconditionally* empty).
5. Upload a bag photo — confirm it files under the new **Bags** category, not Accessories.
6. Run `python scripts/diagnose_vision_classification.py` locally (needs Ollama running with
   `qwen3-vl:2b-instruct`) any time a classification looks wrong — it prints the exact prompt, raw
   model output, normalized metadata, and review-form pre-fill for all 5 fixtures in one pass.

### Session 1 — Phase 3.5-direction — 2026-11-22

The owner reviewed the web UI and found it unprofessional: far too dark, oversized type and
controls, too much uppercase, an incoherent palette, weak card contrast, filters and dead space
on the dashboard, an account ID on the profile, and a stiff figure. They also reported two bugs.
They asked for design directions to choose from before 3.5b-2. Existing screens were not
restyled this session.

**Phase 3.5-direction (done; waiting for the owner's choice)**
- `docs/design/`: three standalone static pages generated from one script
  (`build_directions.py`), so markup and synthetic data are identical:
  A *Quiet luxury light* (ivory, ink, bronze, serif headlines), B *Refined dark* (soft charcoal
  with elevation, champagne), C *Atelier editorial* (white and stone, bordeaux, sans-serif, top
  navigation). Each page shows a design-system sheet (palette, type scale, spacing, components),
  a rethought dashboard (today's look, quick add, items to review, Ask Adèle, recently added; no
  filters, no figure), a wardrobe grid, and the garment review modal. All are responsive with a
  bottom tab bar under 760px.
- 21 screenshots in `docs/design/screenshots/` (3 directions × dashboard/wardrobe/review at
  1440px and 390px, plus each system sheet at 1440px). Captured with Playwright driving the system
  Chrome. Playwright was installed only in the session scratchpad, not added to the repo.
- `docs/design/DIRECTIONS.md`: how each direction answers the feedback, strengths and risks, a
  side-by-side table, and a recommendation (A, optionally with C's top navigation).
- Bug: the sidebar showed "…stView profile" because the name and link were inline spans that
  ran together and got clipped. They are now block elements in a stacked flex column, and the
  link has the accessible name "<name>, view profile" (`Sidebar.tsx`, `Sidebar.module.css`).
- Bug: the profile birth date appeared to default to today because Safari shows today's date in
  an empty native date input. It is now an optional `YYYY-MM-DD` text field, the same as mobile,
  validated on save (real date, not in the future) (`ProfileForm.tsx`).
- Decisions recorded in `docs/OWNER_DECISIONS.md`: direction pending, the owner's "too dark"
  feedback supersedes "match mobile's dark theme", figure dropped (component kept), birth date
  input change.
- Tests added: `Sidebar.test.tsx` (1: name and "View profile" are separate stacked block
  elements, and the link's accessible name) and `ProfileForm.test.tsx` (2: birth date starts
  empty and saves empty; an invalid date is rejected without saving).
- Suite results: frontend `vitest` 20 files / 70 passed (3 new); `npm run build` clean; mobile
  `tsc --noEmit` clean. No backend changes, so the backend suite was not re-run.

**Manual test checklist for the owner:**
1. Open `docs/design/index.html` and look through each direction (or the PNGs in
   `docs/design/screenshots/`). Narrow the window below 760px to see the phone layout.
2. Read `docs/design/DIRECTIONS.md` and reply with A, B, or C, plus any mix-and-match notes
   (for example "A with C's top nav" or "B but lighter tiles").
3. In the app (`cd frontend && npm run dev`), check the sidebar's bottom-left profile block: the
   name and "View profile" are on two separate lines.
4. On Profile, in Safari, the Birth Date field is empty with a "YYYY-MM-DD" placeholder (no
   today's date). Save with it empty, then with `1990-05-14` (both save), then `1990-13-45`
   (shows an error).

### Session 2 — Phase 3.5b-2, part 1 — 2026-11-23

The owner approved `docs/design/DESIGN_SPEC.md` directly (with mockups in `docs/design/mockups/`),
resolving the pending A/B/C choice from Phase 3.5-direction. Asked to apply it to the web client.
First resolved a directory mismatch: the spec says scope is `web/`, and brand assets had been
placed at `web/public/brand/`, but the real, fully-built web client is `frontend/` (`web/` had
nothing else in it). Confirmed with the owner that `web/` meant `frontend/`, moved the brand assets
there, and removed `web/`. Full reasoning for every decision below is in `docs/OWNER_DECISIONS.md`
("Phase 3.5b-2 (part 1)").

**Part 1 (done)**
- **Tokens, fonts, brand:** copied the approved `docs/design/tokens.css` into
  `frontend/src/styles/tokens.css`, imported from `global.css`. Rather than rename every existing
  CSS variable reference across ~50 files, `global.css` aliases the pre-existing names (e.g.
  `--color-blush`, `--color-border`, `--radius-control`) onto the new tokens, so the whole app
  re-skins immediately and safely. Self-hosted Cormorant Garamond + Jost
  (`@fontsource/cormorant-garamond`, `@fontsource/jost`), replacing Rubik. Added
  `--color-error`/`--color-warning`/`--color-disabled` as a small extension (not in the spec's
  palette, but needed) following the same System/Day/Evening pattern as the real tokens.
- **Logo and renaming:** new theme-aware `<Logo>` component (swaps to the evening wordmark),
  wired into the sidebar and login/register; set favicon/apple-touch-icon/web manifest from the
  owner's provided brand assets; removed the sidebar's plain-text "Assorté" brand mark; renamed
  every remaining "Assorté" UI string and the `<title>` to "Assortie".
- **Navigation:** sidebar nav is now Home/Wardrobe/Outfits/Calendar/Adèle, pill-shaped with a
  tile-coloured active state, plus an Accessibility statement link; new phone `BottomNav`
  (Home/Wardrobe/a centre camera button opening the add-a-photo flow/Calendar/Adèle) under 640px,
  alongside the sidebar's existing tablet icon-row collapse under 1080px. New placeholder
  `/calendar` route (the real feature is a later phase).
- **Evening mode:** new `ThemeContext` (System/Day/Evening, localStorage-persisted, default
  System), applying `data-theme` on `<html>`; exposed as a segmented control in
  Profile > Theme.
- **Accessibility:** skip-to-content link + landmark id in `AppLayout`; fixed a real pre-existing
  bug surfaced while removing the sidebar's brand `<h1>` — every route previously had either two
  `<h1>`s (the sidebar's brand text plus the page's own) or, after removing it, zero; promoted
  each page's real title to `<h1>` (dashboard greeting, Login, Register) and made dashboard
  section headers a consistent `<h2>`. New `/accessibility` statement page (conformance target,
  what was checked, known limitations, contact), linked from the sidebar and the login/register
  footer.
- **Small fixes:** removed the visible Account ID from Profile; birth date is now a "Birth date
  (optional)" fieldset of three selects (day/month/year, all starting unset) plus a Clear action,
  replacing the YYYY-MM-DD text field.
- **Restyle (Home, Wardrobe, first-visit/empty state):** WardrobeCard, dashboard category tiles,
  and recent-outfit tiles now use the signature arch shape with a `--color-tile` background;
  recent outfits' per-item preview was an edge-to-edge photo collage (a flat-lay) — now
  individually-arched thumbnails with gaps, per the spec's "no flat-lay" rule. The dashboard's
  quote card dropped the `WomanOutline` figure (an already-recorded owner decision from Phase
  3.5-direction) for an olive-tint "Adèle" note; its dead "View calendar" stub now links to the
  real `/calendar` route. WardrobeEmptyState/Filters/Toolbar re-skinned onto the light palette.
  **Not done this part:** the dashboard's broader information-architecture rebuild described in
  the spec's Home mockup (le look du jour, pieces to review, colour palette of the wardrobe), and
  a structural restyle of Outfits, Stylist, the garment analysis/review dialog, and login/register
  beyond the logo swap — all still have the app-wide token/colour/font cleanup below, so they're
  visually consistent, just not redesigned to the spec's component patterns yet.
- **App-wide token cleanup:** mechanical pass replacing every literal hard-coded colour in
  `frontend/src` CSS (the old dark palette's exact rgba/hex values) with `color-mix()` over the
  new tokens, and every hard-coded Georgia/"Times New Roman" heading font with
  `var(--font-display)` — covers `common/`, Outfits, Stylist, and Profile too, not just the
  screens with a deeper restyle. Caught and fixed a real bug this script introduced: blindly
  recolouring every literal `#111` also hit 7 `<option>` text colours (which render in the OS's
  native dropdown popup, not the page background) — paired each with an explicit background
  instead, matching the existing `Select` component's convention.
- Tests added: `ThemeContext.test.tsx` (5 — defaults to System with no attribute; Day/Evening set
  and persist the attribute; System clears it; a saved setting restores on mount; the
  outside-provider error) and rewritten `ProfileForm.test.tsx` birth-date cases (3 — starts empty
  with Clear disabled, composes a valid date across the three selects and clears it, rejects an
  impossible date without saving).
- Suite results: frontend `npx vitest run --reporter=dot` → `21 files / 76 passed` (8 new);
  `npm run build` (tsc -b + vite build) clean. No backend files changed this phase, so the backend
  suite was not re-run. Mobile `npx tsc --noEmit` clean (sanity check only; no mobile files
  touched). `gitleaks protect --staged` found no leaks (run before each of the 4 commits).
- Live-verified once, at the end of the phase: `vite preview` serving the production build,
  curled for the `<title>Assortie</title>` tag and a 200 on the favicon/wordmark/manifest paths.
  No browser-automation tool is available in this environment for a real visual/click-through
  check — the build, vitest suite, and this curl check are this phase's verification. The owner's
  manual checklist below is the real visual/responsive check.

**Manual test checklist for the owner (web, local dev):**
1. `cd frontend && npm run dev`, open the app, and check the browser tab shows the Assortie
   wordmark favicon and title.
2. Desktop: the sidebar shows the Assortie wordmark logo (not text), with Home / Wardrobe /
   Outfits / Calendar / Adèle as pill-shaped links; the active page's link has a soft tile-colour
   background. Click Calendar — a simple "coming soon" placeholder page. Click "Accessibility
   statement" at the bottom of the sidebar — the statement page opens.
3. Narrow the browser below ~640px (or open on a phone): the sidebar's nav disappears and a fixed
   bottom bar appears with Home / Wardrobe / a centre camera button / Calendar / Adèle. Tap the
   camera button — it should open the add-a-photo flow directly (same as Wardrobe's "Add
   Clothing").
4. On the dashboard, the right-rail card above Filters should show an italic "Adèle" quote note
   (no figure/illustration) on a soft olive-tinted background. In Wardrobe, item cards and the
   dashboard's category/recent-outfit tiles should have the signature rounded-top "arch" shape.
5. Go to Profile, find the new "Theme" card: try System, Day, and Evening. Evening should switch
   the whole app to a dark palette (and the sidebar logo to its evening version) regardless of
   your OS setting; Day forces light regardless of OS dark mode; System should follow your OS.
   Reload the page — your choice should still be selected.
6. Still on Profile: the Account Information card no longer shows an "Account ID" row. Under
   Personal Information, "Birth date (optional)" is three selects (Day/Month/Year, all starting
   blank) plus a Clear button — pick a date, save, reload, and confirm it stuck; click Clear and
   save again to confirm it can go back to empty.
7. Check keyboard navigation once: press Tab repeatedly from the top of any page — the very first
   stop should be a "Skip to content" link (visually hidden until focused), and every subsequent
   focusable element should show a visible focus ring.

### Session 2 — Phase 3.5b-2 (part 2), revision 2 — 2026-11-23

The owner rejected the Phase 3.5b-2 (part 1) implementation as "dated and SaaS-like" and sent a
revised `docs/design/DESIGN_SPEC.md` (§11 "Luxury rules", mandatory) plus regenerated mockups,
with an 11-item punch list to fix in order. Full reasoning and every simplification made along the
way is in `docs/OWNER_DECISIONS.md` ("Phase 3.5b-2 (part 2, revision 2)"); this entry is the
suite-results/checklist summary.

**Done (seven commits, one per logical group):**
1. Brought in the owner's already-updated design files as-is (revised spec, tokens.css, regenerated
   mockups, Adèle brand photos); removed the unused `adele.svg` placeholder.
2. Tokens synced to the revised palette (`#4A4B33` olive-khaki, `#EFE9E3` linen tile, `#ECEAE0`
   olive tint, `--radius-frame`/`--radius-thumb` replacing `--radius-arch`).
3. Removed every `gradient(`, `rgba(`, and hard-coded hex colour from `frontend/src/**/*.css`
   outside `styles/tokens.css` — ~130 individual violations across ~35 files, fixed mechanically
   where safe and by hand where context-dependent (true modal backdrops vs. translucent "panel"
   backgrounds that needed to become flat surfaces).
4. Removed every arch-shaped tile (`WardrobeCard`, `OutfitCard`, dashboard tiles, both empty-state
   illustrations) in favour of 3:4 `var(--radius-frame)` frames.
5. Stripped `text-transform: uppercase`/letter-spacing everywhere; converted eyebrows to Cormorant
   italic; fixed two oversized page titles (`WardrobeToolbar`/`OutfitsToolbar` topped out at
   4.6rem/5.4rem, now capped at the spec's 44px).
6. Wired Adèle's real photos into the stylist chat (header, every assistant bubble, empty state).
7. Rebuilt Home's information architecture (greeting → Today's Look → Add a piece/pieces to
   review/Ask Adèle → wardrobe colour palette → recently added), deleting the old filters/search/
   stats dashboard outright. Rebuilt Profile to the compact mockup (About you/Your style/
   Appearance/Account). Moved wardrobe card Edit/Delete into a keyboard-accessible ⋯ menu and gave
   truncated colour badges a full accessible name. Fixed the stylist assistant bubble's dark-on-dark
   contrast bug and several related Evening-mode contrast regressions found during review. Brought
   Outfits' empty state, Login, and Register onto the same flat/sentence-case/token rules. Resized
   the sidebar logo to the spec's 32–36px range, left-aligned with the nav.
8. Added the CSS guard test (`frontend/src/styles/cssTokenGuard.test.ts`) and a regression test for
   the wardrobe card's new ⋯ menu (`WardrobeCard.test.tsx`, 4 tests).

**Not done this pass** (neither was in the owner's 11-item list): a full component-pattern restyle
of Outfits/Stylist/the garment analysis dialog beyond token cleanup and the specific named fixes;
the first-visit/empty-wardrobe screen's content still doesn't match mockup `08-phone-first-visit`'s
"3 steps" layout (`adele-full.jpg` is unused).

**Tests added:** `cssTokenGuard.test.ts` (1 — scans every CSS file for gradients/rgba/hex outside
tokens.css; verified it actually catches a violation before trusting it), `WardrobeCard.test.tsx`
(4 — ⋯ menu stays closed until opened, menu items fire their callback and close the menu, Escape
closes it, colour badge has a full aria-label), updated `ProfileForm.test.tsx`'s invalid-birth-date
assertion for new copy.

**Suite results:** frontend `npx vitest run --reporter=dot` → 22 files / 79 passed; `npx tsc -b`
and `npm run build` clean; mobile `npx tsc --noEmit` clean (sanity check only, no mobile files
touched); `gitleaks protect --staged` and `gitleaks detect` over the new commits found no leaks. No
backend files changed, so the backend suite wasn't re-run. No live-server/browser verification this
session (no browser-automation tool available) — the build, the CSS guard test, and the component
test suite are this pass's verification; the checklist below is the owner's real visual check.

**Manual test checklist for the owner (web, local dev) — compare each page against its mockup in
`docs/design/mockups/`, in both Day and Evening mode (Profile → Appearance):**

1. **Home** (`01-home.png` desktop, `05-phone-home.png` phone, `04-home-evening.png` for Evening).
   `cd frontend && npm run dev`, log in. Check: greeting + today's date (no weather chip — not
   implemented this pass), "Today's look" with garment frames and an Adèle note with her photo,
   "Wear today" (shows a toast — no persisted state yet) and "Another idea" (only shown with more
   than one outfit; cycles between them), "Add a piece" card, "pieces to review" row (hidden if
   none), "Ask Adèle" (type a question or tap a chip — should land on the Stylist page with that
   message already sent), "Your wardrobe in colour" (hidden if no items have a colour set), and
   "Recently added" (hidden if the wardrobe is empty). No filters, search bar, stats row, bell, or
   hamburger icon should appear anywhere on this page. In Evening mode, confirm the Adèle note text
   and "Today's look" garment captions stay clearly readable (not dark-on-dark).
2. **Wardrobe** (`02-wardrobe.png`). Cards should be flat rectangular frames (no arches). Hover or
   tab to a card — a "⋯" button should appear near the top of the card; click or press Enter to open
   a small menu with Edit and Delete; press Escape or click outside to close it without the old
   always-visible Edit/Delete buttons. Hover a colour badge with a long colour name — it should
   still announce the full name to a screen reader even where the visible text is cut off.
3. **Adèle (Stylist)** — open a conversation and send a message. The header should show Adèle's
   photo in a circle next to "Adèle · AI stylist" and the conversation title; her reply bubble
   should be clearly readable text on a light tinted background in both Day and Evening (this was
   the specific contrast bug reported — it showed dark text on a near-black bubble before this
   pass). Start a brand-new conversation — the empty state should show Adèle's portrait photo, not
   a generic icon.
4. **Profile** (`11-profile.png`). Should now be a compact header (avatar, name, email, "Change
   photo"/"Remove") followed by four cards: "About you" (first name, last name, city, birth date —
   no phone or bio field), "Your style" (a short read-only summary with "Edit style" revealing the
   full colour/style/season/occasion/brand chip editor), "Appearance" (System/Day/Evening), and
   "Account" (Email/Password/Delete account rows, each with a "Change"/"Delete…" link that reveals
   an inline form). Try changing just the email via its row — it should save without disturbing
   anything in "About you". No account-ID, statistics, recent-activity, or "member" badge should
   appear anywhere on the page.
5. **Outfits** — with an empty outfits list, the empty state should be a flat card (no gradient
   panel, no arch-shaped garment illustration) with sentence-case copy and button.
6. **Login / Register** — the panel should be a flat opaque card (no translucent/frosted background,
   no radial glow behind it), page title in a reasonable size, all labels/buttons in sentence case.
7. **Sidebar** — the Assortie wordmark should sit close to the top of the sidebar (not floating in a
   large empty block) and align with the left edge of the nav links below it.

## Manual test checklist — revision 3 ("Quiet luxury"), all 9 items

No browser-automation tool was available this pass, so every page below was checked via build +
component/unit tests only (CSS guard, `tsc -b`, `vitest run`, full backend `pytest`, `make
test-backend`, migration up/down) — this checklist is the owner's real visual sign-off. Compare
each page against its mockup in `docs/design/mockups/`, once in Day and once in Evening mode
(Profile → Appearance), at both desktop and a narrow/phone width where noted.

1. **Tokens/scale (item 1)** — spot-check any page: body text ~14px, h1 ~30-34px, h2 ~22px, buttons
   ~38px tall, inputs ~40px tall, 2px corner radius everywhere except the chat suggestion chips
   (those stay pill-shaped), no drop shadows anywhere, section dividers are 1px hairlines not
   rounded cards.
2. **Language (item 2)** — no French text anywhere (eyebrows, labels, buttons). Home shows "Good
   morning/afternoon/evening, {first name}" matching the real time of day. Profile → Appearance
   theme options read "Match device / Light / Dark".
3. **Sidebar (item 3)** — 24px wordmark near the top, plain-text nav rows (no icons, no filled
   pill), a 2px bordeaux line on the left edge of whichever row is active, footer is just
   name / Log out / Accessibility. At phone width, the bottom bar should be the same flat,
   icon-free style.
4. **Home** (`01-home.png`) — two-column "Today's look" (garment frames + an Adèle note side by
   side), a merged two-column "Add a piece" / "Ask Adèle" row, "Your colours" as one thin stacked
   bar with a dot legend underneath (not a grid of swatches), and the colours/recently-added
   sections should disappear outright (not show empty placeholders) on an account with no items
   or no colours set yet.
5. **Wardrobe** (`02-wardrobe.png`) — underline-style search field, "Filter" and "Add a piece" as
   plain-text/outline buttons (not filled pills), category tabs as text with live counts and a
   underline under whichever is active, a 4-column grid of 3:4 cards. On every card: the garment
   photo should show the *whole* item with a visible margin of tile-coloured background around it
   (never cropped or bleeding to the edge — this is the item-9 rule), a heart toggle top-right, a
   "To review" label only on items still needing review, and just the name + category underneath
   (no size/brand/colour table). The "⋯" menu should open Edit/Delete.
6. **Adèle chat** (`12-chat.png`) — avatar + name in the header, Adèle's replies as plain text on
   the left (no bubble), the owner's own messages right-aligned in a solid noir bubble, a typing
   indicator while she's composing, suggestion chips above the composer that change based on the
   conversation (not a fixed static set once a reply has come back), the composer as
   ＋ / text input / Send, a one-line AI-disclosure note under the composer, and a 240px right rail
   showing `adele-full.jpg` plus the conversation history list. Start a brand-new conversation —
   the empty state should reuse the same layout with the time-of-day greeting as the first message
   and 4 starter prompts, not a separate empty-state screen. Generate or open a saved outfit
   recommendation inline in the chat — garment photos there should also be fully visible (no crop),
   with Save outfit / Add to calendar / Swap a piece actions (no Like/Dislike — see
   OWNER_DECISIONS.md). Confirm SSE streaming (the reply types itself in) and chat history/search
   still work exactly as before — this item changed layout only, not the chat logic.
7. **Profile** (`11-profile.png`) — each section (Personal details / Style preferences / Appearance
   / Account) is a two-column row: a short title + one-line explanation on the left, the actual
   fields on the right. Under Style preferences, colours render as small square chips with a
   matching colour dot and a check mark on the ones you've picked (`aria-pressed="true"`); try
   typing a custom colour or style name via "add your own" — it should appear as a new chip and
   persist after a page reload (this is the item-7 backend change: free-text tags are now trimmed,
   capped, and de-duplicated server-side, not rejected). "More options" should reveal
   Occasions/Brands without a page navigation.
8. **Outfits / Calendar / dialogs / Login-Register (item 8)** — Outfits' toolbar and filter panel
   should mirror Wardrobe's (underline search, text buttons, sort inside the filter panel); the
   empty state is a flat card with no gradient or arch illustration. Calendar still shows its
   placeholder page. Open the Add-clothing modal and the garment-review dialog in **both** Day and
   Evening — their sticky header must stay clearly readable against its own background in both
   modes (this item fixed a real pre-existing dark-on-dark header bug, not just a style pass).
   Login/Register panels are flat opaque cards, no frosted glass or glow, sentence-case copy
   throughout. Accessibility page should already match (no changes needed there).
9. **Garment photos — crop/replace/remove (item 9)** — open the garment review dialog for any item
   with a photo. You should see: "Adjust photo", "Replace photo", and "Remove photo" buttons next
   to the photo.
   - **Adjust photo** opens a 3:4 crop frame: drag the photo to reposition it, use the zoom slider
     to zoom in, "Rotate 90°" to spin it a quarter turn at a time, "Reset" to return to the default
     framing. With the frame focused, arrow keys should also pan the photo (keyboard-only crop).
     "Save photo" should close the tool and immediately show the cropped result in the dialog;
     reopening "Adjust photo" afterward should start from that same saved framing, not reset to
     default (crop is re-adjustable, not destructive — the original photo is never overwritten).
   - **Replace photo** opens a file picker; choosing a new image should upload it and clear any
     crop you'd previously set on the old photo (a crop computed for the old pixels wouldn't make
     sense on the new ones).
   - **Remove photo** should ask for confirmation first ("Remove this photo?"); confirming should
     clear the photo but the item itself should remain in the wardrobe, now showing an
     "Add a photo" placeholder instead of being deleted.
   - A saved crop is shown on the wardrobe grid, home, outfit cards, the outfit builder, and chat
     outfit cards, using the same framing as the review dialog. Photos without a crop still show
     the whole garment with tile padding.

### Session — revision 3 follow-up — 2026-12-02

Home, outfits, and garment crops (web only, not pushed):
- Today's look frames are a fixed 160px 3:4, with "Show another look" always available. Adèle's note uses the generated reason; the generic "Chosen from your wardrobe for this occasion." fallback is now a sentence that names the pieces and a capitalised occasion.
- Outfit cards show every piece in a two-column collage. The occasion/season/pieces table is one line, e.g. "Casual · 2 pieces · Nov 23".
- Saved crops render wherever a garment image appears (wardrobe, home, outfits, chat). Tests: `lookNote`, `OutfitCard`, `cropDisplayTransform`, `GarmentFrame` crop host.

### Session — onboarding — 2026-12-02

First login with an empty wardrobe shows an onboarding screen on Home only:
- Copy and layout follow Revision 3 (34px title, 2px radius, hairline steps, `adele-full.jpg`, bordeaux primary / noir secondary).
- "Add several items" opens the existing batch upload. "Add a piece" opens the existing single-item form.
- A wardrobe that already has a garment, and a failed item-count request, still render the existing home screen. No other page was restyled.
- Tests: `frontend/src/pages/HomeEntry.test.tsx` (empty wardrobe, both upload paths, existing wardrobe, count failure).

### Session — batch upload — 2026-12-02

Batch upload ("Add several items") is in on `beta-launch`:
- One photo is detected, cropped, background-cleaned, and tagged off the request thread. The client polls progress.
- Review grid: cleaned image with an original toggle, editable tags, remove, and the existing crop tool. One "Save all (N)" button.
- No detection, a person in the photo, or a detection failure falls back to the single-item form with a plain message.
- Original, crop, mask, and cleaned files are stored under the owner's uploads and served with the image token. EXIF is stripped.
- Tests: `tests/ai/test_batch_upload_pipeline.py` (synthetic images, shoe pair, person/empty/error fallbacks). Benchmark: `scripts/benchmark_batch_upload.py` reading `BATCH_UPLOAD_TEST_DIR`.

### Session — Hebrew UI — 2026-12-02

Web UI strings live in `frontend/src/i18n/en.json` and `he.json` (`react-i18next`). The browser language is used when it starts with `he`; the choice is stored in `localStorage` (`assorti.locale`) and can be switched with EN / עב in the sidebar and on the profile appearance card. Hebrew sets `html lang="he" dir="rtl"`. Garment category and tag keys stay English; only the labels change. Adèle's reply text is unchanged. Tests: `frontend/src/i18n/i18n.test.ts` (locale detection, fallback, category labels) plus the existing frontend suite forced to English.

### Session — responsive layout — 2026-12-08

Small screens keep the same screens as desktop. Below 768px, body type is 16px and controls are at least 44px. The phone bar includes Home, Wardrobe, Outfits, Calendar, add-a-photo, and Adèle, and scrolls if the labels need more room; Profile and Log out stay in the header. Adèle's portrait stays visible on tablet and phone, chat no longer forces a 720px panel, and the batch-review grid is one column on a phone. `npm test`: 139 passed. The signed-in Home, Wardrobe, Chat, and Profile screens were not opened in the browser because the local API was not running.
