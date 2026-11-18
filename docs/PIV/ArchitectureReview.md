# Architecture Review (PIV)

| Field | Value |
|-------|-------|
| Review Date | 2026-07-29 |
| Status | MVP architecture validated |

---

## Summary

Assorté's implemented architecture aligns with the documented clean-architecture and MVP principles. The backend follows api → services → repositories layering; the desktop follows view → presenter → model per module. The AI subsystem is well-isolated under `backend/app/ai/`.

---

## Strengths

### Backend Layer Separation

- API routes contain no business logic
- Services orchestrate repositories and optional event store
- Pydantic schemas separate from ORM models
- Dependency injection via `backend/app/core/dependencies.py`

### AI Isolation

- Complete AI stack under `backend/app/ai/` with clear sub-packages
- Gateway abstraction allows LLM provider swap
- Deterministic outfit engine is independently testable
- Wardrobe index / context split prevents engine coverage bugs

### Desktop Modularity

- Seven feature modules with consistent MVP structure
- Shared infrastructure in `desktop/core/` and `desktop/shared/`
- No cross-module presenter imports

### Test Coverage

- 97 test modules, 680+ test cases
- Dedicated regression suites for outfit engine and refinement

---

## Gaps and Technical Debt

| Gap | Impact | Recommendation |
|-----|--------|----------------|
| Empty `cqrs/` folder | Documentation says CQRS; code uses services | Document conceptual CQRS (done in `CQRS.md`); extract handlers only when needed |
| Event store partial wiring | Conversation events defined but not all emitted | Complete wiring in `ConversationService` |
| No event store API | Events queryable only internally | Add read endpoints when dashboard timeline is built |
| RAG JSON vector store | Single-file store may not scale | Acceptable for MVP; migrate to proper vector DB if needed |
| `AdelleService` size | Large orchestrator file | Acceptable for now; extract sub-handlers if it grows further |

---

## Constraint Compliance

| Constraint | Status |
|------------|--------|
| Outfit engine deterministic | ✅ Engine selects garments, not LLM |
| Refinement flow | ✅ Pattern-based, state machine tracked |
| Conversation routing | ✅ Rule-based intent detection |
| Views contain no business logic | ✅ Verified in module structure |
| Secrets from environment | ✅ `settings.py` + `.env` |

---

## Security Review

- JWT authentication on all domain endpoints
- Password hashing via `backend/app/core/security.py`
- Prompt injection detection in `prompt_safety.py`
- User isolation in AI context building
- Event store failures do not expose internals

---

## Scalability Assessment

Current architecture supports single-user desktop deployment. For multi-user cloud:

- SQL Server production path exists
- Connection pooling configured (`database_pool_size`, `database_max_overflow`)
- Wardrobe index caching reduces DB load per message
- No horizontal scaling story yet (acceptable for MVP)

---

## Verdict

Architecture is **fit for MVP release**. Critical AI paths are tested and isolated. Documented gaps are non-blocking for current scope.

---

## Related Documentation

- [`ARCHITECTURE.md`](../../ARCHITECTURE.md)
- [`docs/04_Architecture.md`](../04_Architecture.md)
- [`AI_DECISIONS.md`](../../AI_DECISIONS.md)
