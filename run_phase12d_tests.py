"""Phase 12D dataset quality and provenance audit tests.

All fixtures are explicitly synthetic test data. No real pharmaceutical
observations are used. No datasets or model artifacts are modified.
"""

import sys, os, json, shutil, tempfile, csv, hashlib
sys.path.insert(0, '.')

import backend.spoilage.datasets.dataset_ingestion as di
import backend.spoilage.datasets.acquisition.dataset_quality_audit as dqa
from backend.spoilage.datasets.acquisition import (
    SourceRegistry, ProvenanceTracker, audit_dataset,
    audit_dataset_directory, audit_model_artifact_unchanged,
    audit_source_datasets_unchanged,
    READY_FOR_REAL_WORLD_EVALUATION, CONDITIONALLY_READY,
    NOT_READY, NO_REAL_VERIFIED_DATA,
)

RESULTS = []

def record(name, status, detail=""):
    RESULTS.append((name, status, detail))
    print(f"[{status}] {name}: {detail}")

# ---------------------------------------------------------------------------
# Temp storage directories (monkeypatched to avoid polluting real storage)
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
# Helper: write synthetic CSV + meta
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

def base_meta(classification="SYNTHETIC", source="Authorized QC Lab", version="1.0.0"):
    return {
        "dataset_id": "test-ds-001",
        "dataset_name": "test_dataset",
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
        "label_verification_status": "verified" if classification == "REAL_VERIFIED" else "pending",
        "source_record_reference": "SRC-001",
        "consent_or_authorization_status": "authorized",
        "source_type": "file_upload",
        "notes": "SYNTHETIC TEST FIXTURE - not real data",
    }

# Base valid synthetic rows
BASE_ROWS = [
    {
        "batch_id": "BATCH-001", "medicine_id": "MED-001", "medicine_name": "Med A",
        "temperature": "5.0", "humidity": "45.0", "exposure_duration_hours": "1.0",
        "min_temp": "2.0", "max_temp": "8.0", "min_humidity": "30.0", "max_humidity": "60.0",
        "spoilage_label": "not_spoiled", "label_source": "QC Lab", "label_verification_date": "2026-11-01T11:00:00Z",
        "quality_assessment_id": "QA-001", "provider_authorization_status": "authorized",
        "verification_method": "HPLC assay", "quality_control_report_id": "QCR-001", "verifier_name": "REV-001",
    },
    {
        "batch_id": "BATCH-002", "medicine_id": "MED-002", "medicine_name": "Med B",
        "temperature": "6.0", "humidity": "50.0", "exposure_duration_hours": "0.5",
        "min_temp": "2.0", "max_temp": "8.0", "min_humidity": "30.0", "max_humidity": "60.0",
        "spoilage_label": "spoiled", "label_source": "QC Lab", "label_verification_date": "2026-11-01T11:00:00Z",
        "quality_assessment_id": "QA-002", "provider_authorization_status": "authorized",
        "verification_method": "HPLC assay", "quality_control_report_id": "QCR-002", "verifier_name": "REV-001",
    },
]

csv_path = os.path.join(tmp_root, "test_dataset.csv")
meta_path = csv_path + ".meta.json"
write_csv(BASE_ROWS, csv_path)
write_meta(base_meta("SYNTHETIC"), meta_path)

# T1: Valid synthetic dataset audit
r1 = audit_dataset(csv_path, meta_path, tmp_synthetic, source_registry=src_reg, provenance_tracker=prov_reg)
record("T1 Valid synthetic dataset audit", "PASS" if r1["status"] == "completed" and r1["classification"] == "SYNTHETIC" else "FAIL", f"status={r1['status']}, readiness={r1['overall_readiness']}")

