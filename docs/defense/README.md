# Assorté — Ultimate Technical Defense Study Guide

**Purpose:** Review this the day before your university defense instead of reopening the full source tree.

**Authority rule:** Every claim in this guide is grounded in the **current repository implementation**. Where documentation and code disagree, **code wins**. Where something exists only as docs/UI prototype without the desktop boot path, it is labeled explicitly.

**How to use**

1. Read `PART_A` → `PART_E` in order once.
2. Memorize the **Cheat Sheet** and **Top 50 Questions** in `PART_E`.
3. Practice saying the **One-minute** and **Five-minute** explanations out loud.
4. Re-open only specific source paths listed under *Important files* when a committee digs deeper.

| Part | Chapters | File |
|------|----------|------|
| A | 1–10 Foundations (structure → DI) | [`PART_A_FOUNDATIONS.md`](PART_A_FOUNDATIONS.md) |
| B | 11–19 Data & write models | [`PART_B_DATA_AND_PATTERNS.md`](PART_B_DATA_AND_PATTERNS.md) |
| C | 20–28 AI, RAG, validation, uploads | [`PART_C_AI_AND_CROSSCUTTING.md`](PART_C_AI_AND_CROSSCUTTING.md) |
| D | 29–37 Features, testing, deployment | [`PART_D_FEATURES_AND_OPS.md`](PART_D_FEATURES_AND_OPS.md) |
| E | 38–40 Strengths, debt, future + finals | [`PART_E_DEFENSE_FINALE.md`](PART_E_DEFENSE_FINALE.md) |

**Primary product boot paths (memorize)**

```text
Desktop:  PYTHONPATH=desktop python desktop/app.py
Backend:  PYTHONPATH=backend uvicorn app.main:app --host 127.0.0.1 --port 8000
Ollama:   docker compose up -d ollama   # only service in docker-compose.yml
```

**Not the desktop product entry:** `desktop/app/main.py` (stub — `QApplication.exec()` only).  
**Parallel web client present in repo:** `frontend/` (React/Vite) — not started by `desktop/app.py`.
