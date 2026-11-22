# Owner Decisions

Defaults picked on the owner's behalf while fixing the Phase 1 manual-test findings
(2026-11-22). Record here per `docs/LAUNCH_PLAN.md`; revisit anytime.

## Web image delivery: short-lived scoped image token, not public uploads or blob URLs

**Problem:** `<img>` tags cannot send an `Authorization` header, but `GET /uploads/...`
required one, so every stored clothing-item/avatar image in the web app rendered as a
broken-image icon (backend logged `401 Unauthorized`). Mobile was unaffected because it
attaches the header manually.

**Decision:** Mint a separate, narrowly-scoped, short-lived JWT via
`GET /api/v1/auth/image-token` (`scope: "image"`, default 15 minutes, configurable via
`IMAGE_TOKEN_EXPIRE_MINUTES`). The web client fetches it on login/session-restore, caches
it in memory (never `localStorage`), proactively refreshes it before expiry, and the
central `resolveMediaUrl()` helper appends it as `?token=...` to any `/uploads/...` URL.
`GET /uploads/{path}` accepts this token as an alternative to the `Authorization` header
(mobile keeps using the header; both paths enforce the same per-owner check).

**Why this approach over the alternatives:**
- **Not public uploads** (`ALLOW_PUBLIC_UPLOADS=true`): would make every user's wardrobe
  photos unauthenticated — unacceptable even for a closed beta.
- **Not fetch-with-header + blob URLs**: `image_path`/`avatar_url` are rendered as plain
  `<img src={resolveMediaUrl(...)}>` in many places (wardrobe grid, analysis modal, item
  detail, outfit cards, dashboard strip, sidebar avatar). Blob URLs would require turning
  every one of those call sites into an async hook, plus manual `URL.revokeObjectURL`
  lifecycle management, and lose native browser caching and "open image in new tab".
- **Why scoped and short-lived rather than reusing the primary access token** as the query
  value: a URL can leak into browser history, logs, or a referrer header. A token scoped to
  `"image"` only and expiring in minutes limits a leak to brief, read-only access to that
  user's own stored files — not full account access.
- **Production fit:** this mirrors how a cloud object store (S3/GCS presigned URLs) would
  authorize image access if upload storage ever moves off local disk, so the approach does
  not need to change at that point.

## Vision context/output budget made configurable, not hardcoded

**Problem:** The garment-vision request hardcoded `num_ctx=1024` and `num_predict=256` in
`analyzer.py`. The prompt + base64 image already consume ~2000 tokens, so Ollama had zero
room left for the JSON response and returned `done_reason=length` with truncated JSON,
which surfaced only as a generic `JSONDecodeError`/"garment_analysis_failed" log.

**Decision:** `VISION_NUM_CTX` (default `4096`) and `VISION_MAX_OUTPUT_TOKENS` (default
`768`), both overridable via env, replace the hardcoded constants in
`app/ai/garment_analysis/analyzer.py`. Live-verified against the real local
`qwen3-vl:2b-instruct` model with a real garment photo: `num_ctx=4096`,
`done=True reason=stop`, and the item reached `pending_review` with populated
`fashion_metadata`. Truncation (`done_reason=length`) is now a distinct, clearly logged
failure (`garment_analysis_vision_truncated`, raising `VisionResponseTruncatedError`)
instead of a generic JSON parse error, so a future context/model change that reintroduces
truncation is easy to spot in logs.

## Phase 2: style preferences persisted via a new `taste` key; `bio` added to `profile`

**Problem:** Web's Personal Information, Change Password, and Style Preferences cards in
`ProfilePage` were stubs — they validated input locally but never called the backend
(`"...saved locally."` / `"Backend integration is pending."` messages), and there was no
account-deletion UI at all despite `DELETE /api/v1/auth/me` already being fully implemented
and heavily tested at the service layer. `update_profile` already stores extended profile
fields under `user.style_preferences["profile"]` (shared with mobile's identical pattern in
`mobile/src/screens/ProfileScreen.tsx`), and `app/api/recommendations.py` separately writes
`style_preferences["adele_learned"]`/`["hard_constraints"]` on the same JSON column — so the
backend already supports persisting structured preferences; it just had no endpoint for the
curated brand/color/occasion/season/style chips the web UI shows (mobile has no equivalent of
this chip picker, so web stays richer here per the hard rules).

