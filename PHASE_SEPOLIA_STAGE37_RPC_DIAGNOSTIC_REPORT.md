# PHASE_SEPOLIA_STAGE37 — Temporary Read-Only Sepolia RPC Diagnostic Report

**Stage:** 37 — Temporary read-only Sepolia RPC diagnostic endpoint  
**Mode:** STAGING-ONLY, minimal code change. No transactions, deployments, database writes, IPFS operations, or production changes.  
**Staging URL:** `https://pharmatrack-staging.onrender.com`  
**Expected chain ID:** 11155111 (Sepolia)  
**Date:** 2026-12-02  
**Status:** IMPLEMENTED AND TESTED — not deployed

---

## 1. Changes Made

### 1.1 Modified file

`backend/routes/chain_operations.py` — Added `GET /api/chain/rpc-status` endpoint at line 166.

### 1.2 New file

`backend/tests/test_rpc_status_stage37.py` — Focused tests for the new endpoint.

### 1.3 Endpoint specification

| Item | Value |
|------|-------|
| Method | `GET` |
| Path | `/api/chain/rpc-status` |
| Router prefix | `/api/chain` (mounted under `/api` in `main.py`) |
| Full URL | `https://pharmatrack-staging.onrender.com/api/chain/rpc-status` |
| Authentication | `get_current_user` (requires valid JWT) |
| Function called | `connect_to_sepolia()` (`backend/blockchain/blockchain.py:126`) |
| Chain ID validation | `w3.eth.chain_id == SEPOLIA_CHAIN_ID` (11155111) |

### 1.4 Response (success, HTTP 200)

```json
{
  "connected": true,
  "chain_id": 11155111,
  "network": "sepolia"
}
```

### 1.5 Response (failure, HTTP 503)

```json
{
  "detail": "Blockchain RPC is unavailable."
}
```

---

## 2. Safety Properties

| Requirement | Implementation |
|-------------|---------------|
| Read-only only | Calls `connect_to_sepolia()` which performs `w3.is_connected()` and `w3.eth.chain_id` — no state-changing RPC methods |
| No transactions | No `eth_sendTransaction`, `eth_sign`, or similar |
| No deployment | No contract deployment code paths invoked |
| No database writes | No DB session used in this endpoint |
| No IPFS operations | Not involved |
| No production changes | Staging-only endpoint; code change is additive (new route only) |
| No secret exposure | RPC URL never returned or logged; `redact_rpc_url()` used internally by `connect_to_sepolia()`; exception details suppressed |
| Authenticated | `get_current_user` dependency — not publicly accessible |
| No broad exception leak | All exceptions caught and mapped to generic HTTP 503 with `detail="Blockchain RPC is unavailable."` |
| Chain ID verified | Explicit check `chain_id != SEPOLIA_CHAIN_ID` returns 503; `connect_to_sepolia()` also validates internally |

---

## 3. Test Results

### 3.1 Focused tests (`backend/tests/test_rpc_status_stage37.py`)

| Test | Scenario | Result |
|------|----------|--------|
| `test_rpc_status_success` | Mocked `connect_to_sepolia` returns chain ID 11155111 | PASSED |
| `test_rpc_status_wrong_chain_503` | Mocked `connect_to_sepolia` returns chain ID 1337 | PASSED (HTTP 503) |
| `test_rpc_status_connection_failure_503` | Mocked `connect_to_sepolia` raises `ConnectionError` | PASSED (HTTP 503) |
| `test_rpc_status_requires_auth` | No `current_user` override — request without auth | PASSED (HTTP 401/403) |

### 3.2 Full backend test suite

| Metric | Value |
|--------|-------|
| Tests collected | 345 |
| Tests passed | 345 |
| Tests failed | 0 |
| Duration | ~57 seconds |

### 3.3 Frontend build

| Command | Result |
|---------|--------|
| `npm run build` (Vite + esbuild) | SUCCESS — built in ~28 seconds |

---

## 4. Code Review Summary

### 4.1 Endpoint implementation (`chain_operations.py:166-196`)

```python
@router.get("/rpc-status")
def rpc_status(
    current_user: User = Depends(get_current_user),
):
    from ..blockchain.blockchain import connect_to_sepolia

    try:
        w3 = connect_to_sepolia()
        chain_id = int(w3.eth.chain_id)
        if chain_id != SEPOLIA_CHAIN_ID:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Blockchain RPC is unavailable.",
            )
        return {
            "connected": True,
            "chain_id": chain_id,
            "network": "sepolia",
        }
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Blockchain RPC is unavailable.",
        )
```

Key design decisions:
- **Defense-in-depth chain ID check**: `connect_to_sepolia()` already validates chain ID internally, but the endpoint re-checks after receiving the `w3` instance to ensure correctness even if the underlying function is changed in the future.
- **Exception suppression**: All exceptions (including `ValueError` from chain mismatch, `ConnectionError` from unreachable RPC, `RuntimeError` from missing config) are mapped to the same generic HTTP 503 message. No exception contents, stack traces, or RPC URL details leak to the client.
- **`HTTPException` re-raise**: The explicit `chain_id != SEPOLIA_CHAIN_ID` check raises `HTTPException` which is caught and re-raised unchanged, ensuring consistent 503 responses.
- **No `db` dependency**: The endpoint does not declare `db: Session = Depends(get_db)`, so no database session is created or used — confirming zero database side effects.

### 4.2 Authentication

The endpoint uses `get_current_user` (same dependency as all other `/chain` endpoints). Without a valid Bearer JWT, FastAPI returns 401/403 before the endpoint logic executes. Confirmed by `test_rpc_status_requires_auth`.

### 4.3 No production behavior changes

- The change is purely additive — a new route on the existing `chain_operations_router`.
- No existing route, model, or service was modified.
- No environment variables, config, or deployment scripts were changed.
- The endpoint is not registered under any production-specific conditional; it exists in code but only becomes active when deployed to staging (and only when called with valid auth).

---

## 5. How to Use (Staging Only)

Once deployed to staging, an authenticated operator can call:

```
GET https://pharmatrack-staging.onrender.com/api/chain/rpc-status
Authorization: Bearer <staging-jwt-token>
```

Expected successful response:
```json
{"connected": true, "chain_id": 11155111, "network": "sepolia"}
```

Expected failure response (RPC unreachable, wrong chain, or misconfigured):
```json
{"detail": "Blockchain RPC is unavailable."}
```

---

## 6. Files Changed

| File | Action | Description |
|------|--------|-------------|
| `backend/routes/chain_operations.py` | Modified | Added `GET /api/chain/rpc-status` endpoint |
| `backend/tests/test_rpc_status_stage37.py` | Created | 4 focused tests (success, wrong chain, connection failure, auth required) |

---

## 7. Final Status

**IMPLEMENTED AND TESTED** — The `GET /api/chain/rpc-status` endpoint has been added, tested, and verified:

- All 4 focused tests pass.
- All 345 backend tests pass (no regressions).
- Frontend build succeeds.
- No commits, pushes, or deployments performed.
- Endpoint is ready for staging deployment but has not been deployed.

**BLOCKED** — Not yet deployed to staging. Deployment to Render staging is required to perform the live RPC connectivity test against the actual `BLOCKCHAIN_RPC_URL` (Alchemy Sepolia) configured in the Render environment.
