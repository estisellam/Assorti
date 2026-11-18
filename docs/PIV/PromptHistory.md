# Prompt History (PIV)

| Field | Value |
|-------|-------|
| Last Updated | 2026-07-29 |

Record of prompt system evolution in Assorté's Adèle AI stylist.

---

## Architecture

Prompts are managed through a **registry pattern**, not ad-hoc strings in service code.

| Component | Path |
|-----------|------|
| Registry | `backend/app/ai/prompts/registry.py` |
| System persona | `backend/app/ai/prompts/system.py` |
| Base template | `backend/app/ai/prompts/base.py` |
| Builder | `backend/app/ai/services/prompt_builder.py` |

---

## Intent Templates

Each `AdelleIntent` has a dedicated template:

| Intent | Template file | Purpose |
|--------|--------------|---------|
| `outfit_recommendation` | `prompts/outfit.py` | Present engine-selected outfits |
| `wardrobe_analysis` | `prompts/wardrobe_analysis.py` | Analyze wardrobe balance and gaps |
| `shopping_recommendation` | `prompts/shopping.py` | Recommend purchases to fill gaps |
| `item_evaluation` | `prompts/item_evaluation.py` | Evaluate new item compatibility |
| `style_question` | `prompts/style_qa.py` | Answer styling questions |

---

## Evolution Timeline

### v1 — Monolithic system prompt

Early Adèle used a single system prompt with all instructions. Moved to intent-specific templates when routing was introduced.

### v2 — Intent-specific templates

Each intent received its own task prompt. Global JSON rules and persona factored into `system.py`. Registry validates all intents have templates at startup.

### v3 — RAG augmentation

Retrieved knowledge documents injected between system message and wardrobe context. Intent-scoped collections reduce prompt noise. `RAG_TOP_K_OUTFIT=2` for outfit prompts.

### v4 — Engine-grounded outfit prompts

Outfit prompt instructs LLM to present engine-selected garments only. Caption grounding (`caption_grounding.py`) retries when LLM references non-existent items. Structured diagnostics included.

### v5 — Safety and few-shot

Prompt injection guard added to system message. Few-shot example selector (`prompts/examples/library.py`) provides intent-relevant examples.

---

## System Message Structure (Current)

```text
1. ADELE_SYSTEM_PERSONA
2. Prompt safety instructions
3. GLOBAL_JSON_RULES
4. Active intent label
5. Intent-specific task prompt
```

Built by `PromptRegistry.build_system_message()`.

---

## Configuration

| Setting | Value | Effect |
|---------|-------|--------|
| `ADELLE_TEMPERATURE` | 0.35 | Low creativity for consistent JSON |
| `ADELLE_MAX_OUTPUT_TOKENS` | 256 | Caps response length |
| `ADELLE_MAX_CONVERSATION_MESSAGES` | 20 | History window |
| `RAG_TOP_K` | 5 | Knowledge docs retrieved |
| `RAG_TOP_K_OUTFIT` | 2 | Reduced for outfit prompts |

---

## Tests

- `tests/ai/test_prompt_registry.py` — template completeness
- `tests/ai/test_prompt_builder.py` — message assembly
- `tests/ai/test_prompt_safety.py` — injection detection

---

## Related Documentation

- [`PROMPTS.md`](../../PROMPTS.md)
- [`AI_DECISIONS.md`](../../AI_DECISIONS.md)
