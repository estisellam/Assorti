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
