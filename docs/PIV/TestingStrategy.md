# Testing Strategy (PIV)

| Field | Value |
|-------|-------|
| Status | Active |
| Last Updated | 2026-07-29 |

---

## Overview

Assorté uses **pytest** with a test pyramid weighted toward **AI unit tests** and **desktop module tests**, reflecting the complexity of the deterministic outfit engine and MVP UI modules.

**Scale:** 97 test modules, 680+ test cases.

---

## Test Layers

```text
        ┌─────────────┐
        │  Manual E2E  │  Desktop + Ollama + Backend
        ├─────────────┤
        │ Desktop UI  │  tests/desktop/ (Qt fixtures)
        ├─────────────┤
        │  AI Logic   │  tests/ai/ (engine, RAG, persona)
        ├─────────────┤
        │  Services   │  tests/services/
        ├─────────────┤
        │  Unit/Core  │  schemas, patterns, evaluators
        └─────────────┘
```

---

## Priority Test Areas

### P0 — Must pass on every change

| Area | Tests |
|------|-------|
| Outfit engine regression | `test_outfit_engine_regression.py` |
| Refinement | `test_outfit_refinement.py` |
| Intent detection | `test_intent_detector.py` |
| Adelle service pipeline | `test_adelle_service.py` |

### P1 — AI subsystem

- Fashion intelligence evaluators
- Wardrobe index and context builder
- RAG pipeline and ingester cache
- Prompt registry and safety
- Outfit slot engine, completion, retry
- Preference learning

### P2 — Desktop modules

- Stylist chat UI and interactions
- Dashboard analytics computation
- Calendar module
- Session lifecycle and navigation

### P3 — Services

- Event store fail-safe behavior
- Calendar event service
- Clothing item metadata

---

## Test Conventions

- File naming: `test_<subject>.py`
- Function naming: `test_<behavior>`
- AI tests use in-memory fixtures; no live Ollama required for most tests
- Desktop tests require QApplication fixture from `tests/desktop/conftest.py`
- Run with `PYTHONPATH=backend:desktop`

---

## Mocking Strategy

| Component | Approach |
|-----------|----------|
| LLM gateway | Mock `LLMGateway.complete()` in service tests |
| Ollama HTTP | `test_ollama_gateway.py` uses mock httpx client |
| Database | Session fixtures in `tests/conftest.py` |
| Wardrobe data | Factory fixtures with sample garment sets |

---

## Regression Policy

Changes to these files require running the associated P0 tests:

| File | Test suite |
|------|------------|
| `adelle_service.py` | `test_adelle_service.py` |
| `intent_detector.py` | `test_intent_detector.py` |
| `outfit_refinement.py` | `test_outfit_refinement.py` |
| `rule_based_engine.py` | `test_outfit_engine_regression.py` |
| `outfit_request_state.py` | `test_outfit_request_state.py` |

---

## CI Recommendation

```bash
PYTHONPATH=backend:desktop pytest tests/ --ignore=tests/ai/test_ollama_gateway.py -q
```

Live Ollama tests should be optional/manual until CI has Ollama available.

---

## Related Documentation

- [`TESTING.md`](../../TESTING.md)
- [`docs/13_Test_Plan.md`](../13_Test_Plan.md)
- [`docs/PIV/Validation.md`](Validation.md)
