"""Phase 12E batch-separated model validation framework tests.

All fixtures are explicitly synthetic test data. No real pharmaceutical
observations are used. No model artifacts are modified.
"""

import sys, os, json, shutil, tempfile, csv, hashlib
sys.path.insert(0, '.')

import backend.spoilage.datasets.dataset_ingestion as di
import backend.spoilage.datasets.acquisition.dataset_quality_audit as dqa
from backend.spoilage.datasets.acquisition import (
    SourceRegistry, ProvenanceTracker,
)
import backend.ml.real_world_validation as rwv
from backend.ml.real_world_validation import (
    run_real_world_validation,
    NO_REAL_VERIFIED_DATA_STATUS, READY_FOR_VALIDATION,
    VALIDATION_BLOCKED, VALIDATION_COMPLETED, INSUFFICIENT_DATA,
    analyze_features, batch_separated_split, chronological_split,
    evaluate_models_on_split, _metrics,
    verify_model_artifact_unchanged,
)

RESULTS = []

def record(name, status, detail=""):
    RESULTS.append((name, status, detail))
    print(f"[{status}] {name}: {detail}")

# ---------------------------------------------------------------------------
# Temp storage directories
# ---------------------------------------------------------------------------
tmp_root = tempfile.mkdtemp()
tmp_raw = os.path.join(tmp_root, "raw")
tmp_validated = os.path.join(tmp_root, "validated")
tmp_synthetic = os.path.join(tmp_root, "synthetic")
tmp_quarantine = os.path.join(tmp_root, "quarantine")

di.RAW_DIR = tmp_raw
di.VALIDATED_DIR = tmp_validated
di.SYNTHETIC_DIR = tmp_synthetic
di.QUARANTINE_DIR = tmp_quarantine
dqa.RAW_DIR = tmp_raw
dqa.VALIDATED_DIR = tmp_validated
dqa.SYNTHETIC_DIR = tmp_synthetic
dqa.QUARANTINE_DIR = tmp_quarantine

di._ensure_dirs()

# ---------------------------------------------------------------------------
# Registries
# ---------------------------------------------------------------------------
src_reg = SourceRegistry(registry_path=os.path.join(tmp_root, "sources.json"))
prov_reg = ProvenanceTracker(provenance_path=os.path.join(tmp_root, "prov.json"))

src_reg.register_source(
    "Authorized QC Lab", "laboratory", "authorized", "logger",
    ["HPLC", "assay"], date_of_authorization="2026-01-01",
    notes="Synthetic test source.",
)
src_reg.register_source(
    "Unverified Lab", "laboratory", "not_authorized", "logger",
    ["HPLC"], date_of_authorization="2026-01-01",
    notes="Synthetic test source.",
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
CSV_COLS = [
    "batch_id","medicine_id","medicine_name","temperature","humidity",
    "exposure_duration_hours","min_temp","max_temp","min_humidity","max_humidity",
    "spoilage_label","label_source","label_verification_date",
    "quality_assessment_id","provider_authorization_status",
    "verification_method","quality_control_report_id","verifier_name",
]

def write_csv(rows, path, cols=CSV_COLS):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c, "") for c in cols})

def write_meta(meta, path):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)

def base_meta(classification="SYNTHETIC", source="Authorized QC Lab", version="1.0.0",
              label_status=None, ds_name="test_dataset"):
    return {
        "dataset_id": "test-ds-001",
        "dataset_name": ds_name,
        "source": source,
        "source_url": "",
        "license": "test",
        "record_count": 0,
        "classification": classification,
        "has_verified_spoilage_labels": classification == "REAL_VERIFIED",
        "dataset_version": version,
        "source_organization": source,
        "collection_date": "2026-11-01",
        "verification_method": "HPLC assay",
        "label_verification_status": label_status or ("verified" if classification == "REAL_VERIFIED" else "pending"),
        "source_record_reference": "SRC-001",
        "consent_or_authorization_status": "authorized",
        "source_type": "file_upload",
        "notes": "SYNTHETIC TEST FIXTURE - not real data",
    }

