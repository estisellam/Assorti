# Tasks Documentation Index

Development task tracking and workflow for Assorté.

## Workflow

Follow the Cursor development workflow in [`README.md`](../../README.md):

1. Read relevant documentation
2. Inspect existing code
3. Explain the plan
4. List affected files
5. Implement scoped changes only
6. Add/update tests
7. Update documentation when architecture changes

## Definition of Done

From project README:

- Requested behavior works
- Architecture rules followed
- No unrelated file changes
- Relevant tests pass
- Type hints present
- Documentation updated when required

## Documentation Update Rules

| Change type | Update |
|-------------|--------|
| Product behavior | `docs/02_PRD.md` or `docs/PIV/PRD.md` |
| Architecture | `ARCHITECTURE.md`, `docs/04_Architecture.md` |
| Database | `DATABASE.md`, `docs/05_Database_Design.md` |
| API | `API.md`, `docs/06_API_Specification.md` |
| AI | `AI_ARCHITECTURE.md`, `AI_DECISIONS.md` |
| Tests | `TESTING.md`, `docs/PIV/TestingStrategy.md` |

## PIV Tracking

| Document | Purpose |
|----------|---------|
| [`docs/PIV/ImplementationPlan.md`](../PIV/ImplementationPlan.md) | Phase delivery status |
| [`docs/PIV/IterationLog.md`](../PIV/IterationLog.md) | Major iteration history |
| [`docs/PIV/Validation.md`](../PIV/Validation.md) | Validation checklist |

## Roadmap

Future work tracked in [`docs/09_Roadmap.md`](../09_Roadmap.md).
