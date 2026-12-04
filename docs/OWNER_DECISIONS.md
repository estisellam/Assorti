# Owner Decisions

## Phase 4 AI provider: Ollama on a configurable URL, not a third-party API

**Decision (2026-12-02):** Chat, vision, and embeddings stay on Ollama. `OLLAMA_BASE_URL`
selects the server. When it is unset, the backend uses `http://localhost:11434` for local
dev. Production sets the same variable to the private VPS that runs Ollama. No cloud API
key is required or stored.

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

## Faster vision, and delete stops the job

**Problem:** Classification felt slow, and deleting a garment left the model call running.

**Decision:** Vision requests send `think: false` so qwen3-vl does not spend the call on a hidden thinking trace. The photo sent to the model is resized to a longest edge of 512 (was 768). Deleting a clothing item cancels its queued or in-flight analysis and does not write a result onto the deleted item. `VISION_NUM_CTX` / `VISION_MAX_OUTPUT_TOKENS` stay at 4096 / 768 so the JSON is not truncated.

## Adèle captions, fewer questions, taste on style answers

**Problem:** Hebrew look captions were a fixed luxury template. Vague follow-ups still asked for "boldness" after the occasion was known. Style questions never saw the client's taste or confirmed wardrobe pieces.

**Decision:** Captions are built from the locked pieces, the occasion, and one taste clause (a preferred colour in the look, or no heels). Llama is not asked to write Hebrew. Once an occasion is known — today, tonight, work, or an answer already given — Adèle builds the look. Style answers lead with this client's colours when they already pair. Confirmed wardrobe pieces are loaded for grounded wardrobe questions, and stay out of the LLM payload so ids are not sent.

## Unclassified wardrobe category, and Adèle's taste stays private

**Problem:** A photo that had not been classified yet was saved under Tops, because Tops is the first category. Adèle's fast replies also dropped the learned taste summary, and Hebrew statements such as "אני לא אוהבת אדום" were never stored.

**Decision:** System category `unclassified` ("Unclassified", sort order 10) holds a new photo until classification assigns a real category. It is not the default for a named item, and it is hidden from the manual category picker. Adèle's chat context is sized to the prompt. Her brief gets a short `taste` object (colors, styles, shoes, formality) built from the client's own wardrobe and messages, with recent signals weighted more. Raw chat, garment ids, email, and unknown free-text words are not put in that object. Hebrew likes and dislikes are stored only as the same canonical tokens as English.

## Classification is a hint; Adèle judges what fits now

**Problem:** Season and occasion were stored as one exclusive label and then matched literally. A blazer tagged only "work" lost to a dinner request, and `all_season` never counted as a match. Empty seasons and formality stayed empty when the model skipped them.

**Decision:** The vision prompt (v7) asks for every season and setting the cut can honestly enter, plus a formality number from the cut. When those fields come back empty, they are filled from visible weight and cut, and an existing value is never overwritten. At outfit time Adèle scores the piece against the request in front of her: formality within a step still fits (a work blazer can do dinner), and fabric weight overrides a wrong season label (linen tagged winter still wins a summer day over a wool coat tagged summer).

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

## Phase 3.5x: garment classification quality — root causes, fixes, and eval-set findings

**Owner report:** a medium-wash denim A-line midi skirt with a button front was classified with
Subtype "Maxi Skirt", Wardrobe category "Dresses", Material "denim" at only 45% confidence, Fit
"Regular", and Suitable seasons / Occasions / Secondary colors all empty.

**Diagnosis method:** built a reusable local tool (`scripts/generate_synthetic_garments.py` +
`scripts/diagnose_vision_classification.py`) that runs the real `GarmentAnalyzer` against 5
original, synthetic (hand-drawn, non-photographic) garment fixtures in `tests/fixtures/garments/`
— including a denim A-line midi skirt matching the report — against the real local
`qwen3-vl:2b-instruct` model, and prints prompt → raw model JSON → normalized metadata → review-
form pre-fill side by side, plus a ground-truth diff (`manifest.json`). Live-verified against the
real local Ollama model (no mocks) across all 5 fixtures before and after the fixes below.

### Confirmed code bugs (fixed)

1. **Wardrobe category could silently fall back to an unvalidated, non-canonical field.**
   `frontend/src/pages/WardrobePage.tsx`'s `handleConfirmAnalysis` computed the category slug to
   save as `BUCKET_TO_CATEGORY_SLUG[metadata.engine_bucket ?? ""] ?? metadata.category` — if
   `engine_bucket` ever failed to resolve (e.g. the model's bucket guess didn't match an exact
   subtype token), it silently fell back to `metadata.category`, a raw field the vision prompt
   never even asks for and that was never validated against any vocabulary (confirmed it only
   exists in `GarmentFashionMetadata` for an unrelated legacy auto-naming fallback in
   `clothing_item_service.py`). The review form's separate "Wardrobe category" dropdown
   (`GarmentAnalysisDialog.tsx`) was *also* bound to this same stray `metadata.category` field,
   entirely unsynced from the authoritative "Garment category" (`engine_bucket`) dropdown right
   above it — two dropdowns that could show contradicting values, with no indication which one was
   real. **Fix:** removed the "Wardrobe category" dropdown entirely (the "Garment category"
   dropdown is the single source of truth, exactly matching what the backend actually stores at
   confirm); replaced the `WardrobePage` fallback with a new shared `categorySlugFor(bucket,
   subtype)` helper (frontend) and `category_slug_for()` (backend), derived only from the
   controlled `engine_bucket`/`subcategory` vocabulary, never from free text.
