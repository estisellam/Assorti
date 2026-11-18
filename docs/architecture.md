# Current architecture

The cleanup preserves the existing monorepo boundaries. No application was moved or merged, and no styling engine was replaced. This guide describes code present in the audited working tree, including pre-existing uncommitted changes.

```text
Assorti/
├── backend/
│   ├── app/{api,ai,config,core,cqrs,events,models,schemas,repositories,services,storage,database,utils}/
│   ├── alembic/versions/
│   └── scripts/
├── mobile/                 React Native / Expo client
├── frontend/               React / Vite client
├── desktop/                PySide6 client
├── tests/                  shared regression and QA suites
├── scripts/                CLI tools, measurements, offline validation
├── deploy/                 existing beta deployment package
├── docs/                    architecture and user-facing guides
├── assets/                 source UI assets (review rights before publishing)
├── database/               private runtime data, ignored
├── uploads/                private media, ignored
├── docker-compose.yml      local PostgreSQL + Ollama
└── .github/workflows/       existing Python CI
```

`backend/database/` is also a private runtime location. Ignore rules do not retroactively remove any tracked data. Backend imports remain `app.*` with `backend` on `PYTHONPATH`; desktop uses its existing `core`, `modules` and `shared` roots. Root design documents and topic directories remain in place.

## Request and persistence flow

Clients call FastAPI, primarily under `/api/v1`, with JWT authentication. `app/main.py` includes auth, categories, clothing, outfits, recommendations, analytics, calendar and conversation routers, plus owner-authenticated upload routes. API dependencies construct CQRS dispatchers and services; handlers delegate to services/repositories backed by request-scoped SQLAlchemy sessions. Existing event store and projections support domain history. Not every subsystem should be described as event sourced.

Database dialect utilities cover PostgreSQL, SQLite and SQL Server/Azure SQL. Alembic has a single revision chain through 0013 at audit time. Static graph validation is distinct from applying migrations or proving cross-dialect compatibility. Local relative SQLite paths resolve beneath `backend/`, because `app/database/database.py` defines that project root; settings `.env` and uploads use the repository root. These differing path contracts are retained and documented.

Clothing and avatars live under repository `uploads/`, with ownership checks in the API and a stored-file inventory/privacy lifecycle. Existing historical files require separate inventory/erasure review. Do not serve uploads through an unauthenticated static proxy.

## AI and styling flow

Conversation routes orchestrate Adèle through `ai/services/adelle_service.py`, existing intent/request-state logic, wardrobe context/index, prompt/persona selection and response validation. Chat supports streaming/cancellation. Existing recommendation rules/planner and candidate retrieval enforce garment selection constraints before explanation; scoring/fashion-intelligence components rank and explain candidates. Follow-up/refinement state reuses the current pipeline. Similar module names represent multiple responsibilities and are not automatically duplicate implementations.

`ai/providers/factory.py` selects Vision (`none`, `ollama`, `remote`) and fashion reasoning (`deterministic`, `ollama`, `remote`), with an optional deterministic fashion fallback. Ollama gateway and local inference locking remain intact. Vision, chat and embedding model settings are separate. Garment ingestion/analysis and background jobs reuse existing services; the jobs are not a durable distributed queue.

RAG uses embedding/retrieval services and collection filtering. The current local vector-store implementation keeps shared knowledge in JSON and private documents in transactional storage through `PrivateRagStore`. Legacy mixed/private JSON snapshots are not safe publication assets merely because the implementation has changed. Cache/account-lifecycle guards and file inventory exist, but restore-safe off-host deletion reconciliation remains an acknowledged deployment gap.

## MCP and deployment boundaries

No MCP server, registration, dependency or launch entry point was found. If added later, it should wrap existing authenticated services and styling logic rather than duplicate rules. That is a future design constraint, not implemented functionality.

Root Compose manages local PostgreSQL/Ollama volumes. `deploy/compose.beta.yml`, Caddy, backend Dockerfile and bootstrap form a separate single-process beta package. Its operational gates remain in [deploy/README.md](../deploy/README.md); a valid Compose document is not production readiness.

The independent mobile, web and desktop clients retain their API layers and manifests. Alternate desktop trees and paired mobile JS/TS files are preserved pending runtime-reference review; no abstraction or new directory hierarchy was introduced to hide that uncertainty.
