# Prompt Registry

Adèle uses a **prompt registry** that maps each detected intent to a dedicated prompt template. System persona, safety rules, and JSON formatting rules are composed at runtime.

---

## Registry

**Class:** `PromptRegistry` in `backend/app/ai/prompts/registry.py`

| Intent | Template builder | File |
|--------|-----------------|------|
| `outfit_recommendation` | `build_outfit_prompt_template()` | `backend/app/ai/prompts/outfit.py` |
| `wardrobe_analysis` | `build_wardrobe_analysis_prompt_template()` | `backend/app/ai/prompts/wardrobe_analysis.py` |
| `shopping_recommendation` | `build_shopping_prompt_template()` | `backend/app/ai/prompts/shopping.py` |
| `item_evaluation` | `build_item_evaluation_prompt_template()` | `backend/app/ai/prompts/item_evaluation.py` |
| `style_question` | `build_style_qa_prompt_template()` | `backend/app/ai/prompts/style_qa.py` |

Every `AdelleIntent` must have a registered template. Missing templates raise `UnknownAdelleIntentError` at startup validation.

---

## System Message Composition

`PromptRegistry.build_system_message(intent)` combines:

1. **Persona** — `ADELE_SYSTEM_PERSONA` from `backend/app/ai/prompts/system.py`
2. **Safety** — prompt injection guard from `backend/app/ai/security/prompt_safety.py`
3. **Global JSON rules** — `GLOBAL_JSON_RULES` from `system.py`
4. **Intent task prompt** — from the intent-specific template

---

## Prompt Builder

`PromptBuilder` in `backend/app/ai/services/prompt_builder.py` assembles the full message list:

- System message (from registry)
- Retrieved RAG documents
- Wardrobe context (filtered)
- Conversation history (capped by `ADELLE_MAX_CONVERSATION_MESSAGES`)
- Few-shot examples (via `FewShotExampleSelector`)
- User message

Input type: `PromptBuildInput`.

---

## Base Template Contract

All templates implement `PromptTemplate` from `backend/app/ai/prompts/base.py`:

- `intent` — matching `AdelleIntent`
- `build_task_prompt()` — intent-specific instructions

---

## Few-Shot Examples

Example library: `backend/app/ai/prompts/examples/library.py`

`FewShotExampleSelector` picks relevant examples based on intent and context.

---

## Outfit-Specific Prompt Notes

The outfit prompt template instructs the LLM to:

- Present engine-selected garments (not invent items)
- Return structured JSON with caption, outfit items, and styling notes
- Reference retrieved fashion knowledge
- Stay within token budget

Engine diagnostics may be included for transparency (`OutfitEngineDiagnosticsDetail`).

---

## Validation and Safety

| Component | Path | Role |
|-----------|------|------|
| Prompt safety | `backend/app/ai/security/prompt_safety.py` | Injection detection, refusal message |
| Response validator | `backend/app/ai/services/response_validator.py` | JSON schema validation |
| Caption grounding | `backend/app/ai/services/caption_grounding.py` | Ensure captions reference real items |

---

## Tests

- `tests/ai/test_prompt_registry.py`
- `tests/ai/test_prompt_builder.py`
- `tests/ai/test_prompt_safety.py`

---

## Related Documentation

- [`AI_ARCHITECTURE.md`](AI_ARCHITECTURE.md) — where prompts fit in the pipeline
- [`RAG.md`](RAG.md) — knowledge injected into prompts
- [`docs/PIV/PromptHistory.md`](docs/PIV/PromptHistory.md) — prompt iteration log
