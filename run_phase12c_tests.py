"""Phase 12C controlled dataset collection and ingestion tests.

All fixtures are explicitly synthetic test data. No real pharmaceutical
observations are used, and no fixtures are represented as REAL_VERIFIED.
"""

import sys, os, json, shutil, tempfile, csv
sys.path.insert(0, '.')

import backend.spoilage.datasets.dataset_ingestion as di
import backend.spoilage.datasets.acquisition.dataset_collector as dc
from backend.spoilage.datasets.acquisition import (
    SourceRegistry, ProvenanceTracker, collect_dataset,
    list_collected_datasets, DatasetCollectionError,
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
dc.RAW_DIR = tmp_raw
dc.VALIDATED_DIR = tmp_validated
dc.SYNTHETIC_DIR = tmp_synthetic
dc.QUARANTINE_DIR = tmp_quarantine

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
# Helper: write synthetic CSV
# ---------------------------------------------------------------------------
def write_csv(rows, path):
    cols = [
        "batch_id","medicine_id","medicine_name","temperature","humidity",
        "exposure_duration_hours","min_temp","max_temp","min_humidity","max_humidity",
        "spoilage_label","label_source","label_verification_date",
        "quality_assessment_id","provider_authorization_status",
        "verification_method","quality_control_report_id","verifier_name",
    ]
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c, "") for c in cols})