# T2: Missing required columns
rows_missing_col = [dict(BASE_ROWS[0])]
cols2 = [c for c in CSV_COLS if c != "temperature"]
csv2 = os.path.join(tmp_root, "test_missing_col.csv")
meta2_path = csv2 + ".meta.json"
with open(csv2, "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=cols2, extrasaction="ignore")
    w.writeheader()
    w.writerow({c: rows_missing_col[0].get(c, "") for c in cols2})
write_meta(base_meta("SYNTHETIC"), meta2_path)
r2 = audit_dataset(csv2, meta2_path, tmp_synthetic, source_registry=src_reg, provenance_tracker=prov_reg)
record("T2 Missing required columns", "PASS" if "temperature" in str(r2["structural_integrity"].get("missing_columns", [])) else "FAIL", f"missing={r2['structural_integrity'].get('missing_columns')}")

# T3: Missing batch identifiers
rows_no_batch = [dict(BASE_ROWS[0], batch_id="")]
csv3 = os.path.join(tmp_root, "test_no_batch.csv")
meta3_path = csv3 + ".meta.json"
write_csv(rows_no_batch, csv3)
write_meta(base_meta("SYNTHETIC"), meta3_path)
r3 = audit_dataset(csv3, meta3_path, tmp_synthetic, source_registry=src_reg, provenance_tracker=prov_reg)
record("T3 Missing batch identifiers", "PASS" if r3["structural_integrity"]["missing_batch_ids"] >= 1 else "FAIL", f"missing_batch={r3['structural_integrity']['missing_batch_ids']}")

# T4: Duplicate records
rows_dup = [dict(BASE_ROWS[0]), dict(BASE_ROWS[0], batch_id="BATCH-001")]
csv4 = os.path.join(tmp_root, "test_dup.csv")
meta4_path = csv4 + ".meta.json"
write_csv(rows_dup, csv4)
write_meta(base_meta("SYNTHETIC"), meta4_path)
r4 = audit_dataset(csv4, meta4_path, tmp_synthetic, source_registry=src_reg, provenance_tracker=prov_reg)
record("T4 Duplicate records", "PASS" if r4["duplicate_detection"]["duplicate_batch_ids"] >= 1 else "FAIL", f"dups={r4['duplicate_detection']['duplicate_batch_ids']}")

# T5: Invalid timestamps
rows_bad_ts = [dict(BASE_ROWS[0], label_verification_date="not-a-date")]
csv5 = os.path.join(tmp_root, "test_bad_ts.csv")
meta5_path = csv5 + ".meta.json"
write_csv(rows_bad_ts, csv5)
write_meta(base_meta("SYNTHETIC"), meta5_path)
r5 = audit_dataset(csv5, meta5_path, tmp_synthetic, source_registry=src_reg, provenance_tracker=prov_reg)
record("T5 Invalid timestamps", "PASS" if r5["structural_integrity"]["invalid_timestamps"] >= 1 else "FAIL", f"invalid_ts={r5['structural_integrity']['invalid_timestamps']}")

# T6: Invalid medicine limits
rows_bad_limits = [dict(BASE_ROWS[0], min_temp="10.0", max_temp="8.0")]
csv6 = os.path.join(tmp_root, "test_bad_limits.csv")
meta6_path = csv6 + ".meta.json"
write_csv(rows_bad_limits, csv6)
write_meta(base_meta("SYNTHETIC"), meta6_path)
r6 = audit_dataset(csv6, meta6_path, tmp_synthetic, source_registry=src_reg, provenance_tracker=prov_reg)
record("T6 Invalid medicine limits", "PASS" if r6["structural_integrity"]["invalid_temperature_limits"] >= 1 else "FAIL", f"invalid_limits={r6['structural_integrity']['invalid_temperature_limits']}")

# T7: Missing quality evidence (REAL_VERIFIED with confirmed label but no evidence)
rows_no_evidence = [dict(BASE_ROWS[0], spoilage_label="spoiled", quality_control_report_id="")]
csv7 = os.path.join(tmp_root, "test_no_evidence.csv")
meta7_path = csv7 + ".meta.json"
write_csv(rows_no_evidence, csv7)
m7 = base_meta("REAL_VERIFIED")
m7["source_organization"] = "Authorized QC Lab"
write_meta(m7, meta7_path)
r7 = audit_dataset(csv7, meta7_path, tmp_validated, source_registry=src_reg, provenance_tracker=prov_reg)
record("T7 Missing quality evidence", "PASS" if r7["label_integrity"]["missing_evidence_for_confirmed"] >= 1 else "FAIL", f"missing_evidence={r7['label_integrity']['missing_evidence_for_confirmed']}")

# T8: Unauthorized source
rows_unauth = [dict(BASE_ROWS[0])]
csv8 = os.path.join(tmp_root, "test_unauth.csv")
meta8_path = csv8 + ".meta.json"
write_csv(rows_unauth, csv8)
m8 = base_meta("SYNTHETIC")
m8["source_organization"] = "Unverified Lab"
write_meta(m8, meta8_path)
r8 = audit_dataset(csv8, meta8_path, tmp_synthetic, source_registry=src_reg, provenance_tracker=prov_reg)
record("T8 Unauthorized source", "PASS" if r8["provenance_integrity"]["source_authorized"] is False else "FAIL", f"authorized={r8['provenance_integrity']['source_authorized']}")

# T9: Conflicting quality outcomes
rows_conflict = [
    dict(BASE_ROWS[0], batch_id="BATCH-CONFLICT", spoilage_label="spoiled"),
    dict(BASE_ROWS[1], batch_id="BATCH-CONFLICT", spoilage_label="not_spoiled"),
]
csv9 = os.path.join(tmp_root, "test_conflict.csv")
meta9_path = csv9 + ".meta.json"
write_csv(rows_conflict, csv9)
write_meta(base_meta("SYNTHETIC"), meta9_path)
r9 = audit_dataset(csv9, meta9_path, tmp_synthetic, source_registry=src_reg, provenance_tracker=prov_reg)
record("T9 Conflicting quality outcomes", "PASS" if r9["label_integrity"]["conflicting_outcomes"] >= 1 else "FAIL", f"conflicts={r9['label_integrity']['conflicting_outcomes']}")

# T10: Synthetic classification integrity (SYNTHETIC never READY_FOR_REAL_WORLD_EVALUATION)
csv10 = os.path.join(tmp_root, "test_synthetic_integrity.csv")
meta10_path = csv10 + ".meta.json"
write_csv(BASE_ROWS, csv10)
write_meta(base_meta("SYNTHETIC"), meta10_path)
r10 = audit_dataset(csv10, meta10_path, tmp_synthetic, source_registry=src_reg, provenance_tracker=prov_reg)
record("T10 Synthetic classification integrity", "PASS" if r10["overall_readiness"] == NO_REAL_VERIFIED_DATA else "FAIL", f"readiness={r10['overall_readiness']}")

# T11: Unauthorized REAL_VERIFIED promotion
rows_rv = [dict(BASE_ROWS[0], spoilage_label="spoiled", quality_control_report_id="QCR-001")]
csv11 = os.path.join(tmp_root, "test_rv_promotion.csv")
meta11_path = csv11 + ".meta.json"
write_csv(rows_rv, csv11)
m11 = base_meta("REAL_VERIFIED")
m11["source_organization"] = "Unverified Lab"
write_meta(m11, meta11_path)
r11 = audit_dataset(csv11, meta11_path, tmp_validated, source_registry=src_reg, provenance_tracker=prov_reg)
record("T11 Unauthorized REAL_VERIFIED promotion", "PASS" if r11["overall_readiness"] != READY_FOR_REAL_WORLD_EVALUATION and not r11["provenance_integrity"]["source_authorized"] else "FAIL", f"readiness={r11['overall_readiness']}, authorized={r11['provenance_integrity']['source_authorized']}")

# T12: Provenance mismatch (missing provenance fields)
rows_ok = [dict(BASE_ROWS[0])]
csv12 = os.path.join(tmp_root, "test_prov_mismatch.csv")
meta12_path = csv12 + ".meta.json"
write_csv(rows_ok, csv12)
m12 = base_meta("SYNTHETIC")
m12.pop("collection_date", None)
m12.pop("dataset_version", None)
write_meta(m12, meta12_path)
r12 = audit_dataset(csv12, meta12_path, tmp_synthetic, source_registry=src_reg, provenance_tracker=prov_reg)
record("T12 Provenance mismatch", "PASS" if r12["provenance_integrity"]["provenance_complete"] is False else "FAIL", f"complete={r12['provenance_integrity']['provenance_complete']}")

# T13: Metadata and actual dataset mismatch (record_count mismatch)
rows_3 = [dict(BASE_ROWS[0]), dict(BASE_ROWS[1]), dict(BASE_ROWS[0], batch_id="BATCH-003")]
csv13 = os.path.join(tmp_root, "test_meta_mismatch.csv")
meta13_path = csv13 + ".meta.json"
write_csv(rows_3, csv13)
m13 = base_meta("SYNTHETIC")
m13["record_count"] = 100  # Mismatch: actual 3, meta says 100
write_meta(m13, meta13_path)
r13 = audit_dataset(csv13, meta13_path, tmp_synthetic, source_registry=src_reg, provenance_tracker=prov_reg)
record("T13 Metadata vs actual mismatch", "PASS" if r13["structural_integrity"]["total_records"] == 3 else "FAIL", f"actual={r13['structural_integrity']['total_records']}, meta={m13['record_count']}")

# T14: Batch grouping readiness
csv14 = os.path.join(tmp_root, "test_batch_readiness.csv")
meta14_path = csv14 + ".meta.json"
write_csv(BASE_ROWS, csv14)
write_meta(base_meta("SYNTHETIC"), meta14_path)
r14 = audit_dataset(csv14, meta14_path, tmp_synthetic, source_registry=src_reg, provenance_tracker=prov_reg)
record("T14 Batch grouping readiness", "PASS" if r14["batch_grouping_readiness"]["suitable_for_group_based_split"] is True else "FAIL", f"ready={r14['batch_grouping_readiness']['suitable_for_group_based_split']}, unique={r14['batch_grouping_readiness']['unique_batches']}")

# T15: Target leakage warning detection
rows_leak = [
    dict(BASE_ROWS[0], batch_id="BATCH-LEAK-1", exposure_duration_hours="0", spoilage_label="not_spoiled"),
    dict(BASE_ROWS[1], batch_id="BATCH-LEAK-2", exposure_duration_hours="5", spoilage_label="spoiled"),
]
csv15 = os.path.join(tmp_root, "test_leakage.csv")
meta15_path = csv15 + ".meta.json"
write_csv(rows_leak, csv15)
write_meta(base_meta("SYNTHETIC"), meta15_path)
r15 = audit_dataset(csv15, meta15_path, tmp_synthetic, source_registry=src_reg, provenance_tracker=prov_reg)
record("T15 Target leakage warning detection", "PASS" if len(r15["leakage_warnings"]) >= 1 else "FAIL", f"warnings={len(r15['leakage_warnings'])}")

# T16: Empty dataset handling
csv16 = os.path.join(tmp_root, "test_empty.csv")
meta16_path = csv16 + ".meta.json"
with open(csv16, "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=CSV_COLS)
    w.writeheader()
write_meta(base_meta("SYNTHETIC"), meta16_path)
r16 = audit_dataset(csv16, meta16_path, tmp_synthetic, source_registry=src_reg, provenance_tracker=prov_reg)
record("T16 Empty dataset handling", "PASS" if r16["status"] == "error" and "empty_dataset" in r16["blocking_issues"] else "FAIL", f"status={r16['status']}, issues={r16['blocking_issues']}")

# T17: Existing dataset files remain unchanged (checksum before/after)
csv17 = os.path.join(tmp_root, "test_unchanged.csv")
meta17_path = csv17 + ".meta.json"
write_csv(BASE_ROWS, csv17)
write_meta(base_meta("SYNTHETIC"), meta17_path)
hash_before = hashlib.sha256(open(csv17, "rb").read()).hexdigest()
meta_hash_before = hashlib.sha256(open(meta17_path, "rb").read()).hexdigest()
# Run audit (read-only)
r17 = audit_dataset(csv17, meta17_path, tmp_synthetic, source_registry=src_reg, provenance_tracker=prov_reg)
hash_after = hashlib.sha256(open(csv17, "rb").read()).hexdigest()
meta_hash_after = hashlib.sha256(open(meta17_path, "rb").read()).hexdigest()
record("T17 Existing dataset files unchanged", "PASS" if hash_before == hash_after and meta_hash_before == meta_hash_after else "FAIL", f"csv={hash_before==hash_after}, meta={meta_hash_before==meta_hash_after}")

# T18: Model artifact checksum unchanged
model_path = os.path.join("backend", "ml", "spoilage_model.joblib")
model_hash_before = None
if os.path.exists(model_path):
    with open(model_path, "rb") as f:
        model_hash_before = hashlib.sha256(f.read()).hexdigest()
# Run model artifact audit (read-only)
r18 = audit_model_artifact_unchanged(model_path, expected_hash=model_hash_before)
model_hash_after = None
if os.path.exists(model_path):
    with open(model_path, "rb") as f:
        model_hash_after = hashlib.sha256(f.read()).hexdigest()
record("T18 Model artifact checksum unchanged", "PASS" if r18["unchanged"] is True and model_hash_before == model_hash_after else "FAIL", f"unchanged={r18['unchanged']}")

# T19: Directory-level audit with no real data -> NO_REAL_VERIFIED_DATA
r19 = audit_dataset_directory(source_registry=src_reg, provenance_tracker=prov_reg)
record("T19 Directory audit NO_REAL_VERIFIED_DATA", "PASS" if r19["overall_readiness"] == NO_REAL_VERIFIED_DATA and r19["real_verified_data_available"] is False else "FAIL", f"readiness={r19['overall_readiness']}, available={r19['real_verified_data_available']}")

# T20: Source datasets unchanged check
paths = [csv_path, csv2]
r20 = audit_source_datasets_unchanged(paths)
all_unchanged = all(v["exists"] and v["current_hash"] is not None for v in r20.values())
record("T20 Source datasets hash capture", "PASS" if all_unchanged else "FAIL", f"paths={len(r20)}")

shutil.rmtree(tmp_root)

print("\n=== SUMMARY ===")
passed = sum(1 for _, s, _ in RESULTS if s == "PASS")
failed = sum(1 for _, s, _ in RESULTS if s == "FAIL")
print(f"PASS: {passed}, FAIL: {failed}, TOTAL: {len(RESULTS)}")
