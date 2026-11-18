# Deployment requirements and gaps

The existing beta package is documented in [deploy/README.md](../deploy/README.md). That guide and its explicit release/restore gates take precedence over older root deployment design notes. This cleanup neither deploys services nor authorizes release.

Root `docker-compose.yml` is a development PostgreSQL + Ollama configuration. It publishes service ports and uses a known development database password. It does not launch FastAPI or provide a hardened production network. Changing that password alone does not rotate accounts inside an existing volume; coordinate rotation explicitly and never reset volumes to apply it.

## Existing beta package

`deploy/compose.beta.yml` defines a single backend replica, PostgreSQL 16, Caddy HTTPS, private upload persistence and shared-knowledge storage. `backend/Dockerfile` requires an approved immutable Python image digest, installs the pinned beta runtime set and runs as a non-root account. Root `.dockerignore` uses an allowlist to keep private data, environments, QA evidence, Git and client dependencies out of the build context.

The template contains placeholders, not approved image digests or credentials. Provision an actual domain/TLS, reviewed image digests, protected secret files, database credentials, signing secret and a private approved Ollama endpoint. Do not expose model ports publicly. Remote providers require an explicit privacy/data-handling decision. Do not put credentials in public mobile/web environment variables.

## Persistent data and migrations

Back up databases, uploads, file inventory and deletion/lifecycle metadata together using an approved protected backup process. Preserve the existing migration history. Beta bootstrap expects revision 0013; migrations run explicitly, not on normal serving startup. Restore mode currently refuses startup because the durable off-host deletion journal/reconciler is missing. Never bypass this guard.

SQLite, PostgreSQL and SQL Server helpers exist, but a passing SQLite suite does not establish production PostgreSQL/SQL Server migration parity. Run dedicated acceptance tests on isolated databases before selecting a production backend. Never run migration utilities against real data merely to validate the repository.

## Remaining release gates

- Durable off-host account deletion journal and restore reconciliation are missing; release and restore remain blocked in the existing deployment guide.
- Real isolated PostgreSQL acceptance, historical erasure/inventory reconciliation and approved backup/restore tests are outstanding.
- Linux image build and exact wheel/image availability need verification; Compose syntax alone is insufficient.
- HTTPS/native-device journeys, model readiness, capacity, queue durability, resource budgets and single-process operating assumptions need acceptance testing.
- Replace development credentials and verify production auth, CORS, private upload handling and secret delivery on actual infrastructure.
- Review dependency security/support and lock/manifest discrepancies. No vulnerability clearance is claimed by cleanup.
- Clear publication privacy/history blockers and select licensing terms before distribution.

Validation does not pull models, build images, start containers or contact paid services. [Validation results](maintenance/validation.md) distinguish executed static/offline checks from blocked live checks.
