# Beta deployment package — not a release authorization

This package targets **one backend process/replica**, PostgreSQL **16**, Caddy HTTPS and private persistent local uploads. It keeps existing Ollama providers, lock timeout, APIs and storage paths. No services were started while preparing it.

**Release and restore remain BLOCKED.** A durable off-host account-deletion journal and restore reconciler do not exist. Historical erasure, real PostgreSQL execution, Linux image builds, HTTPS/native-iPhone checks and actual AI readiness remain separate gates.

## Inputs and secrets

Copy `deploy/beta.env.example` to the ignored `deploy/beta.env` only during an approved release preparation. Set:

- `BETA_RELEASE`: immutable source revision; never reuse this tag for different content.
- `BETA_DOMAIN`, `BETA_ACME_EMAIL`: actual domain/contact. DNS and ports 80/443 are prerequisites.
- `BETA_PYTHON_IMAGE`: approved official **Python 3.12 slim/bookworm**, including an actual verified sha256 digest.
- `BETA_POSTGRES_IMAGE`: approved official **postgres:16** digest; `BETA_CADDY_IMAGE`: approved **caddy:2** digest.
- `BETA_SECRETS_DIR`: absolute path to a dedicated root-owned directory, mode 0700.
- `BETA_OLLAMA_BASE_URL`: approved private/VPN Ollama endpoint. No public 11434 or credentials embedded in URLs. The current application still warms up the existing chat model on startup; starting it is not an inference-free check.
- `BETA_RESTORE_MODE`: 0 for ordinary operation; **1 for restored data, which refuses startup** until the missing journal mechanism is implemented. Never reset this to bypass a failed restore check.

Secret files, each distinct and at least 32 random characters:

- `postgres_admin_password`: initializes PostgreSQL's bootstrap administrator; mounted only into PostgreSQL.
- `app_db_password`: the non-superuser `assorti` database role; mounted only into backend and PostgreSQL initialization.
- `jwt_secret`: mounted only into backend.

Do not put their contents in Compose/environment templates, CLI arguments, logs or Git. On Linux Compose bind-backed secret files must be readable by their container users. One workable arrangement is a root-owned **0700 parent directory** and **0444 individual files**: host users cannot traverse the parent, while only explicitly mounted container services receive each file. Verify permissions on the actual host; local Compose secrets are not an encrypted secret manager. For tighter controls use reviewed group ownership/secret delivery. No secrets were generated or installed by this task.

The init script creates the application role/database only on a NEW empty PostgreSQL volume. Existing-volume credentials are not rotated by editing these files. Do not reuse an existing development database volume.

## Build and static validation

Commands below are documentation for separately approved execution, **not commands executed during Task 10** unless marked offline.

From repository root, with the nonsecret environment exported:

```sh
set -a
. ./deploy/beta.env
set +a
python -m deploy.validate

docker compose --env-file deploy/beta.env -f deploy/compose.beta.yml config --quiet
docker compose --env-file deploy/beta.env -f deploy/compose.beta.yml build backend
```

Do not print `docker compose config` output into reports. The test-only offline renderer `tests/deployment/validate_compose.py` uses fake digests and temporary synthetic secrets and invokes **only `config --quiet`**. Passing that check does not prove those images exist, are secure or build successfully.

`backend/requirements.beta.txt` is a complete exactly pinned runtime dependency selection, excluding desktop, ODBC and development tooling. Docker installs binary wheels only with dependency resolution disabled, then runs `pip check`. Versions were extracted from the existing verified environment; Linux-specific greenlet is explicitly pinned. Linux/Python 3.12 wheel availability and image construction were not tested. A successful build is mandatory before release. This is pinned dependency selection, **not a claim of byte-identical builds or hash-verified Python wheel supply chains**; artifact hashes/mirroring remain hardening work.

