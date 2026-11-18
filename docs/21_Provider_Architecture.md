# Provider-independent AI architecture

Assorti grounds, validates, remembers, and learns. AI proposes visual facts and fashion reasoning.

```
Adèle
  Fashion Brain  |  Personal Brain  |  Live context (StylingContext only)
                      Outfit Planner
                 Constraint Validator
                    Final outfit
```

## Deterministic (must remain)

- Image preprocessing, vocab normalization, user confirmation
- Candidate retrieval (`MAX_OUTFIT_CANDIDATES=12`, `MAX_CANDIDATE_ITEMS=48`)
- Hard constraints: `no_heels`, `must_include_item_ids`, locked items, exclusivity, footwear structure
- Preference evidence/confidence; recommendation events
- Chat captions may be LLM-phrased but never invent item IDs

## AI (provider-swappable)

- `VisionProvider`: compact visual JSON from a preprocessed image only
- `FashionReasoningProvider`: compose `selected_item_ids` from supplied candidates only

Implementations: `ollama`, `remote` (stub, no paid calls), fashion `deterministic` fallback.

Chat (`OLLAMA_MODEL`), Vision (`VISION_PROVIDER` + `OLLAMA_VISION_MODEL`), and Fashion (`FASHION_REASONING_PROVIDER`) are independently configurable. There is no silent remote↔local swap.

## Local Vision baseline (this Mac)

Supported production path:

`photo → preprocess (768px vision JPEG) → OllamaVisionProvider → qwen3-vl:2b-instruct → v3-compact-fashion (num_predict=256) → normalize → pending_review → user confirm → ClothingItem`

Decisions:

- `llama3.2-vision` is too large for this Docker VM (~11.67 GiB).
- `qwen3-vl:2b` (thinking) does not put JSON in `message.content`; it is not production Vision.
- `qwen3-vl:2b-instruct` is the current local Vision model (`ea422f1e7365`, ~1.9 GB).
- `gemma3:4b` was pulled but failed Ollama 0.24.0's MemFree-based fit check (3.9 GiB requested vs 3.4 GiB reported). Do not treat it as production.
- Human review is mandatory. Confirmed metadata plus `vision_raw` / `initial_prediction` / `corrected_fields` is the future eval dataset. No fine-tuning has been run.

Keep-alive: chat `OLLAMA_KEEP_ALIVE=10m`, vision `OLLAMA_VISION_KEEP_ALIVE=5m` so both large models are not held resident by default.

## Supervised export shape

Confirmed items only (`analysis_status=confirmed`). See `app.ai.styling.correction_dataset.supervised_record`.