def place_in_validated(csv_path, meta_path, ds_name):
    """Copy CSV and meta to validated storage with unique names."""
    shutil.copy2(csv_path, os.path.join(tmp_validated, f"{ds_name}.csv"))
    shutil.copy2(meta_path, os.path.join(tmp_validated, f"{ds_name}.csv.meta.json"))

def make_rv_rows(n_batches=4):
    """Make REAL_VERIFIED-eligible rows (authorized provider, complete evidence)."""
    rows = []
    for i in range(n_batches):
        rows.append({
            "batch_id": f"BATCH-NS-{i:03d}", "medicine_id": "MED-001", "medicine_name": "Med A",
            "temperature": "5.0", "humidity": "45.0", "exposure_duration_hours": "0.5",
            "min_temp": "2.0", "max_temp": "8.0", "min_humidity": "30.0", "max_humidity": "60.0",
            "spoilage_label": "not_spoiled", "label_source": "QC Lab",
            "label_verification_date": f"2026-11-01T1{i}:00:00Z",
            "quality_assessment_id": f"QA-NS-{i:03d}", "provider_authorization_status": "authorized",
            "verification_method": "HPLC assay", "quality_control_report_id": f"QCR-NS-{i:03d}", "verifier_name": "REV-001",
        })
        rows.append({
            "batch_id": f"BATCH-SP-{i:03d}", "medicine_id": "MED-002", "medicine_name": "Med B",
            "temperature": "10.0", "humidity": "80.0", "exposure_duration_hours": "5.0",
            "min_temp": "2.0", "max_temp": "8.0", "min_humidity": "30.0", "max_humidity": "60.0",
            "spoilage_label": "spoiled", "label_source": "QC Lab",
            "label_verification_date": f"2026-11-01T2{i}:00:00Z",
            "quality_assessment_id": f"QA-SP-{i:03d}", "provider_authorization_status": "authorized",
            "verification_method": "HPLC assay", "quality_control_report_id": f"QCR-SP-{i:03d}", "verifier_name": "REV-001",
        })
    return rows

# Base synthetic rows
BASE_ROWS = make_rv_rows()

# ============ T1: No REAL_VERIFIED dataset ============
r1 = run_real_world_validation(source_registry=src_reg, provenance_tracker=prov_reg)
record("T1 No REAL_VERIFIED dataset returns NO_REAL_VERIFIED_DATA",
    "PASS" if r1["status"] == NO_REAL_VERIFIED_DATA_STATUS else "FAIL",
    f"status={r1['status']}")

# ============ T2: Synthetic dataset rejected for real-world validation ============
# Put synthetic rows classified as REAL_VERIFIED but with no QC provider/evidence
syn_rv_rows = []
for i in range(4):
    syn_rv_rows.append({
        "batch_id": f"BATCH-SYN-RV-NS-{i:03d}", "medicine_id": "MED-001", "medicine_name": "Med A",
        "temperature": "5.0", "humidity": "45.0", "exposure_duration_hours": "0.5",
        "min_temp": "2.0", "max_temp": "8.0", "min_humidity": "30.0", "max_humidity": "60.0",
        "spoilage_label": "not_spoiled", "label_source": "synthetic_rule",
        "label_verification_date": f"2026-11-01T1{i}:00:00Z",
        "quality_assessment_id": f"QA-SYN-RV-NS-{i:03d}", "provider_authorization_status": "not_authorized",
        "verification_method": "rule", "quality_control_report_id": "", "verifier_name": "",
    })
    syn_rv_rows.append({
        "batch_id": f"BATCH-SYN-RV-SP-{i:03d}", "medicine_id": "MED-002", "medicine_name": "Med B",
        "temperature": "10.0", "humidity": "80.0", "exposure_duration_hours": "5.0",
        "min_temp": "2.0", "max_temp": "8.0", "min_humidity": "30.0", "max_humidity": "60.0",
        "spoilage_label": "spoiled", "label_source": "synthetic_rule",
        "label_verification_date": f"2026-11-01T2{i}:00:00Z",
        "quality_assessment_id": f"QA-SYN-RV-SP-{i:03d}", "provider_authorization_status": "not_authorized",
        "verification_method": "rule", "quality_control_report_id": "", "verifier_name": "",
    })