**Decision:**
- Added `PUT /api/v1/auth/me/style-preferences` (new `StylePreferencesRequest` schema,
  `UpdateStylePreferencesCommand`/handler, `AuthService.update_style_preferences`), storing
  the chips under a dedicated `style_preferences["taste"]` key so they can never collide with
  `"profile"`, `"adele_learned"`, or `"hard_constraints"`. `update_profile`/`update_style_preferences`
  both reuse `UserRepository.update_profile`, merging into the existing dict rather than
  replacing it wholesale.
- Added a `bio` field end-to-end (`UpdateProfileRequest.bio` → `style_preferences["profile"]["bio"]`)
  since web's Personal Information form has a Bio field mobile does not — richer web behavior,
  kept per the hard rules, given the backend JSON column.
- Web's Personal Information form has no gender/address/postal_code fields (mobile does); since
  `update_profile` replaces the whole `"profile"` sub-dict on every save, the web save handler
  (`ProfilePage.handleProfileSave`) now reads those three fields back out of the user's existing
  `style_preferences.profile` and resends them unchanged, so editing a profile from web can never
  silently wipe out values a user set from mobile.
- Added a visible "Log out" control to the web sidebar (previously `AuthContext.logout()` existed
  and worked but no button called it) and a new Delete Account card requiring the user to type
  their own email address to confirm before the destructive `DELETE /api/v1/auth/me` call fires.
- Live-verified the full flow against the real local SQLite backend with a throwaway account:
  register → login → `PUT /auth/me` (profile+bio persisted and re-readable via `GET /auth/me`)
  → `PUT /auth/me/style-preferences` (taste persisted alongside, not clobbering, the existing
  profile key) → `PUT /auth/me/password` (old password then rejected, new password then accepted)
  → `DELETE /auth/me` (204, token invalidated immediately after). Cleaned up the throwaway
  account via that same delete call.

## Phase 3.5a: design tokens aligned to mobile's values; Rubik self-hosted instead of a CDN link

**Problem:** Phase 3.5 asks web's CSS design tokens to align with mobile's theme
(`mobile/src/theme/colors.ts`/`spacing.ts`/`typography.ts`). Several of web's existing tokens in
`frontend/src/styles/global.css` were close but not identical to mobile's source values, and web's
`:root` declared a body font (`Inter`) that was never actually loaded anywhere (no `@font-face`,
no font link in `index.html`) — it silently fell back to the system font the whole time.

**Decision:**
- Pulled web's token values from mobile's theme files as the source of truth where they diverged:
  `--color-border-strong` 0.16 → 0.12 alpha, `--color-elevated` `#202020` → `#1c1c1e`,
  `--color-warning` `#d4a35f` → `#c4a574`, `--radius-control` 9px → 8px, `--radius-card` 10px →
  18px (mobile's card radius is noticeably larger — this now cascades to every existing card via
  the shared `var(--radius-card)`, which is an intentional, low-risk win since no visual
  regression tests exist). Added mobile-equivalent tokens web had no analog for: `--radius-toast`,
  `--radius-empty`, `--radius-pill`, `--color-disabled`, `--color-input-background`,
  `--color-card-background`, the four `--color-button-*` state colors, a `--space-xs..xl` scale,
  and `--control-height`/`--control-height-lg` (48px/52px touch targets).
- Replaced the unloaded `Inter` reference with mobile's actual typeface, **Rubik**, via the
  `@fontsource/rubik` npm package (self-hosted, bundled by Vite) rather than a Google Fonts `<link>`
  — this matches how mobile bundles Rubik through `@expo-google-fonts/rubik` (no runtime network
  dependency on a third-party font CDN, which also avoids a new third-party request for a
  closed-beta app with its own privacy/consent posture). Added `--font-display` (the existing
  Georgia/Times serif already used for headings in many `.module.css` files) as a token so it can
  be referenced instead of re-hardcoded — not yet swapped into those existing files, since
  migrating individual screens is Phase 3.5b's job, not 3.5a's.
- Kept web's own additions that have no mobile equivalent but don't conflict with it (e.g.
  `--shadow-soft`/`--shadow-strong`, `--color-blush-strong`, the serif display-font treatment for
  headings) — mobile defines no shadow/elevation or animation tokens at all, so there's nothing to
  reconcile there; this is web being "richer than mobile" per the hard rules, not a mismatch to fix.
