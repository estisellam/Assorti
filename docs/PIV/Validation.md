# Validation (PIV)

| Field | Value |
|-------|-------|
| Status | MVP validated |
| Last Updated | 2026-07-29 |

Validation criteria for the Assorté MVP against implemented functionality.

---

## Functional Validation

| Feature | Validation method | Status |
|---------|-------------------|--------|
| User registration/login | `tests/desktop/test_session_lifecycle.py`, manual desktop flow | ✅ |
| Clothing item CRUD | API routes + wardrobe module | ✅ |
| Outfit CRUD | API routes + outfits module | ✅ |
| Adèle conversation | `tests/ai/test_adelle_service.py`, `tests/ai/test_adele_conversation.py` | ✅ |
| Outfit generation | `tests/ai/test_outfit_engine_regression.py` | ✅ |
| Outfit refinement | `tests/ai/test_outfit_refinement.py` | ✅ |
| Intent routing | `tests/ai/test_intent_detector.py` | ✅ |
| Wardrobe analysis | `tests/ai/test_wardrobe_analysis_advisor.py` | ✅ |
| Shopping recommendations | `tests/ai/test_wardrobe_shopping_advisor.py` | ✅ |
| Calendar events | `tests/services/test_calendar_event_service.py`, `tests/desktop/test_calendar_module.py` | ✅ |
| Dashboard analytics | `tests/desktop/test_dashboard_analytics.py` | ✅ |
| Event store | `tests/services/test_event_store_service.py` | ✅ |
| RAG retrieval | `tests/ai/test_rag_pipeline.py` | ✅ |
| Health endpoint | Manual `GET /api/v1/health` | ✅ |

---

## Non-Functional Validation

| Criterion | Evidence | Status |
|-----------|----------|--------|
| Type hints on signatures | Codebase convention | ✅ |
| Layer separation | Architecture review | ✅ |
| AI regression tests | 70+ AI test files | ✅ |
| Graceful AI failure | `tests/ai/test_graceful_errors.py`, desktop recovery tests | ✅ |
| Database migrations | 9 Alembic versions apply cleanly | ✅ |
| Local AI (no cloud dependency) | Ollama gateway | ✅ |

---

## Critical Path Validation

These three subsystems have dedicated regression coverage and must pass before release:

### 1. Outfit Engine

```bash
PYTHONPATH=backend pytest tests/ai/test_outfit_engine_regression.py tests/ai/test_outfit_building.py tests/ai/test_engine_buckets.py -v
```

### 2. Refinement

```bash
PYTHONPATH=backend pytest tests/ai/test_outfit_refinement.py tests/ai/test_outfit_follow_up.py tests/ai/test_outfit_request_state.py -v
```

### 3. Conversation Routing

```bash
PYTHONPATH=backend pytest tests/ai/test_intent_detector.py tests/ai/test_adelle_service.py -v
```

---

## Manual Validation Checklist

- [ ] Start Ollama with `llama3.2` and `nomic-embed-text`
- [ ] Run backend: `uvicorn app.main:app` from `backend/`
- [ ] Run desktop: `python desktop/app.py`
- [ ] Register user, add clothing items with photos
- [ ] Ask Adèle for an outfit recommendation
- [ ] Refine with "more casual" or "swap shoes"
- [ ] Save outfit, view on dashboard charts
- [ ] Create calendar event linked to outfit
- [ ] Verify health endpoint returns healthy

---

## Known Limitations

- AI features require running Ollama locally
- No automated E2E test against live Ollama in CI
- Event store has no user-facing timeline yet
- Weather-aware features not implemented

---

## Related Documentation

- [`TESTING.md`](../../TESTING.md)
- [`docs/PIV/TestingStrategy.md`](TestingStrategy.md)