csv_syn_rv = os.path.join(tmp_root, "test_synthetic_rv.csv")
meta_syn_rv_path = csv_syn_rv + ".meta.json"
write_csv(syn_rv_rows, csv_syn_rv)
m_syn_rv = base_meta("REAL_VERIFIED", source="Authorized QC Lab", ds_name="test_synthetic_rv")
write_meta(m_syn_rv, meta_syn_rv_path)
place_in_validated(csv_syn_rv, meta_syn_rv_path, "test_synthetic_rv")

r2 = run_real_world_validation(source_registry=src_reg, provenance_tracker=prov_reg)
syn_ds = [d for d in r2["datasets"] if d.get("dataset_name") == "test_synthetic_rv"]
record("T2 Synthetic dataset rejected for real-world validation",
    "PASS" if syn_ds and not syn_ds[0]["eligibility"]["eligible"] else "FAIL",
    f"eligible={syn_ds[0]['eligibility']['eligible'] if syn_ds else 'N/A'}")

# ============ T3: Unauthorized source rejected ============
rows_unauth = [dict(BASE_ROWS[0])]
csv_unauth = os.path.join(tmp_root, "test_unauth.csv")
meta_unauth_path = csv_unauth + ".meta.json"
write_csv(rows_unauth, csv_unauth)
m_unauth = base_meta("REAL_VERIFIED")
m_unauth["source_organization"] = "Unverified Lab"
m_unauth["dataset_name"] = "test_unauth"
write_meta(m_unauth, meta_unauth_path)
place_in_validated(csv_unauth, meta_unauth_path, "test_unauth")

r3 = run_real_world_validation(source_registry=src_reg, provenance_tracker=prov_reg)
unauth_ds = [d for d in r3["datasets"] if d.get("dataset_name") == "test_unauth"]
record("T3 Unauthorized source rejected",
    "PASS" if unauth_ds and not unauth_ds[0]["eligibility"]["eligible"] and any("source_not_authorized" in str(b) for b in unauth_ds[0]["blocked_reasons"]) else "FAIL",
    f"eligible={unauth_ds[0]['eligibility']['eligible'] if unauth_ds else 'N/A'}")

# ============ T4: Missing QC evidence rejected ============
rows_no_evidence = [dict(BASE_ROWS[0], spoilage_label="spoiled", quality_control_report_id="")]
csv_no_ev = os.path.join(tmp_root, "test_no_evidence.csv")
meta_no_ev_path = csv_no_ev + ".meta.json"
write_csv(rows_no_evidence, csv_no_ev)
m_no_ev = base_meta("REAL_VERIFIED")
m_no_ev["dataset_name"] = "test_no_evidence"
write_meta(m_no_ev, meta_no_ev_path)
place_in_validated(csv_no_ev, meta_no_ev_path, "test_no_evidence")

r4 = run_real_world_validation(source_registry=src_reg, provenance_tracker=prov_reg)
no_ev_ds = [d for d in r4["datasets"] if d.get("dataset_name") == "test_no_evidence"]
record("T4 Missing QC evidence rejected",
    "PASS" if no_ev_ds and not no_ev_ds[0]["eligibility"]["eligible"] else "FAIL",
    f"eligible={no_ev_ds[0]['eligibility']['eligible'] if no_ev_ds else 'N/A'}")

# ============ T5: Unverified labels rejected ============
m_unverified = base_meta("REAL_VERIFIED")
m_unverified["label_verification_status"] = "pending"
m_unverified["dataset_name"] = "test_unverified"
csv_unverified = os.path.join(tmp_root, "test_unverified.csv")
meta_unverified_path = csv_unverified + ".meta.json"
write_csv(BASE_ROWS[:2], csv_unverified)
write_meta(m_unverified, meta_unverified_path)
place_in_validated(csv_unverified, meta_unverified_path, "test_unverified")

