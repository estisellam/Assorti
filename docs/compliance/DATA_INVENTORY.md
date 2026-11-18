# Data inventory (from current code)

This is a technical inventory. It is not a legal opinion.

Assumptions: single self-hosted backend + local Ollama. No third-party analytics, ads, crash reporters, or remote AI unless `VISION_PROVIDER` / `FASHION_REASONING_PROVIDER` is set to `remote` (stubs, not configured).

| Category | What | Why | Where | Retention (code) | Access | Sent to AI | Leaves device | Third party |
|---|---|---|---|---|---|---|---|---|
| Account | email, password hash (bcrypt), display name, avatar path, `is_active` | Auth | `users` | Until account deletion | Owner + whoever holds a valid JWT | No (email forbidden in LLM context) | To your API server | None in current code |
| Optional profile JSON | phone, birth_date, gender, address, city, postal_code in `style_preferences.profile` | Profile form | `users.style_preferences` | Until deletion | Owner | Must not be sent (minimization keys) | Server | None |
| Auth tokens | JWT `sub`+`exp`, HS256 | Session | Device SecureStore; server is stateless | Token TTL (default 30 min). Logout is client-only. **No server revocation.** | Bearer holder | No | Token stays on device except Authorization header to API | None |
| Style preferences / constraints | User-chosen styles, colors, no_heels, etc. | Styling | `users.style_preferences` | Until deletion | Owner | Compact prefs to Fashion; learned prefs to chat context | Server / local Ollama | None unless remote AI enabled |
| Inferred preferences | RecommendationEvent likes/dislikes; preference learning | Ranking | `recommendation_events`; derived in memory | Events deleted on account delete | Owner | Compact color/style summaries | Server / local Ollama | None |
| Wardrobe metadata | names, categories, colors, fashion_metadata, provenance | Product | `clothing_items` + event store | Until garment or account delete. Events anonymized on account delete | Owner APIs | Candidate compact descriptors; chat wardrobe context | Server / local Ollama | None |
| Clothing photos | original/display/thumb/vision variants | Display + Vision | `uploads/clothing-items/{user_id}/` | Deleted with item/account | **Owner JWT required unless `ALLOW_PUBLIC_UPLOADS=true`** | Vision: image bytes only | Server / local Ollama | None |
| Vision predictions / corrections | `fashion_metadata` including initial_prediction, confirmed labels | Analysis + dataset helpers | clothing JSON | Until delete | Owner | Vision output stored; not re-sent as images | Server | None |
| Conversations / messages | chat text, outfit payloads | Adèle | `ai_conversations`, `ai_messages` | Until conversation or account delete | Owner | Bounded history to chat LLM (`adelle_max_conversation_messages`) | Server / local Ollama | None |
| Outfits | saved looks | Product | `outfits` | Until delete | Owner | Not full DB dumps to Fashion | Server | None |
| Calendar | titles, times, location, dress_code | Event styling | `calendar_events` | Until delete | Owner | Titles/locations may enter wardrobe context | Server / local Ollama | None |
| Logs | timings, IDs, upload filenames | Ops | process logs | **DECISION REQUIRED** | Operators | No | Host | None in code |
| Event store | domain events; register/login payloads previously included email | CQRS | `events` | Rows kept; **email keys stripped and user_id nulled on account delete** | Operators | No | Server | LEGAL REVIEW: audit vs erasure |
| Correction export helpers | item_id, image_path, labels | Future eval | In-memory helpers only | N/A until export is enabled | Dev | N/A | N/A | `allow_model_training_export` default **false** |

**DECISION REQUIRED:** backup retention, log retention, operator access, production host region.
