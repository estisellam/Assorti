# Testing Documentation Index

Testing strategy and guides for Assorté.

## Root Documents

| Document | Description |
|----------|-------------|
| [`TESTING.md`](../../TESTING.md) | Test structure, commands, coverage |

## PIV Documents

| Document | Description |
|----------|-------------|
| [`docs/PIV/TestingStrategy.md`](../PIV/TestingStrategy.md) | Testing strategy |
| [`docs/PIV/Validation.md`](../PIV/Validation.md) | Validation checklist |

## Detailed Specifications

| Document | Description |
|----------|-------------|
| [`docs/13_Test_Plan.md`](../13_Test_Plan.md) | Original test plan |

## Test Directories

| Directory | Scope |
|-----------|-------|
| `tests/ai/` | AI pipeline, outfit engine, RAG |
| `tests/desktop/` | MVP module UI tests |
| `tests/services/` | Backend service tests |

## Quick Start

```bash
PYTHONPATH=backend:desktop pytest
```