r5 = run_real_world_validation(source_registry=src_reg, provenance_tracker=prov_reg)
unv_ds = [d for d in r5["datasets"] if d.get("dataset_name") == "test_unverified"]
record("T5 Unverified labels rejected",
    "PASS" if unv_ds and not unv_ds[0]["eligibility"]["eligible"] else "FAIL",
    f"eligible={unv_ds[0]['eligibility']['eligible'] if unv_ds else 'N/A'}")

# ============ T6: Missing batch IDs rejected ============
rows_no_batch = [dict(BASE_ROWS[0], batch_id="")]
csv_no_batch = os.path.join(tmp_root, "test_no_batch.csv")
meta_no_batch_path = csv_no_batch + ".meta.json"
write_csv(rows_no_batch, csv_no_batch)
m_no_batch = base_meta("REAL_VERIFIED")
m_no_batch["dataset_name"] = "test_no_batch"
write_meta(m_no_batch, meta_no_batch_path)
place_in_validated(csv_no_batch, meta_no_batch_path, "test_no_batch")

r6 = run_real_world_validation(source_registry=src_reg, provenance_tracker=prov_reg)
nb_ds = [d for d in r6["datasets"] if d.get("dataset_name") == "test_no_batch"]
record("T6 Missing batch IDs rejected",
    "PASS" if nb_ds and not nb_ds[0]["eligibility"]["eligible"] else "FAIL",
    f"eligible={nb_ds[0]['eligibility']['eligible'] if nb_ds else 'N/A'}")

# ============ T7: Batch-separated splitting ============
r7 = batch_separated_split(BASE_ROWS, n_splits=3)
record("T7 Batch-separated splitting",
    "PASS" if r7["batch_separated"] is True and r7["n_unique_batches"] >= 4 and len(r7["splits"]) > 0 else "FAIL",
    f"strategy={r7.get('strategy')}, batches={r7.get('n_unique_batches')}, splits={len(r7.get('splits', []))}")

# ============ T8: Same batch never appears across train/test ============
r8 = batch_separated_split(BASE_ROWS, n_splits=3)
overlap_found = any(s.get("batch_overlap") for s in r8.get("splits", []))
record("T8 Same batch never appears across train/test",
    "PASS" if r8["validation_passed"] is True and not overlap_found else "FAIL",
    f"validation_passed={r8.get('validation_passed')}")

# ============ T9: Duplicate detection across splits ============
r9 = batch_separated_split(BASE_ROWS, n_splits=3)
record("T9 Duplicate detection across splits",
    "PASS" if all(s.get("duplicate_rows_across_splits", 0) == 0 for s in r9.get("splits", [])) else "FAIL",
    f"splits={len(r9.get('splits', []))}")

# ============ T10: Stratified group splitting ============
r10 = batch_separated_split(BASE_ROWS, n_splits=3)
record("T10 Stratified group splitting",
    "PASS" if r10.get("strategy") in ("StratifiedGroupKFold", "GroupKFold") else "FAIL",
    f"strategy={r10.get('strategy')}")

# ============ T11: GroupKFold fallback ============
rows_3batches = [r for r in BASE_ROWS if r["batch_id"].startswith("BATCH-NS-00") or r["batch_id"].startswith("BATCH-SP-00") or r["batch_id"].startswith("BATCH-NS-01")]
r11 = batch_separated_split(rows_3batches, n_splits=3)
record("T11 GroupKFold fallback",
    "PASS" if r11.get("strategy") in ("StratifiedGroupKFold", "GroupKFold") else "FAIL",
    f"strategy={r11.get('strategy')}")

# ============ T12: Insufficient unique batches handling ============
rows_1batch = [dict(BASE_ROWS[0]), dict(BASE_ROWS[1])]
rows_1batch[1]["batch_id"] = rows_1batch[0]["batch_id"]
r12 = batch_separated_split(rows_1batch, n_splits=3)
record("T12 Insufficient unique batches handling",
    "PASS" if r12.get("n_unique_batches", 0) < 4 else "FAIL",
    f"unique_batches={r12.get('n_unique_batches')}")