`.dockerignore` denies context by default, allowing only backend code/migrations/runtime requirements and bootstrap code. It excludes real uploads/databases, .env files, secrets, .git, QA evidence and desktop/mobile dependencies. The image runs as UID/GID 10001 with a read-only root and writable uploads/shared-knowledge volumes plus bounded tmpfs.

## Storage, networking and runtime

- PostgreSQL data: named `postgres_data` volume.
- Private uploads: named `uploads` mounted at `/opt/assorti/uploads`, matching existing `PROJECT_ROOT` paths.
- Shared fashion JSON: named `shared_knowledge` at `/opt/assorti/database`. Never import a mixed/private historical RAG snapshot; private RAG stays in PostgreSQL.
- TLS state: `caddy_data` / `caddy_config` volumes.
- PostgreSQL is attached only to an internal network and has **no published port**. The app role owns the app DB but cannot create roles/databases and is not a superuser.
- Backend has no published port. Caddy mounts **no uploads volume** and forwards **all** paths, including `/uploads/`, to FastAPI. No static-file bypass or proxy cache exists.
- Exactly one worker is fixed in bootstrap. `scale: 1`, `deploy.replicas: 1` and a fixed backend container name prevent accidental Compose scaling/overlapping replicas. Do not run another API outside this package against the same deployment.
- Forwarded headers are trusted inside the private service network; expose only Caddy. Do not publish backend port 8000 separately.
- Limits: API 1536 MiB / 1.5 CPU, PostgreSQL 1024 MiB / 1 CPU, Caddy 128 MiB. These are starting limits, not load-tested guarantees. Docker log rotation is configured. No Caddy access logger is enabled, and API logs must still be reviewed for sensitive locators.
- Existing in-process analysis jobs are not durable. Single-worker lock/cancellation behavior is preserved, not made distributed. API health checks test DB reachability, **not** Vision/chat readiness or schema correctness.

## Migration/release sequence

Only after release blockers are addressed and deployment approval exists:

Keep deployment credentials outside version control and provide them through the documented environment configuration.
2. Use fresh beta volumes. Keep historical development data outside all mounts and outside the service account's access.
3. For an upgrade, stop/drain the existing API and jobs first. No mixed-version/rolling overlap.
4. Start PostgreSQL, wait for health, and run exactly one explicit migration container:

```sh
docker compose --env-file deploy/beta.env -f deploy/compose.beta.yml up -d postgres
docker compose --env-file deploy/beta.env -f deploy/compose.beta.yml run --rm --no-deps backend migrate
```

The migration command explicitly upgrades through **0013**. It does not run on ordinary API startup. The serving bootstrap checks revision 0013 and the lifecycle/private-RAG/inventory tables before launching Uvicorn; stale or missing schema refuses startup. Migration 0012 seeds lifecycle state for current users; 0013 creates the file ledger without historical backfill. No migration was executed against an existing database during this task.

5. Inspect the migration revision and verify lifecycle/inventory invariants before opening traffic.
6. Start backend/Caddy only with separate authorization for existing Ollama warmup/network behavior, then verify HTTPS and synthetic flows.

```sh
docker compose --env-file deploy/beta.env -f deploy/compose.beta.yml up -d backend caddy
```

Do not use `down -v`, prune, volume removal or reset as rollback. 0012/0013 deliberately refuse destructive downgrade: preserve tombstones and pending inventory. If release fails, keep traffic closed and perform reviewed forward recovery. Old code can bypass file states and resurrect private data.

## PostgreSQL acceptance (no Docker dependency in harness)

No PostgreSQL server or client was installed/started by this task. Tests default to **BLOCKED/skipped**, never to the application database. Before opting in, an operator must provision an **isolated disposable local PostgreSQL 16 instance**, with:

- control database named exactly `assorti_qa_control`;
- dedicated login `assorti_qa_admin`, permitted to create/drop only acceptance databases operationally;
- an explicitly approved loopback address/port, never a production tunnel.

The admin capability can create databases: do not grant it access to a real server. Store its DSN securely in the test process environment rather than a command line/history:

- `ASSORTI_ALLOW_SYNTHETIC_PG=1`
- `ASSORTI_QA_POSTGRES_ADMIN_URL=postgresql+psycopg2://assorti_qa_admin:<secret>@127.0.0.1:<isolated-port>/assorti_qa_control`

The guard rejects other database names, roles, remote hosts, driver-query overrides and non-PostgreSQL URLs. It does not inspect/trust the application `DATABASE_URL`. Tests create UUID-named `assorti_qa_*` databases, apply actual migrations through 0013, and drop **only database names created by that fixture**, with bounded connections/subprocesses. A process/host crash may require reviewed cleanup of the recorded synthetic names; never sweep by prefix on an unknown server.

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=backend:desktop:. .venv/bin/python \
  tests/qa/run_erasure_regressions.py tests/deployment -rs --show-capture=no
```

Coverage prepared: migrations 0012/0013 and seeding, ownership/account deletion, file crashes/recovery, independent-process stale RAG, both write/delete orderings for RAG and files, synthetic dump/restore. The dump case also requires compatible PostgreSQL `pg_dump`/`pg_restore` executables; neither is supplied by this runtime image or installed by this task. Daemon-free SQL compilation of 0012/0013 is separate from real execution.

## Backup/recovery status — fail closed, not a fake guarantee

**No production backup scheduler, encrypted off-host store, deletion journal or restore reconciler is implemented here.** Test-only snapshot helpers operate on small synthetic SQLite/file trees beneath temporary roots; they are not production backup tools. Optional PostgreSQL dump/restore tests operate only on fixture-created databases.

The deterministic synthetic test takes a DB/image snapshot, deletes the account, and restores the old snapshot into a separate temporary location. The raw restore makes the old account and inventory available again: this is a reproduced **blocker**. `deploy.restore_guard.require_restore_authority()` always refuses activation with `durable_deletion_journal_unavailable`. `BETA_RESTORE_MODE=1` invokes this before secrets/app import and starts no backend. No unsigned JSON list or operator flag is accepted as authoritative newer deletion evidence.

This guard cannot automatically detect someone silently replacing a live volume while leaving restore mode disabled. Running restored data as ordinary data would bypass the operational gate; it is prohibited, and **restore-safe account erasure is not claimed**. The complete restore acceptance case is explicitly BLOCKED, not reported green because a mock journal was supplied.

Required future procedure, still unavailable:

1. Obtain consistent database/file backups in a maintenance window, encrypt off-host, verify checksums/expiry, and test restoration.
2. Retain authoritative newer deletion intents off-host before acknowledging erasure completion. Failure leaves the account fenced and retryable.
3. Restore offline; apply newer erasure evidence; reconcile private DB/RAG/files/inventory; verify no deleted account can authenticate or obtain media; only then open traffic.
4. Preserve tombstones across backup expiration and rollback. Define and approve actual log/backup/inventory retention.

Until this exists, do not activate restored backups or onboard real beta users based on these tests.

## Release criteria and remaining limitations

- [ ] Linux image build, dependency/wheel check, artifact/security review and verified digests.
- [ ] Actual PostgreSQL 16 acceptance suite, including concurrency/independent processes.
- [ ] Caddy native configuration validation and deployed HTTPS/SSE/media checks.
- [ ] Durable deletion journal + restore reconciler and real restore acceptance.
- [ ] Historical data isolation, ownership/retention approval; historical acceptance remains failed.
- [ ] Credentials, least privilege, host firewall, disk/backup-age/reconciliation monitoring.
- [ ] AI readiness, request/budget quotas, invite control and privacy disclosures.
- [ ] Physical iPhone/TestFlight acceptance; no device testing is claimed here.

This package does not introduce cloud AI, change topology, solve historical erasure, revoke already-delivered bytes or claim beta readiness. Release remains BLOCKED until these gates are satisfied.