2. **A skirt could still end up bucketed as a dress when the model's subtype guess didn't exactly
   match the controlled vocabulary.** The existing `infer_engine_bucket` logic already preferred a
   recognized subtype (e.g. `midi_skirt`) over a conflicting bucket guess, but offered zero
   protection when the model's subtype free text didn't exactly match (e.g. `a_line_skirt`,
   normalizes to nothing) — in that case the bucket fell through entirely to the model's own guess,
   which a weak 2B model can mistake for "dress" on a flared A-line shape. **Fix:** added
   `keyword_bucket_override()` — a hard, pre-vocabulary safety net that forces `engine_bucket =
   "bottom"` whenever "skirt" appears anywhere in the model's raw (un-normalized) bucket or subtype
   text, before any vocabulary matching runs. Regression-tested in
   `tests/ai/test_garment_vocab.py`/`test_garment_analyzer.py` with exactly this scenario
   (bucket="dress", subtype="a_line_skirt"). Live-verified: the real local model's actual output
   for the denim skirt fixture was `bucket:"skirt"` (not even a valid bucket token) with
   `subtype:"skirt"` — already correctly resolved to "bottom" by the existing subtype-priority
   logic in this run, but the new keyword net is what protects the case where subtype normalization
   fails outright, which the diagnostic script proved is a real risk (the model doesn't reliably
   emit exact controlled tokens).
3. **A fabricated, constant 45% "confidence" for material.** The vision prompt only asked the model
   for a `conf` value on `bucket`/`color`/`heel`; whenever `material` was present but had no
   self-reported confidence (true on every real run observed), the parser unconditionally set
   `field_confidence["material"] = 0.45` — a hardcoded sentinel, not a measurement, displayed to the
   owner as if it were a real, specific assessment. **Fix:** stopped fabricating it; a real
   model-reported material confidence (now also requested in the prompt's `conf` object) is still
   capped at 0.55 (material-from-image is inherently less reliable than color/bucket), but absence
   now means no confidence badge at all rather than a misleading fixed number.
4. **Silhouette (e.g. "A-line") could never be produced.** The prompt never asked for it, and the
   one `silhouette` field that existed on `GarmentFashionMetadata` was normalized against `FITS`
   (slim/regular/oversized — a *tightness* scale), which has no shape vocabulary at all. **Fix:**
   added a dedicated `SILHOUETTES` vocabulary (a_line, pencil, straight, flared, wrap, pleated,
   bodycon, shift, fit_and_flare, regular) distinct from `FITS`, added a `silhouette` prompt key,
   and fixed normalization to use the new vocabulary. Live-verified: the denim skirt fixture now
   returns `silhouette: a_line`.
5. **Seasons, occasions, style and formality were never requested from the model at all** — the
   fields existed on `GarmentFashionMetadata` and the review form already read from them, but the
   vision prompt simply never asked for them, so they were always empty regardless of the garment.
   **Fix:** added `seasons` (array), `occasions` (array), `style` (single best guess), and
   `formality` (1–10 int) to the prompt, with matching parsing — `formality` already had a
   deserializer wired up (`formality_score`) but no prompt key, zero parser change needed there.
   Also normalized the stored `seasons`/`occasions` tokens to the same lowercase, snake_case
   convention as every other canonical field (color, material, pattern, …) — the review form's
   checkboxes previously compared against capitalized display strings (`"Summer"`, `"Work"`) that
   the AI's output could never have matched even once these fields were populated, which would have
   silently defeated the "pre-fill seasons/occasions" goal; the checkboxes now render
   human-readable labels from the canonical tokens instead.
6. **Garment → wardrobe category taxonomy was missing "Skirts" and "Bags" as their own categories**
   (skirts were folded into "Bottoms", bags into "Accessories"). Added both as new system
   categories via `backend/alembic/versions/0014_skirts_and_bags_categories.py` (slugs `skirts`/
   `bags`, `sort_order` 8/9, appended rather than renumbering the existing 7 to avoid disturbing any
   existing sort-order assumptions). Skirts still share the "bottom" engine bucket with
   trousers/jeans/shorts (so the rule-based outfit engine keeps treating them as interchangeable
   bottoms for recommendation purposes) but now resolve to their own wardrobe category via
   `category_slug_for(bucket, subtype)`; bags keep their own existing "bag" engine bucket, just
   pointed at the new `bags` slug instead of `accessories`. **Mobile parity:** mobile has no garment
   review screen of its own, but it shares the exact same taxonomy module
   (`mobile/src/components/wardrobe/garmentTaxonomy.ts`, enforced identical to the backend's
   vocabulary by the existing `tests/mobile/test_taxonomy_parity.py`); mirrored every change there
   too so that test keeps passing and mobile's copy doesn't silently drift from the new taxonomy.

### Confirmed dead code (not touched, out of scope for this phase)

`backend/app/api/clothing.py`'s `/clothing/analyze-image` endpoint, `GarmentVisionService`
(`backend/app/ai/garment_analysis/vision_service.py`), and `backend/app/schemas/garment_vision_schema.py`
are an earlier prototype vision pathway, entirely disconnected from the real pipeline: the router
is never registered in `app/main.py` (only `clothing_items_router` is), no frontend or mobile code
calls `/analyze-image`, and its import (`from app.schemas.garment_vision_schema import …`) is
actually broken — that module path doesn't exist (only `app/ai/schemas/garment_vision_schema.py`
does) — confirmed it would raise `ImportError` if ever loaded. Not the cause of anything reported;
left alone since removing unrelated dead code isn't what this phase asked for.