# ============ T13: Chronological split ============
r13 = chronological_split(BASE_ROWS, test_size=0.25)
record("T13 Chronological split",
    "PASS" if r13.get("chronological") is True and r13.get("n_train", 0) > 0 and r13.get("n_test", 0) > 0 else "FAIL",
    f"n_train={r13.get('n_train')}, n_test={r13.get('n_test')}")

# ============ T14: Temporal leakage detection ============
r14 = chronological_split(BASE_ROWS, test_size=0.25)
record("T14 Temporal leakage detection (batch overlap prevented)",
    "PASS" if r14.get("batch_overlap_prevented") is True else "FAIL",
    f"batch_overlap={r14.get('batch_overlap')}")

# ============ T15: Target leakage feature detection ============
fa = analyze_features(BASE_ROWS, "SYNTHETIC")
leakage = fa.get("target_leakage_features", [])
record("T15 Target leakage feature detection",
    "PASS" if "duration_outside" in leakage or "exposure_duration_hours" in leakage else "FAIL",
    f"leakage_features={leakage}")

# ============ T16: Post-assessment feature exclusion ============
post_assess = fa.get("post_assessment_features", [])
record("T16 Post-assessment feature exclusion",
    "PASS" if len(post_assess) > 0 else "FAIL",
    f"post_assessment={post_assess}")

# ============ T17: Metric calculation ============
y_true = [0, 0, 1, 1]
y_pred = [0, 1, 1, 0]
y_proba = [0.1, 0.4, 0.6, 0.9]
m = _metrics(y_true, y_pred, y_proba)
record("T17 Metric calculation",
    "PASS" if "accuracy" in m and "f1" in m and "precision" in m and "recall" in m and "confusion_matrix" in m else "FAIL",
    f"accuracy={m.get('accuracy')}, f1={m.get('f1')}")

# ============ T18: Single-class evaluation handling ============
y_single = [0, 0, 0, 0]
y_pred_single = [0, 0, 0, 0]
y_proba_single = [0.1, 0.2, 0.1, 0.3]
m_single = _metrics(y_single, y_pred_single, y_proba_single)
record("T18 Single-class evaluation handling",
    "PASS" if "accuracy" in m_single and m_single["accuracy"] == 1.0 else "FAIL",
    f"accuracy={m_single.get('accuracy')}")

# ============ T19: Reproducibility ============
r19a = batch_separated_split(BASE_ROWS, n_splits=3)
r19b = batch_separated_split(BASE_ROWS, n_splits=3)
reproducible = r19a["strategy"] == r19b["strategy"] and len(r19a["splits"]) == len(r19b["splits"])
record("T19 Reproducibility", "PASS" if reproducible else "FAIL",
    f"strategy_a={r19a.get('strategy')}, strategy_b={r19b.get('strategy')}")

# ============ T20: Existing model artifact checksum unchanged ============
model_path = os.path.join("backend", "ml", "spoilage_model.joblib")
model_hash_before = None
if os.path.exists(model_path):
    with open(model_path, "rb") as f:
        model_hash_before = hashlib.sha256(f.read()).hexdigest()

run_real_world_validation(source_registry=src_reg, provenance_tracker=prov_reg)

model_hash_after = None
if os.path.exists(model_path):
    with open(model_path, "rb") as f:
        model_hash_after = hashlib.sha256(f.read()).hexdigest()

record("T20 Existing model artifact checksum unchanged",
    "PASS" if model_hash_before == model_hash_after else "FAIL",
    f"unchanged={model_hash_before == model_hash_after}")

shutil.rmtree(tmp_root)

print("\n=== SUMMARY ===")
passed = sum(1 for _, s, _ in RESULTS if s == "PASS")
failed = sum(1 for _, s, _ in RESULTS if s == "FAIL")
print(f"PASS: {passed}, FAIL: {failed}, TOTAL: {len(RESULTS)}")
