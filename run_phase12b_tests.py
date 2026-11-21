"""Phase 12B quality-control labeling protocol tests (synthetic fixtures only).

All fixtures are explicitly marked as synthetic test data. No real laboratory
results are fabricated and no external organizations are contacted.
"""

import sys, os, json, shutil, tempfile
sys.path.insert(0, '.')

from backend.spoilage.datasets.acquisition import (
    SourceRegistry, ProvenanceTracker,
    validate_quality_assessment, validate_quality_assessment_dataset,
    classify_outcome_from_evidence,
    OUTCOME_CONFIRMED_SPOILAGE, OUTCOME_CONFIRMED_NO_SPOILAGE,
    OUTCOME_INCONCLUSIVE, OUTCOME_NOT_ASSESSED,
    get_audit_summary,
)

RESULTS = []

def record(name, status, detail=""):
    RESULTS.append((name, status, detail))
    print(f"[{status}] {name}: {detail}")

tmpdir = tempfile.mkdtemp()
src_reg = SourceRegistry(registry_path=os.path.join(tmpdir, "sources.json"))
prov_reg = ProvenanceTracker(provenance_path=os.path.join(tmpdir, "prov.json"))

# Register an authorized laboratory source
src_reg.register_source(
    "Authorized QC Lab", "laboratory", "authorized", "logger",
    ["HPLC", "assay", "dissolution", "microbiological"],
    date_of_authorization="2026-01-01",
    notes="Synthetic test source.",
)

# Register an unauthorized provider
src_reg.register_source(
    "Unverified Lab", "laboratory", "not_authorized", "logger",
    ["HPLC"],
    date_of_authorization="2026-01-01",
    notes="Synthetic test source.",
)

# ---------------------------------------------------------------------------
# Base valid assessment fixture (synthetic test data, clearly labeled)
# ---------------------------------------------------------------------------
BASE_ASSESSMENT = {
    "quality_assessment_id": "QA-001",
    "batch_id": "BATCH-001",
    "medicine_id": "MED-001",
    "medicine_name": "Test Medicine",
    "laboratory_or_qc_provider": "Authorized QC Lab",
    "provider_authorization_status": "authorized",
    "assessment_date": "2026-11-01T11:00:00Z",
    "assessment_method": "HPLC assay",
    "test_reference": "TR-001",
    "assessment_result": "spoiled",
    "outcome_classification": "CONFIRMED_SPOILAGE",
    "verification_status": "verified",
    "evidence_reference": "QC-REPORT-001",
    "reviewer_id": "REVIEWER-001",
    "dataset_source": "synthetic_test_fixture",
    "provenance_reference": "PROV-001",
}

# T1: Valid CONFIRMED_SPOILAGE assessment
r1 = validate_quality_assessment(dict(BASE_ASSESSMENT), source_registry=src_reg)
record("T1 Valid CONFIRMED_SPOILAGE", "PASS" if r1["valid"] and r1["outcome_classification"] == OUTCOME_CONFIRMED_SPOILAGE else "FAIL", f"issues={r1['issues']}")

# T2: Valid CONFIRMED_NO_SPOILAGE assessment
rec2 = dict(BASE_ASSESSMENT)
rec2["quality_assessment_id"] = "QA-002"
rec2["assessment_result"] = "not_spoiled"
rec2["outcome_classification"] = OUTCOME_CONFIRMED_NO_SPOILAGE
rec2["evidence_reference"] = "QC-REPORT-002"
r2 = validate_quality_assessment(rec2, source_registry=src_reg)
record("T2 Valid CONFIRMED_NO_SPOILAGE", "PASS" if r2["valid"] and r2["outcome_classification"] == OUTCOME_CONFIRMED_NO_SPOILAGE else "FAIL", f"issues={r2['issues']}")

# T3: INCONCLUSIVE outcome (missing assessment result but verified status)
rec3 = dict(BASE_ASSESSMENT)
rec3["quality_assessment_id"] = "QA-003"
rec3["assessment_result"] = ""
rec3["outcome_classification"] = OUTCOME_INCONCLUSIVE
rec3["evidence_reference"] = ""
r3 = validate_quality_assessment(rec3, source_registry=src_reg)
# INCONCLUSIVE does not require evidence fields, so it can still be valid
record("T3 INCONCLUSIVE outcome", "PASS" if r3["valid"] and r3["outcome_classification"] == OUTCOME_INCONCLUSIVE else "FAIL", f"issues={r3['issues']}")