### Model-quality limits observed (2B local model / synthetic-fixture realism, not code bugs)

Running the full 5-fixture eval set surfaced real misclassifications that are **not** explained by
any of the bugs above and persisted after every fix:
- `navy_wide_leg_trousers` (plain navy wide-leg trousers) was misread as bucket `top`/subtype
  `t_shirt` entirely. The flat, two-tone vector silhouette has no visible waistband, leg
  separation, or body-scale reference — likely a fixture-clarity limit as much as a model limit;
  worth re-testing with a less schematic fixture or a real reference photo before drawing
  conclusions about the model itself in Phase 4.
- `black_leather_biker_jacket` (flat black, no visible grain/sheen) was read as `material: other`
  and `subtype: jacket` rather than `leather`/`leather_jacket` — reasonable given the fixture has no
  texture cues at all; a flat illustration can validate shape/color/category judgments but not
  fine-grained material/texture ones.
- `red_floral_maxi_dress`: the model got `bucket: dress` right but gave `subtype: skirt` (describing
  only the dress's lower half) instead of `maxi_dress`, and missed the floral pattern entirely
  (`pattern: solid`). Because the system has always trusted a specific, recognized subtype over a
  looser bucket guess (this precedence predates this phase and is unchanged by it), this
  self-contradictory output landed the item under "Skirts" rather than "Dresses" — the opposite
  mis-route from the owner's original report, caused by the same underlying 2B-model unreliability,
  not a flaw in the (now-stricter) mapping logic itself.
- `denim_aline_midi_skirt` (the owner's reported case) and `white_cotton_button_down_shirt` came
  back essentially fully correct after the fixes (category, material, color, silhouette, seasons,
  occasions, style, formality all matched or were reasonable), including the exact detail the owner
  flagged as missing: `silhouette: a_line`.

**Takeaway for Phase 4's cloud-vs-local model comparison:** category/bucket/color judgments were
solid for 3 of 5 fixtures and recoverable-by-design for the rest (the new keyword safety net);
subtype specificity (exact garment shape within a bucket) and fine material/texture judgments are
where the local 2B model is weakest and where a stronger cloud model should be compared directly —
`scripts/diagnose_vision_classification.py` and the 5 fixtures in `tests/fixtures/garments/` are
reusable as-is for that comparison, and should grow toward the ≈20-image eval set Phase 4 calls for.

## Phase 3.5-direction: visual direction pending owner choice; figure dropped from the dashboard

- **Pending owner choice:** three design directions (A Quiet luxury light, B Refined dark,
  C Atelier editorial) are in `docs/design/` with a comparison in `docs/design/DIRECTIONS.md`.
  Phase 3.5b-2 is blocked until the owner picks one. Recommendation: A, optionally with C's top
  navigation on laptop.
- **Supersedes part of the Phase 3.5 design notes:** "align every web screen with mobile's theme"
  (the dark mobile palette) no longer holds if A or C is chosen. The owner's feedback that the UI
  is "far too dark" takes precedence. Mobile is out of scope for this launch and keeps its theme.
- **Dashboard figure:** dropped in all three directions in favor of a useful "Today's look"
  block, per the owner's "drop the figure unless it can be genuinely elegant". `WomanOutline.tsx`
  is not deleted. A professionally commissioned illustration could replace it later.
- **Birth date input:** changed from a native date picker to optional YYYY-MM-DD text (matching
  mobile), validated on save. Safari shows today's date in an empty native date field, which
  looked like a default value.

## Phase 3.5b-2 (part 1): owner approved a final design spec directly — direction A/B/C choice resolved

The owner approved `docs/design/DESIGN_SPEC.md` directly (dated 2026-11-23, outside this session —
it and `docs/design/mockups/` arrived as untracked files, not generated by a Claude session) as
the final, authoritative design, superseding the pending A/B/C choice from Phase 3.5-direction.
It landed closest to Direction A (quiet luxury, light porcelain/bordeaux/olive) but is its own
spec, not a literal pick of A. Treated as the new source of truth for every subsequent screen.

**Directory mismatch resolved:** the spec and mockups say "scope: `web/`", and brand assets had
been placed at `web/public/brand/`, but the actual built web client (all of Phases 1–3.5x) lives
at `frontend/`; `web/` had nothing else in it. Asked the owner to confirm `web/` meant `frontend/`
rather than a literal new app — confirmed. Moved `web/public/brand/*` into `frontend/public/brand/`
and removed the now-empty `web/` directory. Record this so a future session doesn't recreate `web/`.

**Scope of this phase's pass (part of the larger 3.5b-2 checklist item):** the owner's task for
this session named Home, Wardrobe, first-visit/empty state, and navigation for the deeper
structural restyle (arch tiles, olive chips, Adèle note, sidebar/bottom-bar), plus the app-wide
items (tokens, fonts, logo/renaming, evening mode, accessibility, birth date/account ID) — a
deliberately narrower slice than the full LAUNCH_PROGRESS checklist line ("dashboard rethink,
wardrobe, analysis/review, outfits, stylist, profile, login/register"). Outfits, Stylist, the
garment analysis/review dialog, and a full login/register restyle did **not** get the deeper
structural pass; they did get the app-wide token/font/colour foundation (see below), so they're
visually consistent but not yet redesigned to the spec's specific component patterns. That is the
remaining work for a future 3.5b-2 part.

**Dashboard rebuild scope was reduced, not skipped:** the spec's Home mockup describes a new
information architecture ("le look du jour", pieces-to-review, a colour-palette-of-the-wardrobe
module, weather) that doesn't exist in the current dashboard (stats/categories/recent
outfits/filters). Rebuilding the IA to match was judged too large for this pass; instead, the
*existing* dashboard sections were re-skinned onto the approved palette and component language
(arch tiles, Adèle-note styling, olive chips) without changing what they show. The IA rebuild is
deferred to a future 3.5b-2 (or later) part.

**Evening-mode semantics simplified:** the spec's wording ("activated by `prefers-color-scheme:
dark` **and** a manual three-way setting") read ambiguously. Implemented as the standard pattern:
System follows the OS preference (no `data-theme` attribute, letting the tokens' own
`@media (prefers-color-scheme: dark)` block decide), Day always forces light, Evening always
forces dark — `docs/design/tokens.css` (now `frontend/src/styles/tokens.css`) was already written
to support exactly this via `data-theme="day"|"evening"`, so no token changes were needed.

**Error/warning/disabled tokens added (not in spec):** `--color-error`, `--color-warning`, and
`--color-disabled` aren't defined in DESIGN_SPEC.md §3's palette but the app needs them (form
errors, analysis-failure badges, disabled buttons). Added as a small extension in
`frontend/src/styles/global.css`, following the same System/Day/Evening pattern as the real
tokens: light `#A3293B`/`#8A5A1E`/`#B9ACA8`, evening `#E8A5A5`/`#D9A96B`/`#4A3B3F`.

**Compatibility alias layer instead of rewriting every component:** rather than renaming every
pre-existing CSS variable reference (`--color-blush`, `--color-olive-soft`, `--color-border`, …)
across ~50 files to the spec's new names, `global.css` aliases the old names onto the new tokens
(`--color-blush: var(--color-accent);` etc.). This re-skins the whole app immediately and safely;
it does mean a future reader of an individual component's CSS sees the old variable names, not the
spec's literal token names — intentional, to avoid a much larger, riskier mechanical rename across
unrelated screens in the same pass as a real visual change. `--radius-control` was aliased to
`var(--radius-pill)` (999px), which is what made every existing button/input/select across the
whole app instantly pill-shaped per spec §5, with no per-component edit needed.

**Bottom nav breakpoint vs. sidebar's existing tablet collapse:** the sidebar already collapsed to
a horizontal icon row under 1080px (tablet). Spec §5 additionally asks for a distinct phone bottom
bar (Home/Wardrobe/camera/Calendar/Adèle). Rather than redesign the tablet range, kept the existing
1080px icon-row collapse for tablet and added the dedicated bottom bar only under 640px (phone),
hiding the sidebar's own nav row at that width. Simpler than unifying the two into one responsive
component this pass.

**Camera button routes to `/wardrobe/new`, not a global modal:** the bottom nav's "Add a piece from
a photo" button needed to open the add-photo flow from any page. `AddClothingModal`'s open state is
local to `WardrobePage`, not global; rather than lift it into shared state, the button just
navigates to the existing `/wardrobe/new` route, which already opens that exact modal in its
photo-first mode. Simpler option for a feature-equivalent result.

## Phase 3.5b-2 (part 2, revision 2): design fix pass after the owner rejected the first implementation

The owner reviewed the Phase 3.5b-2 (part 1) implementation and found it "dated and SaaS-like" —
gradients and translucent dark panels left over from the old dark theme, all-caps letter-spaced
labels everywhere, arch-shaped tiles the owner had already rejected once, a cluttered dashboard
with filters/search/stats instead of a real home screen, and a bloated Profile page. They revised
`docs/design/DESIGN_SPEC.md` directly (§11 "Luxury rules", mandatory) and regenerated every mockup
to match (no arches, olive-khaki instead of olive-green, a real Adèle photo, a simple Profile). This
entry records the implementation decisions and simplifications made while applying that revision,
in the order the spec's 11 rules were tackled.

**Scope:** `frontend/` only, per the spec's own scope line. No backend changes.

**1–2. Tokens, gradients, hard-coded colours (mechanical, app-wide):**
- `--color-error`/`--color-warning`/`--color-disabled` (not in the spec's own palette table, but
  needed for form/status states) were previously defined in `global.css`. Moved them into
  `styles/tokens.css` itself, since that's the one file the new CSS guard exempts from the
  no-hex-outside-tokens rule — keeping them in `global.css` would have made the guard fail on
  `global.css` forever.
- Every `rgba(...)` in the app was a leftover from the old dark theme: either a true modal backdrop
  (converted to `color-mix(in srgb, var(--color-text) NN%, transparent)` — correct in both themes,
  since a dim scrim should always key off the current theme's "ink" colour) or a translucent "panel"
  background meant to sit on a dark card (these needed to become a flat `var(--color-surface)` or
  `var(--color-tile)`/`var(--color-chip)`, per "every surface must use tokens"). Getting this
  distinction right the first time was not fully achieved — see the "evening-mode contrast
  regressions" entry below for the follow-up fix.
- Skeleton shimmer bars (wardrobe/outfits/profile) used an animated gradient sweep; replaced with a
  flat `var(--color-tile)` fill and a simple opacity pulse (`1 → 0.55 → 1`), which reads as "loading"
  just as clearly without a single gradient.
- Primary-button gradients (`linear-gradient(135deg, blush, blush-strong)`, copy-pasted into ~10
  component CSS files) all became the flat `var(--color-button-bg)` token, which already exists and
  is correctly defined per theme (bordeaux in Day, a lighter rose in Evening for contrast).

**3. No arches:** `WardrobeCard`, `OutfitCard`, the dashboard's old `CategoryStrip`/`RecentOutfits`
(both since deleted in the Home rebuild), and the garment illustrations in `WardrobeEmptyState`/
`OutfitsEmptyState` all used an asymmetric `999px 999px X X` border-radius or a literal
`--radius-arch` token. Replaced with `var(--radius-frame)` (6px) per spec §5, and `WardrobeCard`'s
image aspect ratio changed from 4:5 to the spec's 3:4.

**4. Typography:** stripped `text-transform: uppercase` and its paired `letter-spacing` from every
CSS file (buttons, eyebrows, section titles, form labels, small badges) — the spec's "small caps
only for tiny metadata if ever" reads as a narrow exception, and every regenerated mockup shows
sentence case even on badges ("To review", not "TO REVIEW"), so the simpler, consistent choice was
sentence case everywhere, no exceptions. Converted the app's various "eyebrow" labels (page kickers,
card eyebrows, the stylist's "Wardrobe awareness", outfit-card headers) to the spec's Cormorant
italic treatment. Found two page titles that were literally over the "no 5rem names" line it warns
against (`WardrobeToolbar` and `OutfitsToolbar`'s `h1` topped out at 4.6rem/5.4rem) — resized both,
and every other page title, to `clamp(2rem, 4vw, 2.75rem)` (44px desktop, matching spec §4 exactly).

**5. Adèle imagery:** new shared `AdeleAvatar` component (`adele-avatar.jpg` in a circle, decorative/
empty `alt`) wired into the stylist chat header ("Adèle · AI stylist" eyebrow next to the
conversation title), every assistant chat bubble (replacing a generic Sparkles icon), and the Home
dashboard's "Adèle note" inside Today's Look. `adele-portrait.jpg` is used in the chat's empty state.
**`adele-full.jpg` is not used yet** — per spec §6/§2 it belongs on the first-visit/empty-wardrobe
screen (mockup `08-phone-first-visit.png`, "3 steps, photo tip, privacy note"), and that screen
wasn't rebuilt to match that mockup's content in this pass; `WardrobeEmptyState` only got the
mechanical token/gradient/arch cleanup from rules 1–3, not a content rebuild. Flagged as remaining
work, not forgotten — none of the 11 numbered instructions in this revision explicitly called for a
first-visit-screen rebuild (only Home and Profile got explicit IA-rebuild instructions), so it was
left out of scope for this pass rather than attempted under time pressure. Also removed the orphaned
`WomanOutline.tsx`/`.module.css` outright (unused since Phase 3.5-direction dropped it from the
dashboard; the instruction said to remove it, not just leave it unused).

**6. Home rebuild:** the dashboard's entire information architecture changed from filters/search/
stats/category-strip to the spec's greeting → Today's Look → Add a piece/Pieces to review/Ask Adèle
→ wardrobe colour palette → recently added, per mockup `01-home.png`. Simplifications made along the
way, each judged the "simpler option" under the hard rules:
- **No weather:** the spec's Home mockup shows "11° · light rain" next to the date, and Profile's
  city field is captioned "for the weather in your daily look" — but no weather API integration
  exists anywhere in this codebase (confirmed by grep; only AI "season" reasoning logic exists, not
  real weather). Implementing a weather provider was out of scope for a design/CSS pass. The
  greeting shows date only; the city field stays in Profile for infra a later phase can build on.
- **Date shown in English, not French:** the mockup's eyebrow reads "Dimanche 22 novembre". Spec §1
  says "every functional label stays in plain English" and reserves French for decorative eyebrows
  like *le look du jour*; a date is informational/functional content, not decoration, so it renders
  in English ("Sunday, November 22").
- **"Wear today" has no persisted state:** there's no `worn`/`planned` concept on `Outfit` yet — spec
  §8 explicitly assigns that state to the Calendar feature, which is still a placeholder page (a
  later phase). "Wear today" shows a success toast only; it doesn't persist anything. Revisit once
  Calendar is built and gains real worn/planned tracking.
- **"Another idea" cycles client-side through existing outfits**, not a new AI recommendation call —
  it increments an index into `data.recentOutfits` (already fetched). Calling the real outfit
  recommendation engine for this button would turn a visual/IA fix pass into new AI-feature work;
  the simpler option reuses data already on the page. The button only renders when more than one
  outfit with items exists.
- **"Add without a photo" opens the same `/wardrobe/new` modal as the photo button**, rather than
  jumping straight to `AddClothingModal`'s manual sub-state — that state is local to the modal with
  no URL/query-param hook today, and adding one for a single button felt like scope creep for this
  pass. The user reaches the same manual-entry option with one extra click inside the modal.
- **"Ask Adèle"'s input and suggestion chips navigate to `/stylist` with the message passed as router
  state** (`navigate(routes.stylist, { state: { prefill: message } })`); `StylistPage` sends it once
  on mount via `useStylist().sendMessage` and immediately clears the router state so a back/forward
  navigation or remount can't resend it.
- **Wardrobe colour palette swatches are data-driven, not CSS:** the palette shows each user's actual
  garment colours (camel, black, ivory, navy...), which can't live as static CSS classes — they're
  per-user data, not brand tokens. `components/dashboard/colorSwatches.ts` maps canonical colour
  names to representative hexes, applied via inline `style={{background}}` in `WardrobeColorPalette`.
  This is why the CSS guard only scans `*.css` files: colour swatches that are inherently runtime
  data belong in JS/TS, not CSS, regardless of the guard.
- Deleted `TopHeader`/`SearchBar`/`StatsOverview`/`CategoryStrip`/`RecentOutfits`/`QuoteBanner`/
  `RightRail` outright rather than re-skinning them — none of their content survives in the new IA.
  `RightRail` was also the last place in the whole app with literal hex colour values (a 16-swatch
  colour-picker filter + a gold/silver conic-gradient swatch) — deleting it, rather than tokenizing
  it, is what makes the CSS guard unconditionally clean; the filter itself is explicitly removed from
  Home by spec §11.5 ("no wardrobe filters, colour pickers... on Home"), not replaced.

**7. Profile rebuild:** compact header, "About you" (first/last name, city, birth date — phone and
bio dropped from the UI), "Your style" (read-only summary + "Edit style"), "Appearance", "Account"
(email/password/delete rows). Backend fields/endpoints are untouched; phone/bio/gender/address/
postal_code are read back from whatever's already stored and resent unchanged on every save (same
pattern Phase 2 already used for gender/address/postal_code — extended to phone/bio here since they
lost their UI). Simplifications:
- **Photo "Change"/"Remove" sit next to the avatar**, not at the header's far right as in
  `11-profile.png`. Same control, simpler layout — no functional difference, just a different
  position for the same two actions.
- **Email now saves independently** via a small inline form in the Account row (the backend's
  `update_profile` replaces the whole profile dict in one PUT, so this calls the same full-payload
  builder as "About you", just with the email field overridden).
- **Delete account is two clicks instead of one:** the Account row's "Delete…" link reveals the
  existing `DeleteAccountCard` unchanged, which itself still requires its own "Delete Account" click
  before showing the type-your-email confirmation field. Reusing the existing, already-tested
  component outright (rather than flattening its two-step reveal into the new row) was judged safer
  than modifying destructive-action code in a visual pass.

**8–11 (wardrobe card menu, stylist contrast, outfits/login/register, sidebar logo):** no
simplifications beyond what's described in the commit messages — these were implemented as
instructed. The chat-bubble contrast fix (rule 9) surfaced a broader pattern during review: pairing
the deliberately theme-constant `--color-olive` text (spec §3: used for "selected tab/segment
background, worn check", not meant to flip) or the deliberately theme-locked-light `--color-tile`
background (kept light "so garments stay true to colour") with the *other*, theme-flipping half of a
text/background pair silently fails contrast in Evening mode while looking fine in Day mode. Audited
every such pairing introduced or touched in this pass and fixed the real regressions found
(`WardrobeCard`'s badges and ⋯ menu, `ConversationHistory`'s session rows, `OutfitPreview`'s selected
items, `AddClothingModal`'s photo dropzone, `ProfilePhotoUploader`'s avatar fallback,
`PiecesToReviewCard`'s count badge) — see the commit for the full list. Did **not** attempt a full
WCAG contrast re-audit of every pre-existing olive/blush badge in the app from before this session;
that's a larger, separate piece of work than this design-fix pass asked for.

**CSS guard test implementation:** `frontend/src/styles/cssTokenGuard.test.ts` scans every `*.css`
file (except `tokens.css`) for `gradient(`, `rgba(`, or a hex colour, using
`import.meta.glob(..., {query: "?raw"})` to read real file contents at test time. Getting this
working cleanly took two false starts, recorded in the commit message in full: a `node:fs`-based
version needed `@types/node` to pass `tsc -b`, but that package's global ambient declarations broke
an unrelated existing test by colliding with the DOM lib's timer types; `import.meta.glob` initially
returned empty strings for every file because Vitest's default `css: false` test config stubs out
*all* CSS imports (including `?raw` ones) unless you opt in, and opting in (`test.css: true`) broke
a different existing test because jsdom's CSS engine doesn't reliably support this project's modern
CSS for testing-library's accessible-name computation. Final answer: a local ambient `.d.ts` shim
(`styles/node-fs-shim.d.ts`) typing only the few `node:fs`/`node:path` functions actually used, as
scoped module declarations — no new dependency, no global config change, nothing to collide with.

## Phase 3.5b-2, revision 3 ("Quiet luxury") — the owner rejected revision 2 too

The owner reviewed revision 2 and called it "too big, not luxurious, fussy" — too much
whitespace/padding, pill-shaped everything, rounded cards with shadows. They sent a REVISION 3
block in `docs/design/DESIGN_SPEC.md` (overrides everything below it) with four new mockups
(`01-home.png`, `02-wardrobe.png`, `11-profile.png`, `12-chat.png`) and a 9-item punch list: much
smaller type/control scale (14px body, 38/40px controls, 2px radius everywhere except the chat
suggestion chips), a plain-text sidebar, hairline-separated sections instead of bordered cards, and
full rebuilds of Home/Wardrobe/Chat/Profile plus a lighter pass on every remaining page. This entry
records decisions and flagged deviations made while applying it; implementation detail for each
item is in its own commit message.

**⚠️ Flagged: outfit-recommendation Like/Dislike feedback removed from the chat UI (item 6).** The
new chat mockup (`12-chat.png`) only shows "Save outfit"/"Add to calendar"/"Swap a piece" on an
outfit card — no thumbs-up/down. This is a real, previously-shipped, backend-connected feature
(Phase 3c's `POST /recommendations/feedback`) being dropped from the UI, which conflicts with the
general "don't remove user-facing features" rule. Followed the owner's own explicit, detailed
mockup here rather than the general rule, since the mockup is the more specific and more recent
instruction — but flagging it clearly rather than silently complying, since it's exactly the kind
of change that rule exists to catch. `services/recommendationService.ts` and its test are left in
place and still fully functional, just unreferenced by any component now, so the buttons can be
re-added in one sitting if this wasn't intentional.

**Chat "attach a photo" button is a stub (item 6).** The mockup's composer has a "＋" button that
"adds a photo of a piece" inline in the conversation. No backend endpoint accepts an image
attached to a chat message today — building that (upload handling, associating an image with a
turn, surfacing it back through SSE) is a real feature well beyond a frontend design pass. The
button renders and is keyboard-reachable per the mockup, but shows a "coming soon" toast instead.

**Chat "Add to calendar" is also a stub.** Calendar itself is still the Phase-8 placeholder page
(§8 of the base spec explicitly scopes the real Calendar feature as future work, and REVISION 3
doesn't change that). "Add to calendar" shows the same "coming soon" toast rather than linking to
a feature that doesn't exist yet.

**Chat suggestion chips now use real backend data.** While rebuilding the composer's suggestion
chips to match the mockup, found that the backend's structured chat response already defines
`follow_up_suggestions` (`AdelleStructuredResponse.follow_up_suggestions`) but the web client never
read it anywhere. Wired it through (`StylistMessage.followUpSuggestions`, extracted in
`useStylist.ts`) so these chips show Adèle's real per-turn suggestions once a conversation is
under way, falling back to 4 static starter prompts only for a brand-new conversation (which has no
assistant turn to draw suggestions from yet). Better than inventing a static generic set, and no
backend change was needed since the field already existed.

**Wardrobe category tab counts need an extra unfiltered fetch (item 5).** The category tabs on
`02-wardrobe.png` show every category's count regardless of which one is selected, but
`useWardrobeData`'s `items` are server-filtered by the active category. Added a second, always-
unfiltered `ClothingService.list({})` call in `WardrobePage` just for counting, refetched whenever
the filtered `items` change. Acceptable for a beta-sized wardrobe with no pagination; worth
revisiting (e.g. a dedicated counts endpoint) if wardrobes grow large enough for this to matter.

**Wardrobe cards gained a real favourite toggle.** The mockup's heart icon on every card is clearly
an interactive toggle (filled vs. outline), not the old read-only "Favorite" badge shown only on
already-favourited items. Wired a new `onToggleFavorite` through `WardrobeCard`/`WardrobeGrid` to
the existing `updateItem({ is_favorite })` call — no backend change needed, the capability already
existed, it just wasn't exposed as a one-click toggle from the grid before.

**Profile's "Favorite seasons" chip group dropped from the UI (item 7).** The new Profile mockup
(`11-profile.png`) only shows "Colours you like to wear", "Styles that feel like you", and (behind
"More options") Occasions and Brands — no Seasons group. Removed it from the rendered UI rather than
inventing a place for it the mockup doesn't show. The `seasons` field on `StylePreferencesValues`
and the backend's `style_preferences.taste.seasons` are untouched — any value a user set earlier via
mobile or an older build of this page is preserved and still sent back unchanged on every save, it's
just not editable from this screen anymore. Revisit if the owner wants it back (e.g. under "More
options" alongside Occasions/Brands).

**Garment photo crop is only rendered in the review dialog, not yet re-applied to every thumbnail
(item 9).** The non-destructive crop tool (3:4 frame, drag/zoom/rotate/reset) saves a crop
rectangle (`x/y/width/height` fractions of the rotated image + a 0/90/180/270 rotation) on
`ClothingItem.image_crop`, and the review dialog's own photo panel renders it live via CSS
transforms (`utils/garmentCrop.ts`). Applying that same saved crop to every other place a garment
photo appears — the wardrobe grid, the outfit builder's item picker, chat's outfit-recommendation
cards — would need either a second CSS-transform renderer wired into each of those components
(each needs the image's natural pixel size via `onLoad`, which these smaller/lazier-loaded
thumbnails don't currently track) or a server-side derived/cropped image variant. Neither is a
backend-migration-sized change, but both are more than the "minimal backend changes for item 9"
the owner authorized, and the literal ask ("every garment frame shows the whole garment via
object-fit: contain, never crop/overflow") is satisfied either way — those thumbnails show the
full, uncropped original photo, which was always a correct (if not crop-respecting) rendering.
Revisit by building a small shared `<CroppedGarmentImage>` component around the existing
`garmentCrop.ts` math if the owner wants the crop reflected everywhere.

**Replacing a photo clears any saved crop (item 9).** `ClothingItemService.upload_image()` now
passes `image_crop=None` whenever a new photo is uploaded over an existing one, since a crop
rectangle computed for the old photo's pixels is meaningless against a new image. The owner can
re-crop the new photo from the review dialog same as for any fresh upload.


## Fix pass 2 (2026-12-02): Today's look frames, outfit collage, crop on every photo

**Today's look uses fixed 160px-wide 3:4 frames.** The garment row no longer stretches to fill the column. Each frame stays 160px wide (inside the 150–170px range) at a 3:4 ratio. "Show another look" is always shown next to "Wear today". Adèle's note uses the generated reason; the generic "Chosen from your wardrobe for this occasion." line is replaced by a sentence that names the pieces and a capitalised occasion.

**Outfit cards use a 2-column collage.** Every piece is shown in a two-column collage (a 2×2 when there are four pieces). The Occasion / Season / Pieces table is replaced by one line, for example "Casual · 2 pieces · Nov 23".

**The saved crop travels with outfit and chat payloads.** Applying the crop on home, outfits, and chat needs `image_crop` on those responses, not only on the wardrobe item. `OutfitService` now includes `image_crop` on each outfit's clothing items, and chat outfit snapshots include it too (wardrobe context carries `image_path` and `image_crop`). This supersedes the revision-3 note above that the crop was only rendered in the review dialog.

## Onboarding (2026-12-02)

**Home shows onboarding only while the wardrobe is empty.** After sign-in, `/` asks for the clothing-item total. Zero items is the first-login state, so that visit shows "Add your first piece" with two actions: "Add several items" (primary, opens the existing batch upload) and "Upload one photo" (secondary, opens the existing single-item form). One or more items, and a failed count, keep the existing home screen. Other routes are unchanged. There is no separate "seen" flag: deleting the last garment brings the same empty-wardrobe screen back.
