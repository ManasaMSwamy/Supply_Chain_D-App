"""Provenance tracker for PharmaTrack real-world data acquisition.

Tracks dataset source, collection metadata, and quality-control evidence
for every ingested record. No patient-identifying information is stored.
"""

import json
import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATASETS_DIR = os.path.dirname(BASE_DIR)
PROVENANCE_REGISTRY_PATH = os.path.join(DATASETS_DIR, "provenance_registry.json")


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _load_provenance(path: str) -> Dict[str, Any]:
    if not os.path.exists(path):
        return {"provenance_records": []}
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:  # noqa: BLE001
        return {"provenance_records": []}


def _save_provenance(path: str, prov: Dict[str, Any]) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(prov, f, indent=2)


class ProvenanceTracker:
    """Tracks provenance and quality-control evidence for acquired datasets."""

    def __init__(self, provenance_path: Optional[str] = None):
        self.provenance_path = provenance_path or PROVENANCE_REGISTRY_PATH
        self._prov = _load_provenance(self.provenance_path)

    def _persist(self) -> None:
        _save_provenance(self.provenance_path, self._prov)

    def _persist(self) -> None:
        _save_provenance(self.provenance_path, self._prov)

    def record_provenance(
        self,
        dataset_name: str,
        source_organization: str,
        source_category: str,
        collection_method: str,
        collection_date: Optional[str],
        verification_method: Optional[str],
        label_verification_status: str,
        ingestion_timestamp: Optional[str] = None,
        dataset_version: Optional[str] = None,
        source_record_reference: Optional[str] = None,
        consent_or_authorization_status: Optional[str] = None,
        quality_control_report_ids: Optional[List[str]] = None,
        notes: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Record provenance metadata for a dataset."""
        record: Dict[str, Any] = {
            "dataset_name": dataset_name,
            "source_organization": source_organization,
            "source_category": source_category,
            "collection_method": collection_method,
            "collection_date": collection_date,
            "verification_method": verification_method,
            "label_verification_status": label_verification_status,
            "ingestion_timestamp": ingestion_timestamp or _now_iso(),
            "dataset_version": dataset_version,
            "source_record_reference": source_record_reference,
            "consent_or_authorization_status": consent_or_authorization_status,
            "quality_control_report_ids": quality_control_report_ids or [],
            "recorded_at": _now_iso(),
            "notes": notes,
        }

        self._prov.setdefault("provenance_records", [])
        self._prov["provenance_records"].append(record)
        self._persist()
        return {
            "status": "recorded",
            "dataset_name": dataset_name,
            "ingestion_timestamp": record["ingestion_timestamp"],
        }

    def get_provenance_for_dataset(self, dataset_name: str) -> List[Dict[str, Any]]:
        return [
            r
            for r in self._prov.get("provenance_records", [])
            if r.get("dataset_name") == dataset_name
        ]

    def list_provenance(self) -> List[Dict[str, Any]]:
        return list(self._prov.get("provenance_records", []))

    def verify_label_verification(self, dataset_name: str) -> Dict[str, Any]:
        """Check whether a dataset's labels are verified."""
        records = self.get_provenance_for_dataset(dataset_name)
        if not records:
            return {
                "dataset_name": dataset_name,
                "verified": False,
                "reason": "no_provenance_record",
            }
        latest = records[-1]
        status = latest.get("label_verification_status")
        return {
            "dataset_name": dataset_name,
            "verified": status == "verified",
            "label_verification_status": status,
            "verification_method": latest.get("verification_method"),
            "source_organization": latest.get("source_organization"),
            "ingestion_timestamp": latest.get("ingestion_timestamp"),
        }