def base_metadata(classification="SYNTHETIC", source="Authorized QC Lab"):
    return {
        "dataset_name": "test_dataset",
        "source": source,
        "source_url": "",
        "license": "test",
        "record_count": 0,
        "classification": classification,
        "has_verified_spoilage_labels": classification == "REAL_VERIFIED",
        "dataset_version": "1.0.0",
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
write_csv(BASE_ROWS, csv_path)

# T1: Valid synthetic fixture ingestion
m = base_metadata("SYNTHETIC")
r1 = collect_dataset(csv_path, m, source_registry=src_reg, provenance_tracker=prov_reg)
record("T1 Valid synthetic fixture ingestion", "PASS" if r1["status"] == "ingested" and r1["storage_directory"] == tmp_synthetic else "FAIL", f"status={r1['status']}, dir={r1.get('storage_directory')}")

# T2: Authorized source verification
m2 = base_metadata("SYNTHETIC")
r2 = collect_dataset(csv_path, m2, source_registry=src_reg, provenance_tracker=prov_reg)
# dataset exists now, so rejected - use unique name
m2["dataset_name"] = "test_dataset_auth"
csv2 = os.path.join(tmp_root, "test_dataset_auth.csv")
write_csv(BASE_ROWS, csv2)
r2 = collect_dataset(csv2, m2, source_registry=src_reg, provenance_tracker=prov_reg)
record("T2 Authorized source verification", "PASS" if r2["status"] == "ingested" else "FAIL", f"status={r2['status']}, issues={r2['issues']}")

# T3: Unauthorized source rejection
m3 = base_metadata("SYNTHETIC")
m3["dataset_name"] = "test_dataset_unauth"
m3["source_organization"] = "Unverified Lab"
csv3 = os.path.join(tmp_root, "test_dataset_unauth.csv")
write_csv(BASE_ROWS, csv3)
r3 = collect_dataset(csv3, m3, source_registry=src_reg, provenance_tracker=prov_reg)
record("T3 Unauthorized source rejection", "PASS" if r3["status"] == "rejected" and any("source_not_authorized" in i for i in r3["issues"]) else "FAIL", f"status={r3['status']}, issues={r3['issues']}")

# T4: Valid schema (all required columns present)
m4 = base_metadata("SYNTHETIC")
m4["dataset_name"] = "test_dataset_schema"
csv4 = os.path.join(tmp_root, "test_dataset_schema.csv")
write_csv(BASE_ROWS, csv4)
r4 = collect_dataset(csv4, m4, source_registry=src_reg, provenance_tracker=prov_reg)
record("T4 Valid schema", "PASS" if r4["status"] == "ingested" else "FAIL", f"status={r4['status']}, issues={r4['issues']}")

# T5: Missing required columns (temperature column header absent)
rows_missing_col = [dict(BASE_ROWS[0])]
csv5 = os.path.join(tmp_root, "test_missing_col.csv")
cols5 = [c for c in [
    "batch_id","medicine_id","medicine_name","temperature","humidity",
    "exposure_duration_hours","min_temp","max_temp","min_humidity","max_humidity",
    "spoilage_label","label_source","label_verification_date",
    "quality_assessment_id","provider_authorization_status",
    "verification_method","quality_control_report_id","verifier_name",
] if c != "temperature"]
with open(csv5, "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=cols5, extrasaction="ignore")
    w.writeheader()
    for r in rows_missing_col:
        w.writerow({c: r.get(c, "") for c in cols5})
m5 = base_metadata("SYNTHETIC")
m5["dataset_name"] = "test_dataset_missing_col"
r5 = collect_dataset(csv5, m5, source_registry=src_reg, provenance_tracker=prov_reg)
record("T5 Missing required columns", "PASS" if r5["status"] == "rejected" and any("missing_column" in i for i in r5["issues"]) else "FAIL", f"status={r5['status']}, issues={r5['issues']}")

# T6: Invalid quality assessment (bad date)
rows_bad_date = [dict(BASE_ROWS[0])]
rows_bad_date[0]["label_verification_date"] = "not-a-date"
csv6 = os.path.join(tmp_root, "test_bad_date.csv")
write_csv(rows_bad_date, csv6)
m6 = base_metadata("SYNTHETIC")
m6["dataset_name"] = "test_dataset_bad_date"
r6 = collect_dataset(csv6, m6, source_registry=src_reg, provenance_tracker=prov_reg)
record("T6 Invalid quality assessment", "PASS" if not r6["summary"]["quality_assessment_valid"] else "FAIL", f"qa_valid={r6['summary']['quality_assessment_valid']}")

# T7: Missing evidence reference (REAL_VERIFIED without QC report id)
rows_no_evidence = [dict(BASE_ROWS[0])]
rows_no_evidence[0]["quality_control_report_id"] = ""
rows_no_evidence[0]["spoilage_label"] = "spoiled"
csv7 = os.path.join(tmp_root, "test_no_evidence.csv")
write_csv(rows_no_evidence, csv7)
m7 = base_metadata("REAL_VERIFIED")
m7["dataset_name"] = "test_dataset_no_evidence"
r7 = collect_dataset(csv7, m7, source_registry=src_reg, provenance_tracker=prov_reg)
record("T7 Missing evidence reference", "PASS" if r7["status"] == "rejected" else "FAIL", f"status={r7['status']}, issues={r7['issues']}")

# T8: Synthetic-to-REAL_VERIFIED promotion attempt
rows_synthetic = [dict(BASE_ROWS[0])]
rows_synthetic[0]["quality_assessment_id"] = ""
rows_synthetic[0]["provider_authorization_status"] = "not_authorized"
csv8 = os.path.join(tmp_root, "test_synthetic_rv.csv")
write_csv(rows_synthetic, csv8)
m8 = base_metadata("REAL_VERIFIED")
m8["dataset_name"] = "test_dataset_synthetic_rv"
r8 = collect_dataset(csv8, m8, source_registry=src_reg, provenance_tracker=prov_reg)
record("T8 Synthetic-to-REAL_VERIFIED promotion", "PASS" if r8["status"] == "rejected" else "FAIL", f"status={r8['status']}, issues={r8['issues']}")

# T9: Duplicate records (same batch_id)
rows_dup = [dict(BASE_ROWS[0]), dict(BASE_ROWS[0], batch_id="BATCH-001")]
csv9 = os.path.join(tmp_root, "test_dup.csv")
write_csv(rows_dup, csv9)
m9 = base_metadata("SYNTHETIC")
m9["dataset_name"] = "test_dataset_dup"
r9 = collect_dataset(csv9, m9, source_registry=src_reg, provenance_tracker=prov_reg)
record("T9 Duplicate records", "PASS" if r9["summary"]["duplicate_count"] >= 1 else "FAIL", f"dups={r9['summary']['duplicate_count']}")

# T10: Duplicate dataset import (same name, overwrite=False)
m10 = base_metadata("SYNTHETIC")
m10["dataset_name"] = "test_dataset_dup_import"
csv10 = os.path.join(tmp_root, "test_dataset_dup_import.csv")
write_csv(BASE_ROWS, csv10)
r10a = collect_dataset(csv10, m10, source_registry=src_reg, provenance_tracker=prov_reg)
r10b = collect_dataset(csv10, m10, source_registry=src_reg, provenance_tracker=prov_reg)
record("T10 Duplicate dataset import", "PASS" if r10a["status"] == "ingested" and r10b["status"] == "rejected" and any("dataset_exists" in i for i in r10b["issues"]) else "FAIL", f"first={r10a['status']}, second={r10b['status']}")

# T11: Invalid batch identifier
rows_bad_batch = [dict(BASE_ROWS[0], batch_id="")]
csv11 = os.path.join(tmp_root, "test_bad_batch.csv")
write_csv(rows_bad_batch, csv11)
m11 = base_metadata("SYNTHETIC")
m11["dataset_name"] = "test_dataset_bad_batch"
r11 = collect_dataset(csv11, m11, source_registry=src_reg, provenance_tracker=prov_reg)
record("T11 Invalid batch identifier", "PASS" if r11["summary"]["invalid_records"] >= 1 else "FAIL", f"invalid={r11['summary']['invalid_records']}")

# T12: Provenance recording
m12 = base_metadata("SYNTHETIC")
m12["dataset_name"] = "test_dataset_prov"
csv12 = os.path.join(tmp_root, "test_dataset_prov.csv")
write_csv(BASE_ROWS, csv12)
r12 = collect_dataset(csv12, m12, source_registry=src_reg, provenance_tracker=prov_reg)
record("T12 Provenance recording", "PASS" if r12["summary"]["provenance_status"] == "recorded" else "FAIL", f"prov={r12['summary']['provenance_status']}")

# T13: Correct storage classification (SYNTHETIC -> synthetic/)
m13 = base_metadata("SYNTHETIC")
m13["dataset_name"] = "test_dataset_storage"
csv13 = os.path.join(tmp_root, "test_dataset_storage.csv")
write_csv(BASE_ROWS, csv13)
r13 = collect_dataset(csv13, m13, source_registry=src_reg, provenance_tracker=prov_reg)
record("T13 Correct storage classification", "PASS" if r13["storage_directory"] == tmp_synthetic else "FAIL", f"dir={r13['storage_directory']}")

# T14: Quarantine behavior (UNVERIFIED -> quarantine/)
rows_unv = [dict(BASE_ROWS[0])]
rows_unv[0]["spoilage_label"] = ""
csv14 = os.path.join(tmp_root, "test_unverified.csv")
write_csv(rows_unv, csv14)
m14 = base_metadata("UNVERIFIED")
m14["dataset_name"] = "test_dataset_unverified"
r14 = collect_dataset(csv14, m14, source_registry=src_reg, provenance_tracker=prov_reg)
record("T14 Quarantine behavior (UNVERIFIED)", "PASS" if r14["storage_directory"] == tmp_quarantine else "FAIL", f"dir={r14['storage_directory']}")

# T15: Existing dataset preservation (raw source file preserved)
m15 = base_metadata("SYNTHETIC")
m15["dataset_name"] = "test_dataset_preserve"
csv15 = os.path.join(tmp_root, "test_dataset_preserve.csv")
write_csv(BASE_ROWS, csv15)
r15 = collect_dataset(csv15, m15, source_registry=src_reg, provenance_tracker=prov_reg)
raw_exists = os.path.exists(r15.get("raw_source_path", ""))
record("T15 Existing dataset preservation", "PASS" if raw_exists else "FAIL", f"raw_path_exists={raw_exists}")

# T16: Dataset summary accuracy
m16 = base_metadata("SYNTHETIC")
m16["dataset_name"] = "test_dataset_summary"
csv16 = os.path.join(tmp_root, "test_dataset_summary.csv")
write_csv(BASE_ROWS, csv16)
r16 = collect_dataset(csv16, m16, source_registry=src_reg, provenance_tracker=prov_reg)
s = r16["summary"]
summary_ok = (
    s["total_records"] == 2 and
    s["valid_records"] == 2 and
    s["invalid_records"] == 0 and
    s["confirmed_no_spoilage_count"] == 1 and
    s["confirmed_spoilage_count"] == 1 and
    s["rejected_record_count"] == 0
)
record("T16 Dataset summary accuracy", "PASS" if summary_ok else "FAIL", f"summary={s}")

# T17: Dataset version assignment
m17 = base_metadata("SYNTHETIC")
m17["dataset_version"] = "2.1.0"
m17["dataset_name"] = "test_dataset_version"
csv17 = os.path.join(tmp_root, "test_dataset_version.csv")
write_csv(BASE_ROWS, csv17)
r17 = collect_dataset(csv17, m17, source_registry=src_reg, provenance_tracker=prov_reg)
record("T17 Dataset version assignment", "PASS" if r17["dataset_version"] == "2.1.0" and r17["summary"]["dataset_version"] == "2.1.0" else "FAIL", f"version={r17['dataset_version']}")

# T18: No model artifact modification (check model file untouched)
import hashlib
model_path = os.path.join("backend", "ml", "spoilage_model.joblib")
model_hash_before = None
if os.path.exists(model_path):
    with open(model_path, "rb") as f:
        model_hash_before = hashlib.sha256(f.read()).hexdigest()
# Run an ingestion (no model interaction)
m18 = base_metadata("SYNTHETIC")
m18["dataset_name"] = "test_dataset_model"
csv18 = os.path.join(tmp_root, "test_dataset_model.csv")
write_csv(BASE_ROWS, csv18)
r18 = collect_dataset(csv18, m18, source_registry=src_reg, provenance_tracker=prov_reg)
model_hash_after = None
if os.path.exists(model_path):
    with open(model_path, "rb") as f:
        model_hash_after = hashlib.sha256(f.read()).hexdigest()
record("T18 No model artifact modification", "PASS" if model_hash_before == model_hash_after else "FAIL", f"before={model_hash_before}, after={model_hash_after}")

# List datasets (smoke test)
ld = list_collected_datasets()
record("T19 List collected datasets", "PASS" if isinstance(ld, dict) and "synthetic" in ld else "FAIL", f"dirs={list(ld.keys())}")

shutil.rmtree(tmp_root)

print("\n=== SUMMARY ===")
passed = sum(1 for _, s, _ in RESULTS if s == "PASS")
failed = sum(1 for _, s, _ in RESULTS if s == "FAIL")
print(f"PASS: {passed}, FAIL: {failed}, TOTAL: {len(RESULTS)}")