# T4: NOT_ASSESSED outcome
rec4 = dict(BASE_ASSESSMENT)
rec4["quality_assessment_id"] = "QA-004"
rec4["outcome_classification"] = OUTCOME_NOT_ASSESSED
rec4["evidence_reference"] = ""
rec4["verification_status"] = "pending"
r4 = validate_quality_assessment(rec4, source_registry=src_reg)
record("T4 NOT_ASSESSED outcome", "PASS" if r4["valid"] and r4["outcome_classification"] == OUTCOME_NOT_ASSESSED else "FAIL", f"issues={r4['issues']}")

# T5: Missing quality evidence (CONFIRMED_SPOILAGE without evidence_reference)
rec5 = dict(BASE_ASSESSMENT)
rec5["quality_assessment_id"] = "QA-005"
rec5["evidence_reference"] = ""
r5 = validate_quality_assessment(rec5, source_registry=src_reg)
record("T5 Missing quality evidence", "PASS" if not r5["valid"] and any("evidence_reference" in i for i in r5["issues"]) else "FAIL", f"issues={r5['issues']}")

# T6: Unauthorized provider
rec6 = dict(BASE_ASSESSMENT)
rec6["quality_assessment_id"] = "QA-006"
rec6["laboratory_or_qc_provider"] = "Unverified Lab"
rec6["provider_authorization_status"] = "not_authorized"
r6 = validate_quality_assessment(rec6, source_registry=src_reg)
record("T6 Unauthorized provider", "PASS" if not r6["valid"] and any("provider_not_authorized" in i for i in r6["issues"]) else "FAIL", f"issues={r6['issues']}")

# T7: Invalid assessment date
rec7 = dict(BASE_ASSESSMENT)
rec7["quality_assessment_id"] = "QA-007"
rec7["assessment_date"] = "not-a-date"
r7 = validate_quality_assessment(rec7, source_registry=src_reg)
record("T7 Invalid assessment date", "PASS" if not r7["valid"] and any("timestamp" in i for i in r7["issues"]) else "FAIL", f"issues={r7['issues']}")

# T8: Duplicate assessment ID (dataset level)
recs_dup = [
    dict(BASE_ASSESSMENT),
    dict(BASE_ASSESSMENT, batch_id="BATCH-002", quality_assessment_id="QA-001"),
]
r8 = validate_quality_assessment_dataset(recs_dup, metadata={"classification": "REAL_VERIFIED", "dataset_name": "test_ds"}, source_registry=src_reg, provenance_tracker=prov_reg)
record("T8 Duplicate assessment ID", "PASS" if r8["duplicate_assessment_ids"] == 1 else "FAIL", f"dups={r8['duplicate_assessment_ids']}")

# T9: Conflicting assessment outcomes for same batch
recs_conflict = [
    dict(BASE_ASSESSMENT, quality_assessment_id="QA-009a", outcome_classification=OUTCOME_CONFIRMED_SPOILAGE),
    dict(BASE_ASSESSMENT, quality_assessment_id="QA-009b", outcome_classification=OUTCOME_CONFIRMED_NO_SPOILAGE),
]
r9 = validate_quality_assessment_dataset(recs_conflict, metadata={"classification": "REAL_VERIFIED", "dataset_name": "test_ds"}, source_registry=src_reg, provenance_tracker=prov_reg)
record("T9 Conflicting assessment outcomes", "PASS" if r9["conflicting_outcomes"] == 1 else "FAIL", f"conflicts={r9['conflicting_outcomes']}")

# T10: Synthetic record falsely declared REAL_VERIFIED (no QC provider)
rec10 = dict(BASE_ASSESSMENT)
rec10["quality_assessment_id"] = "QA-010"
rec10["laboratory_or_qc_provider"] = ""
rec10["provider_authorization_status"] = "not_authorized"
r10 = validate_quality_assessment_dataset([rec10], metadata={"classification": "REAL_VERIFIED", "dataset_name": "test_ds"}, source_registry=src_reg, provenance_tracker=prov_reg)
record("T10 Synthetic falsely REAL_VERIFIED", "PASS" if r10["synthetic_misclassified_as_real_verified"] or not r10["valid"] else "FAIL", f"valid={r10['valid']}, synthetic_misclassified={r10['synthetic_misclassified_as_real_verified']}")

