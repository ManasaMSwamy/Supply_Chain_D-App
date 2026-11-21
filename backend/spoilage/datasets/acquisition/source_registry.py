"""Source registry for PharmaTrack real-world data acquisition.

Maintains a registry of authorized data sources. No partner organizations
are invented and no authorization is claimed unless explicitly recorded.
"""

import json
import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATASETS_DIR = os.path.dirname(BASE_DIR)
SOURCE_REGISTRY_PATH = os.path.join(DATASETS_DIR, "source_registry.json")

VALID_SOURCE_CATEGORIES = {
    "laboratory",
    "quality_control",
    "pharmaceutical_manufacturer",
    "distributor",
    "hospital",
    "regulatory_agency",
    "academic_institution",
    "other",
}

VALID_AUTHORIZATION_STATUS = {"authorized", "pending", "revoked", "not_authorized"}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _load_registry(path: str) -> Dict[str, Any]:
    if not os.path.exists(path):
        return {"sources": []}
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:  # noqa: BLE001
        return {"sources": []}


def _save_registry(path: str, registry: Dict[str, Any]) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(registry, f, indent=2)


class SourceRegistry:
    """Registry of authorized data sources for acquisition."""

    def __init__(self, registry_path: Optional[str] = None):
        self.registry_path = registry_path or SOURCE_REGISTRY_PATH
        self._registry = _load_registry(self.registry_path)

    def _persist(self) -> None:
        _save_registry(self.registry_path, self._registry)

    def _source_exists(self, name: str) -> bool:
        return any(s.get("name") == name for s in self._registry.get("sources", []))

    def register_source(
        self,
        name: str,
        source_category: str,
        authorization_status: str,
        data_collection_method: str,
        verification_capabilities: List[str],
        date_of_authorization: Optional[str] = None,
        data_usage_restrictions: Optional[str] = None,
        notes: Optional[str] = None,
        overwrite: bool = False,
    ) -> Dict[str, Any]:
        """Register a data source.

        Does not claim authorization exists unless explicitly provided.
        """
        if source_category not in VALID_SOURCE_CATEGORIES:
            return {
                "status": "rejected",
                "reason": "invalid_source_category",
                "valid_categories": sorted(VALID_SOURCE_CATEGORIES),
            }

        if authorization_status not in VALID_AUTHORIZATION_STATUS:
            return {
                "status": "rejected",
                "reason": "invalid_authorization_status",
                "valid_statuses": sorted(VALID_AUTHORIZATION_STATUS),
            }

        if self._source_exists(name) and not overwrite:
            return {
                "status": "rejected",
                "reason": "source_exists",
                "source_name": name,
                "message": "Use overwrite=True to replace existing source.",
            }

        source: Dict[str, Any] = {
            "name": name,
            "source_category": source_category,
            "authorization_status": authorization_status,
            "data_collection_method": data_collection_method,
            "verification_capabilities": verification_capabilities,
            "date_of_authorization": date_of_authorization,
            "data_usage_restrictions": data_usage_restrictions,
            "registered_at": _now_iso(),
            "notes": notes,
        }

        self._registry.setdefault("sources", [])
        if self._source_exists(name):
            self._registry["sources"] = [
                source if s.get("name") == name else s
                for s in self._registry["sources"]
            ]
        else:
            self._registry["sources"].append(source)

        self._persist()
        return {
            "status": "registered",
            "source_name": name,
            "authorization_status": authorization_status,
            "is_authorized": authorization_status == "authorized",
        }

    def list_sources(self) -> List[Dict[str, Any]]:
        return list(self._registry.get("sources", []))

    def get_source(self, name: str) -> Optional[Dict[str, Any]]:
        for s in self._registry.get("sources", []):
            if s.get("name") == name:
                return s
        return None

    def is_authorized(self, name: str) -> bool:
        source = self.get_source(name)
        if not source:
            return False
        return source.get("authorization_status") == "authorized"

    def verify_source_for_acquisition(self, name: str) -> Dict[str, Any]:
        """Return whether a source is cleared to supply REAL_VERIFIED data."""
        source = self.get_source(name)
        if not source:
            return {
                "cleared": False,
                "reason": "source_not_registered",
                "source_name": name,
            }
        if source.get("authorization_status") != "authorized":
            return {
                "cleared": False,
                "reason": "source_not_authorized",
                "source_name": name,
                "authorization_status": source.get("authorization_status"),
            }
        return {
            "cleared": True,
            "source_name": name,
            "source_category": source.get("source_category"),
            "verification_capabilities": source.get("verification_capabilities", []),
        }
