# Testing

Assorté uses **pytest** with 97 test modules and 680+ collected test cases. Tests require `PYTHONPATH=backend` (and `desktop` for desktop tests).

---

## Running Tests

```bash
# All tests
PYTHONPATH=backend:desktop pytest

# AI tests only
PYTHONPATH=backend pytest tests/ai/

# Desktop tests only
PYTHONPATH=backend:desktop pytest tests/desktop/

# Service tests
PYTHONPATH=backend pytest tests/services/

# Single file
PYTHONPATH=backend pytest tests/ai/test_outfit_refinement.py -v
```

---

## Test Structure

```text
tests/
├── conftest.py              — shared fixtures (DB, auth helpers)
├── ai/                      — AI pipeline, outfit engine, RAG, persona (70+ files)
├── desktop/                 — MVP modules, UI behavior (20+ files)
│   └── conftest.py          — Qt fixtures
└── services/                — backend service layer (3 files)
```

---

## Coverage by Domain

### AI (`tests/ai/`)

| Area | Example tests |
|------|---------------|
| Outfit engine | `test_outfit_engine_regression.py`, `test_outfit_building.py`, `test_engine_buckets.py` |
| Refinement | `test_outfit_refinement.py`, `test_outfit_follow_up.py`, `test_outfit_request_state.py` |
| Intent detection | `test_intent_detector.py`, `test_outfit_intent_patterns.py` |
| Adèle service | `test_adelle_service.py`, `test_adele_conversation.py` |
| Fashion intelligence | `test_fashion_intelligence.py`, `test_fashion_intelligence_engine.py` |
| RAG | `test_rag_pipeline.py`, `test_rag_ingester_cache.py` |
| Prompts | `test_prompt_registry.py`, `test_prompt_builder.py`, `test_prompt_safety.py` |
| Wardrobe | `test_wardrobe_index.py`, `test_wardrobe_intelligence.py`, `test_wardrobe_context_builder.py` |
| Gateway | `test_ollama_gateway.py` |
| Preference learning | `test_preference_learning.py` |

### Desktop (`tests/desktop/`)

| Area | Example tests |
|------|---------------|
| Stylist module | `test_stylist_module.py`, `test_stylist_interactions.py`, `test_stylist_chat_scroll.py` |
| Dashboard | `test_dashboard_analytics.py`, `test_dashboard_categories.py` |
| Calendar | `test_calendar_module.py` |
| Navigation | `test_sidebar_navigation.py`, `test_session_lifecycle.py` |
| Graceful errors | `test_stylist_graceful_errors.py`, `test_stylist_response_recovery.py` |

### Services (`tests/services/`)

- `test_event_store_service.py`
- `test_calendar_event_service.py`
- `test_clothing_item_metadata.py`

---

## Critical Regression Suites

These must pass before merging changes to AI routing or outfit engine:

| Test file | Protects |
|-----------|----------|
| `test_outfit_engine_regression.py` | End-to-end outfit generation |
| `test_outfit_refinement.py` | Refinement pattern parsing |
| `test_intent_detector.py` | Conversation routing |
| `test_adelle_service.py` | Full Adèle pipeline |
| `test_outfit_hard_constraints.py` | Constraint enforcement |
| `test_outfit_color_constraints.py` | Color rules |

---

## Fixtures

- `tests/conftest.py` — database session, test user, auth token helpers
- `tests/desktop/conftest.py` — QApplication instance for Qt tests

---

## Configuration

Dependencies in `requirements.txt`. No separate `pytest.ini` required; set `PYTHONPATH` as shown above.

Async tests use `pytest-asyncio` where needed.

---

## Related Documentation

- [`docs/13_Test_Plan.md`](docs/13_Test_Plan.md) — original test plan
- [`docs/PIV/TestingStrategy.md`](docs/PIV/TestingStrategy.md) — PIV testing strategy
- [`docs/testing/README.md`](docs/testing/README.md) — testing doc index