# T11: Missing batch ID
rec11 = dict(BASE_ASSESSMENT)
rec11["quality_assessment_id"] = "QA-011"
rec11["batch_id"] = ""
r11 = validate_quality_assessment(rec11, source_registry=src_reg)
record("T11 Missing batch ID", "PASS" if not r11["valid"] and any("batch_identifier" in i for i in r11["issues"]) else "FAIL", f"issues={r11['issues']}")

# T12: Missing verification reference (evidence_reference) for confirmed outcome
rec12 = dict(BASE_ASSESSMENT)
rec12["quality_assessment_id"] = "QA-012"
rec12["evidence_reference"] = ""
r12 = validate_quality_assessment(rec12, source_registry=src_reg)
record("T12 Missing verification reference", "PASS" if not r12["valid"] and any("evidence_reference" in i for i in r12["issues"]) else "FAIL", f"issues={r12['issues']}")

# T13: Environmental excursion without QC evidence (temperature out of range but no lab evidence)
rec13 = dict(BASE_ASSESSMENT)
rec13["quality_assessment_id"] = "QA-013"
rec13["outcome_classification"] = OUTCOME_CONFIRMED_SPOILAGE
rec13["evidence_reference"] = ""
rec13["verification_status"] = "pending"
# temperature excursion present but no QC evidence -> must NOT be confirmed
r13 = validate_quality_assessment(rec13, source_registry=src_reg)
record("T13 Environmental excursion without QC evidence", "PASS" if not r13["valid"] and not r13["evidence_satisfied"] else "FAIL", f"issues={r13['issues']}, evidence_satisfied={r13['evidence_satisfied']}")

# T14: Audit history preservation (multiple validations recorded)
before_count = len(prov_reg.list_provenance())
r14 = validate_quality_assessment_dataset([dict(BASE_ASSESSMENT, quality_assessment_id="QA-014")], metadata={"classification": "REAL_VERIFIED", "dataset_name": "test_ds"}, source_registry=src_reg, provenance_tracker=prov_reg)
after_count = len(prov_reg.list_provenance())
record("T14 Audit history preservation", "PASS" if after_count > before_count and r14["provenance_recorded"] is not None else "FAIL", f"before={before_count}, after={after_count}")

# classify_outcome_from_evidence helper tests
co1 = classify_outcome_from_evidence("spoiled", "verified", "QC-001", True)
record("T15 classify_outcome_from_evidence spoiled", "PASS" if co1 == OUTCOME_CONFIRMED_SPOILAGE else "FAIL", f"result={co1}")

co2 = classify_outcome_from_evidence("not_spoiled", "verified", "QC-002", True)
record("T16 classify_outcome_from_evidence not_spoiled", "PASS" if co2 == OUTCOME_CONFIRMED_NO_SPOILAGE else "FAIL", f"result={co2}")

co3 = classify_outcome_from_evidence("spoiled", "verified", "QC-003", False)
record("T17 classify_outcome_from_evidence unauthorized", "PASS" if co3 == OUTCOME_NOT_ASSESSED else "FAIL", f"result={co3}")

co4 = classify_outcome_from_evidence("", "pending", "", True)
record("T18 classify_outcome_from_evidence no evidence", "PASS" if co4 == OUTCOME_NOT_ASSESSED else "FAIL", f"result={co4}")

# Audit summary
summary = get_audit_summary([r1, r2, r3, r4])
record("T19 Audit summary", "PASS" if "total_assessments" in summary and "outcome_distribution" in summary else "FAIL", f"keys={list(summary.keys())}")

# Schema reuse check
from backend.spoilage.datasets.acquisition import (
    REQUIRED_ASSESSMENT_FIELDS, EVIDENCE_FIELDS, VALID_OUTCOME_CLASSIFICATIONS,
)
record("T20 Schema exports", "PASS" if "quality_assessment_id" in REQUIRED_ASSESSMENT_FIELDS and OUTCOME_CONFIRMED_SPOILAGE in VALID_OUTCOME_CLASSIFICATIONS else "FAIL", f"fields={len(REQUIRED_ASSESSMENT_FIELDS)}")

shutil.rmtree(tmpdir)

print("\n=== SUMMARY ===")
passed = sum(1 for _, s, _ in RESULTS if s == "PASS")
failed = sum(1 for _, s, _ in RESULTS if s == "FAIL")
print(f"PASS: {passed}, FAIL: {failed}, TOTAL: {len(RESULTS)}")
