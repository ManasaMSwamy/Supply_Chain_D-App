# PHASE_SEPOLIA_STAGE27 — TiDB TLS Connection Configuration Report

**Stage:** 27 — TiDB TLS Connection Configuration and Staging Verification
**Date:** 2026-12-02
**Scope:** Backend database engine configuration only. No production settings, records, migrations, commits, pushes, deploys, or blockchain transactions were performed.

---

## 1. Root Cause

Render staging's TiDB (MySQL-compatible) server rejects connections that do not
use TLS:

```
pymysql.err.OperationalError (1105): Connections using insecure transport are prohibited.
```

The previous engine configuration in `backend/database/database.py` built the
MySQL engine with **no TLS arguments**:

```python
engine = create_engine(DATABASE_URL, pool_pre_ping=True, pool_recycle=3600)
```

Because no `ssl_*` arguments were supplied, PyMySQL opened a plaintext
connection, which TiDB's `require_secure_transport` setting refuses. The
`TIDB_CA_PATH` secret already present in the staging environment was never
read, so the CA certificate could not be used to establish a verified TLS
session.

A secondary latent issue: `DATABASE_URL` was taken verbatim from the
environment. If the value were stored wrapped in literal quotes (a common
`.env`/dashboard mistake), the URL scheme/host would be corrupted and TLS/host
parsing would fail. Quote stripping was added defensively.

---

## 2. Files Changed

| File | Change |
|------|--------|
| `backend/database/database.py` | Refactored engine creation into a testable `create_database_engine(...)` builder; added `_is_staging`, `_resolve_mysql_ssl_connect_args`, and `_redact_database_url` helpers; staging MySQL now connects with verified TLS using the CA at `TIDB_CA_PATH`. |
| `backend/database/config.py` | Defensive stripping of a single pair of surrounding quotes from `DATABASE_URL`. |
| `backend/tests/test_tidb_tls_config_stage27.py` | **New** — 13 tests covering all six required scenarios (no real DB connections). |
| `PHASE_SEPOLIA_STAGE27_TIDB_TLS_CONFIGURATION_REPORT.md` | **New** — this report. |

No other files were modified by this stage. (Pre-existing, unrelated working-tree
changes to `backend/tests/test_ipfs_files.py` and `run_phase*.py` were left
untouched.)

---

## 3. TLS Configuration Details

Engine selection logic (`create_database_engine`):

- **SQLite** (`DATABASE_URL` starts with `sqlite`): unchanged — `connect_args={"check_same_thread": False}`. No TLS args.
- **MySQL/TiDB in staging** (`ENVIRONMENT=staging`, case-insensitive): TLS enabled via
  `_resolve_mysql_ssl_connect_args`, producing PyMySQL connect args:
  ```python
  {
      "ssl_ca": "<TIDB_CA_PATH>",   # loaded from file, never embedded in source
      "ssl_verify_cert": True,      # ssl.CERT_REQUIRED — certificate verification ON
      "ssl_verify_identity": True,  # hostname verification ON
  }
  ```
- **MySQL/TiDB otherwise** (production / local dev, `ENVIRONMENT` unset or not `staging`): existing behaviour preserved — **no TLS args injected**, production is never redirected to staging.

Safety properties:

- The CA certificate is **loaded from the configured file path** (`TIDB_CA_PATH`), never embedded in source.
- `ssl_disabled` is **never set** (PyMySQL secure default `ssl_disabled=False` holds).
- Certificate verification (`ssl_verify_cert`) and hostname verification (`ssl_verify_identity`) are always `True` in staging.
- If `TIDB_CA_PATH` is unset, missing, or unreadable in staging, a **sanitized `RuntimeError`** is raised and **no connection is attempted** — there is no silent insecure fallback.
- Startup connection errors are reported with a **redacted** host/db (credentials stripped via `_redact_database_url`).

---

## 4. Test Results

### Focused suite — `backend/tests/test_tidb_tls_config_stage27.py`
```
13 passed
```
Coverage mapping:
1. Staging config includes configured CA path — `test_staging_includes_configured_ca_path`, `test_staging_reads_ca_from_env_when_not_passed`, `test_staging_engine_builds_with_valid_ca`.
2. Missing CA fails safely — `test_missing_ca_file_fails_safely`, `test_unset_ca_path_fails_safely`.
3. No insecure TLS fallback — `test_no_insecure_tls_fallback_possible` (asserts `ssl_disabled is not True`, verification on).
4. SQLite unchanged — `test_sqlite_config_unchanged`.
5. No credential/cert leak in logs — `test_credentials_and_cert_not_in_stdout`, `test_missing_ca_error_does_not_leak_credentials`, `test_redact_database_url_strips_userinfo`.
6. Production not redirected — `test_production_does_not_inject_staging_tls`, `test_unset_environment_does_not_inject_staging_tls`, `test_is_staging_detection`.

### Full backend suite — `python -m pytest backend/tests -q`
```
341 passed, 32 warnings in ~70s
```
(All warnings are pre-existing deprecation warnings, unrelated to this change.)

### Frontend
Not relevant — this stage changed backend files only. No frontend/TypeScript
sources were touched, so frontend tests / `tsc` / `vite build` were not run.

---

## 5. Production Untouched — Confirmation

- No production database settings were modified. The production code path is
  explicitly **unchanged**: when `ENVIRONMENT != staging`, `connect_args` is empty
  and the engine is built exactly as before.
- No production data was read, written, migrated, or altered.
- No migrations were run; no tables created/dropped; no records modified.
- No commits, pushes, deployments, or blockchain transactions were executed.
- Demo Mode and all existing application functionality are preserved (no
  application/route/model code was changed).
- Credentials, certificate contents, JWT secrets, and RPC keys are never printed,
  logged, or committed (verified by tests).

---

## 6. Exact Render Staging Environment Requirements

Set these in the Render **staging** service environment (do **not** change the
production service):

| Variable | Value / Notes |
|----------|---------------|
| `ENVIRONMENT` | `staging` (exact lowercase value `staging`; matching is case-insensitive) |
| `DATABASE_URL` | Staging-specific TiDB URL, e.g. `mysql+pymysql://<user>:<pass>@<staging-host>:4000/<staging-db>` — must be the staging URL, **not** production |
| `TIDB_CA_PATH` | `/etc/secrets/tidb-ca.pem` (path to the mounted secret) |
| Secret file | `/etc/secrets/tidb-ca.pem` must be mounted and readable by the process |

Python is pinned to 3.11.9 (unchanged). No new Python package is required —
`PyMySQL` (already in `backend/requirements.txt`) supports the `ssl_ca`,
`ssl_verify_cert`, and `ssl_verify_identity` connect args used here.

> If `ENVIRONMENT=staging` is set but `TIDB_CA_PATH` is missing/unreadable, the
> backend will fail fast at startup with a sanitized configuration error instead
> of attempting an insecure connection. This is intentional.

---

## 7. Remaining Blockers

- **Live staging verification** requires the actual Render staging environment
  (staging `DATABASE_URL` + mounted `/etc/secrets/tidb-ca.pem`). That live
  connection was **not** performed here (no production/staging network access,
  and staging credentials are not available locally). Once the environment
  variables above are set on Render staging, the `SELECT 1` startup probe will
  confirm the TLS connection succeeds.
- No other blockers identified.