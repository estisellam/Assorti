# Phase 4: Cloud AI provider for production, with cost rules (beta MUST)

Owner-approved, 2026-11-24. Applies to every AI call: garment tagging, detection (batch upload), Adèle chat.

## Before writing code
1. Inventory every place in the code that calls an AI model (tagging, detection, Adèle chat, batch upload, embeddings/RAG).
2. Propose a plan with:
   - 2–3 provider/model options: a cheap fast model for tagging/detection, a high-quality model for Adèle.
   - Estimated monthly cost per active user for this scenario: 30 items in the first upload, 5 new items per month, 40 messages to Adèle per month. Use the providers' **current official pricing pages** (cite URL + date checked), not memory. Show the arithmetic.
   - For each option: data handling (is API data used for training? retention period? zero-retention option? data-processing agreement? region).
   - Which files change.
3. **Wait for the owner's approval before writing code.** Branch beta-launch, small commits, update docs/LAUNCH_PROGRESS.md after each commit.

## Cost rules

### 1. Analyse once, store
- Each image is analysed once, at upload. Results (type, colour, cut, style, season, …) are stored in the database.
- No re-analysis of an existing image unless the user explicitly asks ("Re-analyze").

### 2. Adèle works with text, not images
- Adèle receives the wardrobe as structured text (item id + tags), never the images.
- An image goes to Adèle only when the user uploads a new one in the chat (e.g. "what do you think of this look?").
- For large wardrobes send only the items relevant to the question (filter by season, occasion, type), not the whole wardrobe.

### 3. Model routing
- Tagging/detection: cheap fast model. Adèle chat: high-quality model.
- Chosen in config / environment variables, so a model can be swapped without code changes.

### 4. Image sizing
- Before sending to a model: downscale to the smallest resolution that still detects well. Test on the batch-upload test set and recommend a size.
- Storage: compressed WebP + a thumbnail for grids. The original is kept separately for "back to original".

### 5. Background removal and segmentation without an external provider
- These run on our server on CPU (or in the browser if practical). No always-on GPU server.
- If CPU is too slow, present the options and costs to the owner before deciding.

### 6. Short conversations
- Send only the last N messages (default 10) plus a rolling summary of earlier conversation.
- If the provider supports prompt caching, enable it for Adèle's fixed instructions.
- Non-urgent tagging (e.g. bulk re-processing): use the provider's batch API if it is discounted.

### 7. Per-user quotas
- Daily quota for Adèle messages and photo uploads (values in config; propose sensible beta defaults).
- At the limit: a friendly English message in the site's voice ("Adèle is resting until tomorrow"), not an error.

### 8. Cost tracking
- Log every model call: user id only, action type, model, input/output tokens, estimated cost.
- Never log message content or images.
- A simple admin page or script: total cost per day and month, average cost per active user, breakdown by action type.

### 9. Emergency brakes
- Global daily and monthly spend caps (config). Near the cap: alert. Over the cap: the app keeps working, but new AI actions pause with a friendly message.
- Email alerts need an email service; if none is configured yet (phase 6), log a warning and show it on the admin page, and note the dependency.
- Remind the owner to also set a budget alert in the provider's own account.

## Privacy (added)
- Sending garment photos to a cloud provider means photos now leave our server. Update every privacy microcopy that says otherwise ("Your photos stay private" / "processed on our server only") to be accurate, and list the provider in the privacy notice. Phase 5 (consent) must cover this.
- Prefer a provider/plan where API data is not used for training and retention is minimal. Strip EXIF/GPS before sending.

## Security
- API keys only in environment variables, never in code or git. Update .env.example with placeholder names only.
- Ollama stays the local development provider; switching providers is one setting.

## Tests
- Unit tests for model routing, quotas and the emergency brake (with a fake provider; no real API calls in tests).
- One manual run on the batch-upload test set with the cloud provider, and a report: detection quality vs Ollama, actual cost per photo and per conversation.
