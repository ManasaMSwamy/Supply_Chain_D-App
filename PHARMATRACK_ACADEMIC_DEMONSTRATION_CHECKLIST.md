# PHARMATRACK – ACADEMIC DEMONSTRATION CHECKLIST (Phase 14)

> **Important disclosures (state at start of demo):**
> - Active spoilage model: **Decision Tree v1.0.0-proto (EXPERIMENTAL)**, trained on synthetic rule-derived data. **Not clinically/commercially validated; no real-world pharmaceutical spoilage accuracy claimed.**
> - Real-world validation status: **NO_REAL_VERIFIED_DATA** (no independently verified pharmaceutical QC-labelled dataset available).
> - Predictions indicate **risk/environmental excursion signals only**, **not confirmed pharmaceutical spoilage**. No automatic batch UNSAFE marking, disposal/recall, or blockchain transactions are triggered by ML predictions.
> - Distinguish **live functionality**, **simulated/test functionality**, and **unavailable external services** during the demonstration.

## Pre-demo environment checks
- [ ] **Backend dependencies/config:** `.env` configured (DB, JWT, optional GANACHE_RPC/CONTRACT_ADDRESS/CHAIN_ID, IPFS_API_URL, IoT/bridge vars). Do not expose secrets.
- [ ] **Frontend build:** `dist/` present with assets (verified). Dev/build commands per repo (`npm run dev` / `npm run build`).
- [ ] **Services (mark availability live):** MySQL/DB reachable? Ganache reachable? IPFS daemon reachable? Arduino+DHT11 connected? If unavailable, state graceful-degradation behavior (do not claim success).

## Demonstration sequence

### 1. Application startup
- [ ] Start backend (FastAPI, e.g. project-documented uvicorn/server command) and confirm `/api/health` returns OK. *(Live)*
- [ ] Start frontend (`npm run dev` or serve built `dist/` with `npm start` per root scripts) and open app URL. *(Live)*
- [ ] Note: browser E2E automation was **NOT TESTED** in Phase 14 QA; perform a manual sanity check of console/network during demo.

### 2. User login
- [ ] Load login view; authenticate with a valid role account. *(Live, if DB/users available)*
- [ ] Show invalid-credential rejection and logout/protected-route behavior. *(Live)*
- [ ] If test accounts/DB state unavailable, demonstrate via configured environment and state limitation. *(Simulated/unavailable as applicable)*

### 3. Manufacturer dashboard
- [ ] Navigate to Manufacturer dashboard; show medicine/batch information panels. *(Live)*
- [ ] Open spoilage prediction section; show prediction card and **experimental disclosure** (“EXPERIMENTAL… NOT CONFIRMED MEDICINE SPOILAGE”). *(Live)*
- [ ] Demonstrate loading/error/NO_DATA/INSUFFICIENT_DATA handling if triggerable. *(Live or explain simulated cases)*

### 4. Distributor dashboard
- [ ] Navigate to Distributor dashboard; show assigned batch information. *(Live)*
- [ ] Show spoilage prediction section and disclosure. *(Live)*
- [ ] Demonstrate/describe batch-level authorization (unauthorized batch access rejected). *(Live where possible; otherwise describe enforced RBAC/batch checks)*

### 5. Pharmacy dashboard
- [ ] Navigate to Pharmacy dashboard; show batch information. *(Live)*
- [ ] Show spoilage prediction section; demonstrate missing telemetry handled safely (INSUFFICIENT_DATA/NO_DATA). *(Live or simulated scenario)*

### 6. Hospital dashboard
- [ ] Navigate to Hospital dashboard; show batch information. *(Live)*
- [ ] Show spoilage prediction section and experimental warning visible. *(Live)*

### 7. Medicine and batch information
- [ ] Display medicine metadata and batch details for an authorized batch. *(Live)*
- [ ] Confirm no production records are modified during demo.

### 8. Telemetry monitoring
- [ ] Show telemetry readings/API-backed views for a batch/device. *(Live if telemetry exists)*
- [ ] If Arduino UNO + DHT11 hardware available: demonstrate live bridge ingestion; if not, state **unavailable hardware** (do not invent readings). *(Live hardware or unavailable)*
- [ ] Show validation/handling for missing or invalid readings. *(Live or simulated/test case)*

### 9. Spoilage prediction
- [ ] Request batch spoilage prediction for an authorized batch with telemetry (valid case). *(Live)*
- [ ] Show NO_DATA/INSUFFICIENT_DATA response when telemetry insufficient. *(Live or simulated)*
- [ ] Show prediction error/invalid-input handling behavior. *(Simulated/test or described)*

### 10. Explainable AI output
- [ ] Display explanation/contributing factors returned with prediction (where available). *(Live)*
- [ ] Reiterate: risk indicator only, experimental, not confirmed spoilage.

### 11. Blockchain verification
- [ ] Show configured network/contract context and any existing read/verification views. *(Live if Ganache + contract configured/reachable)*
- [ ] If Ganache/contract unavailable: demonstrate reported status and graceful degradation (**do not claim connectivity/writes**). *(Unavailable/graceful)*
- [ ] State: no Ganache reset, no redeploy, no chain record changes during demo.

### 12. IPFS certificate status
- [ ] Show certificate/CID status or retrieval for existing records where available. *(Live if IPFS reachable and records exist)*
- [ ] If daemon unavailable: show correct UNAVAILABLE/graceful status (**no false claim of storage**). *(Unavailable/graceful)*
- [ ] No IPFS records altered.

### 13. IoT integration
- [ ] Describe/verify Arduino UNO + DHT11 bridge compatibility and telemetry pipeline. *(Live with hardware if available; otherwise documented/unavailable)*
- [ ] Confirm device identity/timestamp/reading validation behavior.

### 14. Dataset acquisition and provenance framework
- [ ] Show acquisition/provenance/QC-labeling/audit modules and governance checks (SourceRegistry/ProvenanceTracker, quality audit). *(Live code/framework walkthrough)*
- [ ] State dataset status: **NO_REAL_VERIFIED_DATA**; empty/no-verified datasets preserved; no fabricated QC labels/sources/records.

### 15. Model limitations and experimental disclosure
- [ ] Show model info: v1.0.0-proto, EXPERIMENTAL, synthetic-trained, checksum integrity. *(Live)*
- [ ] Reiterate: no real-world validation, no clinical/commercial validation, no auto-UNSAFE/disposal/recall/blockchain actions from ML. Production deployment **BLOCKED**.

## Post-demo integrity reminders
- [ ] Confirm no model retraining/promotion, no registry history changes, no DB/blockchain/IPFS mutations performed for convenience.
- [ ] Summarize readiness: **Academic demonstration ready (with disclosures)**; **Controlled testing** subject to governance/real-world validation requirements; **Production deployment BLOCKED**.

## Status legend for demo notes
- **Live:** running service/feature demonstrated in current environment.
- **Simulated/Test:** behavior shown via controlled/test scenario or fixture (clearly labeled).
- **Unavailable:** external dependency/hardware/service not present; graceful handling shown or limitation stated.
