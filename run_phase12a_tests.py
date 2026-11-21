"""Phase 12A acquisition framework tests (synthetic fixtures only)."""
import sys, os, json, shutil, tempfile
sys.path.insert(0, '.')

from backend.spoilage.datasets.acquisition import (
    SourceRegistry, ProvenanceTracker,
    validate_acquisition_record, validate_acquisition_dataset,
    acquisition_schema_summary, VERIFIED_LABEL_VALUES,
    VERIFICATION_STATUS_VALUES, DATASET_CLASSIFICATIONS,
    REQUIRED_ACQUISITION_COLUMNS,
)

RESULTS = []

def record(name, status, detail=""):
    RESULTS.append((name, status, detail))
    print(f"[{status}] {name}: {detail}")

tmpdir = tempfile.mkdtemp()
src_reg = SourceRegistry(registry_path=os.path.join(tmpdir, "sources.json"))
prov_reg = ProvenanceTracker(provenance_path=os.path.join(tmpdir, "prov.json"))

# Base valid RECORD (synthetic fixture, clearly labeled test data)
BASE_RECORD = {
    "batch_id": "BATCH-001",
    "medicine_id": "MED-001",
    "medicine_name": "Test Medicine",
    "generic_name": "Test Generic",
    "dosage_form": "Tablet",
    "manufacturer": "Test Mfg",
    "manufacturing_date": "2026-01-01",
    "expiry_date": "2027-01-01",
    "temperature": 5.0,
    "humidity": 45.0,
    "timestamp": "2026-11-01T10:00:00Z",
    "exposure_duration_hours": 1.0,
    "min_temp": 2.0,
    "max_temp": 8.0,
    "min_humidity": 30.0,
    "max_humidity": 60.0,
    "quality_assessment_id": "QA-001",
    "assessment_date": "2026-11-01T11:00:00Z",
    "assessment_method": "HPLC",
    "laboratory_or_qc_provider": "Test Lab",
    "test_reference": "TR-001",
    "verified_label": "not_spoiled",
    "verification_status": "verified",
    "source_organization": "Test Org",
    "collection_method": "logger",
    "source_record_reference": "SRC-001",
    "ingestion_timestamp": "2026-11-01T12:00:00Z",
}

# T1: Valid acquisition record
r = validate_acquisition_record(dict(BASE_RECORD), classification="REAL_VERIFIED")
record("T1 Valid acquisition record", "PASS" if r["valid"] else "FAIL", f"issues={r['issues']}")

# T2: Missing provenance (source_organization missing)
rec2 = dict(BASE_RECORD); rec2["source_organization"] = ""
r2 = validate_acquisition_record(rec2, classification="REAL_VERIFIED")
record("T2 Missing provenance", "PASS" if not r2["valid"] and any("source_organization" in i for i in r2["issues"]) else "FAIL", f"issues={r2['issues']}")

# T3: Missing quality assessment (quality_assessment_id missing)
rec3 = dict(BASE_RECORD); rec3["quality_assessment_id"] = ""
r3 = validate_acquisition_record(rec3, classification="REAL_VERIFIED")
record("T3 Missing quality assessment", "PASS" if not r3["valid"] and any("quality_assessment_id" in i for i in r3["issues"]) else "FAIL", f"issues={r3['issues']}")

# T4: Unverified quality outcome (verification_status pending)
rec4 = dict(BASE_RECORD); rec4["verification_status"] = "pending"
r4 = validate_acquisition_record(rec4, classification="REAL_VERIFIED")
record("T4 Unverified quality outcome", "PASS" if not r4["valid"] and any("verified_status" in i for i in r4["issues"]) else "FAIL", f"issues={r4['issues']}")

# T5: Invalid timestamps
rec5 = dict(BASE_RECORD); rec5["assessment_date"] = "not-a-date"
r5 = validate_acquisition_record(rec5, classification="REAL_VERIFIED")
record("T5 Invalid timestamps", "PASS" if not r5["valid"] and any("timestamp" in i for i in r5["issues"]) else "FAIL", f"issues={r5['issues']}")

# T6: Duplicate assessment IDs (dataset level)
recs = [dict(BASE_RECORD), dict(BASE_RECORD, batch_id="BATCH-002")]
r6 = validate_acquisition_dataset(recs, metadata={"classification": "REAL_VERIFIED"})
record("T6 Duplicate assessment IDs", "PASS" if r6["duplicate_assessment_ids"] == 1 else "FAIL", f"dups={r6['duplicate_assessment_ids']}")

# T7: Invalid medicine limits (min_temp >= max_temp)
rec7 = dict(BASE_RECORD); rec7["min_temp"] = 10.0; rec7["max_temp"] = 8.0
r7 = validate_acquisition_record(rec7, classification="REAL_VERIFIED")
record("T7 Invalid medicine limits", "PASS" if not r7["valid"] and any("limits" in i for i in r7["issues"]) else "FAIL", f"issues={r7['issues']}")

# T8: Unauthorized data source (source not authorized)
src_reg.register_source("Unverified Lab", "laboratory", "not_authorized", "logger", ["HPLC"])
auth = src_reg.verify_source_for_acquisition("Unverified Lab")
record("T8 Unauthorized data source", "PASS" if auth["cleared"] is False else "FAIL", f"cleared={auth['cleared']}")

# T9: Synthetic data incorrectly classified as REAL_VERIFIED (no QC provider)
rec9 = dict(BASE_RECORD); rec9["laboratory_or_qc_provider"] = ""
r9 = validate_acquisition_record(rec9, classification="REAL_VERIFIED")
record("T9 Synthetic misclassified as REAL_VERIFIED", "PASS" if not r9["valid"] else "FAIL", f"issues={r9['issues']}")

# T10: Missing batch identifier
rec10 = dict(BASE_RECORD); rec10["batch_id"] = ""
r10 = validate_acquisition_record(rec10, classification="REAL_VERIFIED")
record("T10 Missing batch identifier", "PASS" if not r10["valid"] and any("batch_identifier" in i for i in r10["issues"]) else "FAIL", f"issues={r10['issues']}")

# Schema summary
summary = acquisition_schema_summary()
record("Schema summary", "PASS", f"fields={len(summary['all_fields'])}, classifications={summary['dataset_classifications']}")

# Source registry basic
auth_src = src_reg.register_source("Authorized Lab", "laboratory", "authorized", "logger", ["HPLC"])
record("Source registry authorized", "PASS" if auth_src["is_authorized"] else "FAIL", f"status={auth_src['status']}")

# Provenance tracker basic
prov = prov_reg.record_provenance("test_ds", "Test Org", "laboratory", "logger", "2026-11-01", "HPLC", "verified")
record("Provenance record", "PASS" if prov["status"] == "recorded" else "FAIL", f"ds={prov['dataset_name']}")

shutil.rmtree(tmpdir)

print("\n=== SUMMARY ===")
passed = sum(1 for _, s, _ in RESULTS if s == "PASS")
failed = sum(1 for _, s, _ in RESULTS if s == "FAIL")
print(f"PASS: {passed}, FAIL: {failed}, TOTAL: {len(RESULTS)}")
