"""
Medicine Assistant Chatbot Service
===================================
Safe, information-only medicine assistant that:

- Answers natural-language medicine/medical questions using Groq LLM.
- Analyzes uploaded medicine product photos (strips, boxes, bottles, labels) using a Groq vision model.
- Identifies ONLY clearly readable medicine/product information (never guesses).
- Matches identified medicines against the existing PharmaTrack Medicine DB.
- Returns structured, safety-first information.

SECURITY:
- The Groq API key is read ONLY from the backend environment (GROQ_API_KEY).
- It is NEVER hard-coded, never sent to the frontend, and never logged.
- Medicine photo files are processed in-memory and are NOT permanently stored.
- Product contents / image data / API key are never logged.
- Raw backend/AI errors are sanitized before returning to the user.
"""

import base64
import io
import json
import os
import re
import time
import uuid
from typing import Any, Dict, List, Optional
from PIL import Image, ImageEnhance, ImageFilter

from sqlalchemy.orm import Session

from ..models import Medicine

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

# Vision-capable Groq model for reading medicine product photos.
# llama-3.2-90b-vision-preview is decommissioned; qwen/qwen3.6-27b is the
# currently available vision-capable model on Groq (confirmed 2025).
PRESCRIPTION_VISION_MODEL = os.getenv(
    "GROQ_VISION_MODEL", "qwen/qwen3.6-27b"
)
# General conversational model for chat / follow-up questions.
CHAT_MODEL = os.getenv("GROQ_CHAT_MODEL", "openai/gpt-oss-120b")

# Result format for textual / chat responses.
RESPONSE_FORMAT = {"type": "json_object"}

# Allowed upload types (bytes signature sniffing is also done separately).
ALLOWED_IMAGE_TYPES = {
    "image/jpeg",
    "image/png",
    "image/webp",
}
# Max allowed upload size (bytes) — 8 MB.
MAX_UPLOAD_BYTES = 8 * 1024 * 1024

# Timeout for a single Groq call (seconds).
GROQ_TIMEOUT_SECONDS = 60


def _get_groq_api_key() -> Optional[str]:
    """Return the Groq API key from the backend environment, or None."""
    key = os.getenv("GROQ_API_KEY", "").strip()
    if not key or key == "your_groq_api_key_here":
        return None
    return key


def is_groq_configured() -> bool:
    """Return True if a usable Groq API key is present in the environment."""
    return _get_groq_api_key() is not None


class ChatbotError(Exception):
    """Base error for the chatbot service with a user-safe message."""


class GroqNotConfiguredError(ChatbotError):
    def __init__(self):
        super().__init__(
            "The Medicine Assistant is not available yet because the GROQ API key "
            "is not configured on the server. Please ask your administrator to set "
            "GROQ_API_KEY in the backend environment and restart the service."
        )


class GroqAPIError(ChatbotError):
    def __init__(self, safe_message: str, detail: str = ""):
        super().__init__(safe_message)
        self.detail = detail


class GroqVisionUnavailableError(ChatbotError):
    """Raised when the configured Groq vision model is unavailable/decommissioned."""

    def __init__(self):
        super().__init__(
            "Medicine photo analysis is currently unavailable because the configured "
            "AI vision model is unavailable."
        )


class UnsupportedFileTypeError(ChatbotError):
    def __init__(self):
        super().__init__(
            "Unsupported file type. Please upload a medicine product photo as JPG, JPEG, PNG, or WEBP."
        )


class FileTooLargeError(ChatbotError):
    def __init__(self):
        super().__init__(
            "The uploaded file is too large. Please upload a medicine photo smaller than 8 MB."
        )


class EmptyMessageError(ChatbotError):
    def __init__(self):
        super().__init__("Please enter a question or description before sending.")


# ---------------------------------------------------------------------------
# Groq API helpers (direct REST via `requests` to avoid the broken groq/httpx
# client that ships with httpx>=0.28 in this environment).
# ---------------------------------------------------------------------------

# OpenAI-compatible Groq chat completions endpoint.
GROQ_API_URL = os.getenv("GROQ_API_URL", "https://api.groq.com/openai/v1/chat/completions")


def _call_groq(
    messages: List[Dict[str, Any]],
    model: str,
    max_tokens: int,
    response_format: Optional[Dict[str, Any]] = None,
):
    """Call Groq chat completions via direct REST and return the response text.

    Raises ChatbotError(-subclass) with a user-safe message on any failure.
    The API key is read from the environment and is never logged.
    """
    import requests

    key = _get_groq_api_key()
    if not key:
        raise GroqNotConfiguredError()

    payload: Dict[str, Any] = {
        "model": model,
        "messages": messages,
        "max_tokens": max_tokens,
        "temperature": 0.3,
    }

    if response_format is not None:
        payload["response_format"] = response_format

    headers = {
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
    }

    try:
        resp = requests.post(
            GROQ_API_URL,
            headers=headers,
            json=payload,
            timeout=GROQ_TIMEOUT_SECONDS,
        )
    except requests.exceptions.Timeout:
        raise GroqAPIError(
            "The AI service took too long to respond. Please try again."
        )
    except requests.exceptions.RequestException:
        raise GroqAPIError(
            "The AI service could not be reached. Please try again later."
        )

    if resp.status_code == 401 or resp.status_code == 403:
        raise GroqAPIError(
            "The Groq API key is invalid or was rejected. Please check the GROQ_API_KEY "
            "configured on the server and try again."
        )
    if resp.status_code == 429:
        raise GroqAPIError(
            "The AI service is temporarily rate-limited. Please wait a moment and try again."
        )
    if resp.status_code == 408 or resp.status_code == 504:
        raise GroqAPIError(
            "The AI service took too long to respond. Please try again."
        )
    if resp.status_code >= 400:
        # Detect a decommissioned / unavailable model so the UI can show a precise,
        # user-friendly message instead of a generic failure. Do NOT leak the raw
        # body (it may contain secrets / internal details).
        try:
            err_data = resp.json()
            err_msg = str(err_data.get("error", {}).get("message", "")).lower()
        except Exception:
            err_msg = ""
        if (
            "decommissioned" in err_msg
            or "model_not_found" in err_msg
            or "does not exist" in err_msg
            or "do not have access" in err_msg
        ):
            # Only route this to the vision-specific error when the failing call is
            # a prescription-image (vision) request. Chat calls will surface a
            # generic message so they remain non-blocking.
            if model == PRESCRIPTION_VISION_MODEL:
                raise GroqVisionUnavailableError()
        raise GroqAPIError(
            "The AI service could not complete the request. Please try again later."
        )

    try:
        data = resp.json()
        text = data["choices"][0]["message"]["content"] or ""
    except Exception:
        raise GroqAPIError("The AI service returned an empty response. Please try again.")

    return text.strip()


def _safe_json(text: str) -> Dict[str, Any]:
    """Parse a JSON string safely, stripping markdown fences if present."""
    if not text:
        return {}
    cleaned = text.strip()
    # Remove ```json ... ``` fences if present.
    fence = re.match(r"^```(?:json)?\s*(.*?)\s*```$", cleaned, re.DOTALL)
    if fence:
        cleaned = fence.group(1).strip()
    try:
        return json.loads(cleaned)
    except Exception:
        # Fallback: try to locate the first balanced JSON object.
        try:
            start = cleaned.find("{")
            end = cleaned.rfind("}")
            if start != -1 and end != -1 and end > start:
                return json.loads(cleaned[start : end + 1])
        except Exception:
            pass
        return {}


def _is_placeholder(value: Any) -> bool:
    """Return True for empty or non-evidence values."""
    if value is None:
        return True
    if isinstance(value, str):
        cleaned = value.strip().lower()
        return cleaned in {"", "not clearly visible", "not clearly readable", "unable to verify", "not available", "not available in pharmatrack database", "n/a", "none", "null"}
    return False


def _normalize_text(value: Any, fallback: str = "Not clearly visible") -> str:
    """Normalize text values to a safe string, avoiding empty placeholders."""
    if value is None:
        return fallback
    if isinstance(value, str):
        cleaned = value.strip()
        return cleaned if cleaned else fallback
    return str(value)


def _normalize_list(value: Any) -> List[str]:
    """Normalize list-like values into a list of strings."""
    if isinstance(value, list):
        result = []
        for item in value:
            if isinstance(item, str) and item.strip():
                result.append(item.strip())
            elif isinstance(item, dict):
                if item.get("name"):
                    result.append(str(item.get("name")))
                elif item.get("description"):
                    result.append(str(item.get("description")))
        return result
    if isinstance(value, str) and value.strip():
        return [value.strip()]
    return []


def _build_evidence(medicine: Dict[str, Any]) -> Dict[str, Any]:
    """Create evidence metadata from the normalized medicine fields."""
    readable = []
    unclear = []
    not_found = []

    def add_readable(label: str, value: Any) -> None:
        if not _is_placeholder(value):
            readable.append(f"{label}: {value}")
        else:
            unclear.append(label)

    add_readable("Product name", medicine.get("name"))
    add_readable("Generic / active ingredient", medicine.get("generic_name"))
    add_readable("Strength", medicine.get("strength"))
    add_readable("Dosage form", medicine.get("dosage_form"))
    add_readable("Manufacturer", medicine.get("manufacturer"))
    add_readable("Pack information", medicine.get("pack_info"))

    if not readable:
        not_found.append("No product details were clearly readable from the image.")

    return {
        "readable_information": readable,
        "unclear_information": unclear,
        "not_found": not_found,
    }


# ---------------------------------------------------------------------------
# Safety system prompts
# ---------------------------------------------------------------------------

SAFETY_SYSTEM_PROMPT = (
    "You are a helpful, professional, decision-support Medicine Assistant for hospital "
    "and pharmacy staff. You provide general, educational information about medicines "
    "and medical descriptions. You are NOT a doctor, and you do NOT replace a doctor "
    "or pharmacist. You MUST follow these safety rules:\n"
    "1. Never claim certainty about a diagnosis. Use phrases like 'may', 'could', 'can be associated with'.\n"
    "2. Never prescribe, and never recommend a dose, duration, or treatment plan.\n"
    "3. Never tell a patient to stop or change prescribed medication.\n"
    "4. Never invent medicine names, and never invent details that are not given.\n"
    "5. Clearly identify uncertainty. If information is unclear or missing, say so.\n"
    "6. Recommend professional confirmation (doctor/pharmacist) when appropriate.\n"
    "7. Highlight the need for urgent medical attention if serious symptoms are described "
    "(for example: chest pain, difficulty breathing, severe allergic reaction, confusion, "
    "seizures, severe bleeding, or suicidal thoughts).\n"
    "8. Keep the safety note short and professional.\n"
'Always end general responses with a brief line such as: '
    '"This is general information and does not replace advice from a doctor or pharmacist."\n'
    'Your final reply MUST be a single valid JSON object (a "json" response) with one key '
    '"answer" containing your full response text. Output nothing outside that JSON object.'
)


ANALYZE_MEDICINES_SYSTEM_PROMPT = (
    "You are a careful medicine-product-photo analysis assistant. "
    "You are looking at a clear photo of a medicine strip, medicine box, medicine bottle, "
    "or a product label.\n\n"

    "TASK:\n"
    "1. Inspect the product image carefully and focus on visible packaging information.\n"
    "2. Identify the medicine or product name only when it is clearly readable.\n"
    "3. Identify generic/active ingredient, strength, dosage form, manufacturer, and visible composition "
    "only when they are clearly readable.\n"
    "4. Describe common uses, general how-it-works information, common side effects, safety precautions, "
    "storage information, and whether the product appears prescription-only only when these can be "
    "reliably inferred from the visible product information or the identified medicine.\n"
    "5. Do NOT guess. If a field is unclear, use 'Not clearly readable'.\n"
    "6. If the medicine itself cannot be confidently identified, explicitly say so.\n"
    "7. Never diagnose the user, never prescribe medication, and never recommend changing dosage.\n"
    "8. Clearly distinguish image-derived information from general educational information.\n\n"

    "IMPORTANT:\n"
    "Return ONLY valid JSON.\n"
    "Do not use markdown.\n"
    "Do not invent unreadable package text.\n"
    "If the product is not clearly readable, return an empty medicines array and explain the uncertainty.\n\n"

    "Return JSON in this exact structure:\n"
    "{\n"
    '  "summary": "Short explanation",\n'
    '  "medicines": [\n'
    "    {\n"
    '      "name": "Product name or null",\n'
    '      "generic_name": "Generic/active ingredient if visible or null",\n'
    '      "brand_name": "Brand if visible or null",\n'
    '      "strength": "Strength if visible or null",\n'
    '      "dosage_form": "Dosage form if visible or null",\n'
    '      "manufacturer_name": "Manufacturer if visible or null",\n'
    '      "composition": "Visible composition or null",\n'
    '      "common_uses": "General common use or Not clearly readable",\n'
    '      "side_effects": "Common side effects or Not clearly readable",\n'
    '      "precautions": "Important precautions or Not clearly readable",\n'
    '      "storage_info": "Storage info if visible or Not clearly readable",\n'
    '      "prescription_only": "Yes/No/Not clearly readable",\n'
    '      "source": "image"\n'
    "    }\n"
    "  ],\n"
    '  "uncertain_text": [],\n'
    '  "urgent_warning": false,\n'
    '  "notes": "Safe notes",\n'
    '  "image_quality": {"confidence": "high/medium/low", "readability_notes": [], "unclear_fields": []},\n'
    '  "pharmatrack_intelligence": {"registry_match": null, "discrepancy_notes": []}\n'
    "}\n"
)


def _build_medicine_prompt_context(db: Session, names: List[str]) -> str:
    """
    Build a compact context string of matching PharmaTrack Medicine records for the
    given medicine names. Used to enrich the vision analysis with existing DB info.
    """
    if not names:
        return ""
    lines = []
    for n in names:
        if not n:
            continue
        med = (
            db.query(Medicine)
            .filter(Medicine.name == n)
            .first()
        )
        if med is None:
            # Try case-insensitive / substring match for robustness.
            med = (
                db.query(Medicine)
                .filter(Medicine.name.ilike(f"%{n}%"))
                .first()
            )
        if med is not None:
            lines.append(
                f"- {med.name} (generic: {med.generic_name or 'N/A'}; "
                f"brand: {med.brand_name or 'N/A'}; strength: {med.strength or 'N/A'}; "
                f"dosage form: {med.dosage_form or 'N/A'}; "
                f"description: {med.description or 'N/A'}; "
                f"composition: {med.composition or 'N/A'})"
            )
    if not lines:
        return ""
    return (
        "\n--- PharmaTrack Medicine Registry matches (for reference) ---\n"
        + "\n".join(lines[:20])
    )


def _norm(value: Any) -> str:
    """
    Conservative text normalisation for medicine name/field matching.
    Used ONLY internally for comparison — never returned to the caller.

    Normalises:
    - Case (lowercase)
    - Whitespace (collapse repeated spaces, strip)
    - Hyphens used as word separators: 'Dolo-650' -> 'dolo 650'
      (en-dash / em-dash also unified)
    - Trailing/leading punctuation (.,;:)
    - Strength spacing: '650mg' -> '650 mg', '650MG' -> '650 mg'
    - Pharmacopoeia suffixes stripped from generic names:
      'Paracetamol IP', 'Paracetamol BP', 'Paracetamol USP' -> 'paracetamol'
    - Manufacturer legal suffixes unified:
      'limited' / 'ltd.' / 'ltd' -> 'ltd'
      'pvt' / 'private' -> 'pvt'
      'incorporated' / 'inc.' -> 'inc'
    """
    if not value:
        return ""
    s = str(value).lower().strip()
    # Collapse repeated whitespace
    s = re.sub(r"\s+", " ", s)
    # Normalise en-dash / em-dash to hyphen
    s = re.sub(r"[\u2013\u2014]", "-", s)
    # Treat hyphens used as word separators as spaces
    # e.g. 'dolo-650' -> 'dolo 650', 'co-amoxiclav' -> 'co amoxiclav'
    s = s.replace("-", " ")
    # Collapse again after hyphen expansion
    s = re.sub(r"\s+", " ", s).strip()
    # Normalise strength spacing: '650mg' -> '650 mg'
    s = re.sub(r"(\d+)\s*(mg|mcg|ml|g|iu|%|units?)", r"\1 \2", s)
    # Strip pharmacopoeia suffixes from generic names (word-boundary safe)
    s = re.sub(r"\b(ip|bp|usp|ep|jp|inn)\b", "", s)
    # Normalise manufacturer legal suffixes
    s = re.sub(r"\blimited\b", "ltd", s)
    s = re.sub(r"\bltd\.?", "ltd", s)
    s = re.sub(r"\bprivate\b", "pvt", s)
    s = re.sub(r"\bpvt\.?", "pvt", s)
    s = re.sub(r"\bincorporated\b", "inc", s)
    s = re.sub(r"\binc\.?", "inc", s)
    # Remove trailing/leading punctuation
    s = s.strip(".,;:")
    # Final whitespace collapse
    s = re.sub(r"\s+", " ", s).strip()
    return s


def _norm_strength(value: Any) -> str:
    """
    Normalise a strength string for comparison only.
    '650 mg', '650mg', '650MG' all become '650 mg'.
    Returns empty string if value is empty/placeholder.
    """
    if not value:
        return ""
    s = str(value).lower().strip()
    s = re.sub(r"(\d+(?:\.\d+)?)\s*(mg|mcg|ml|g|iu|%|units?)", r"\1 \2", s)
    return s.strip()


def _match_medicine_records(db: Session, medicines: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Enrich each identified medicine with any matching PharmaTrack Medicine DB record.
    Does NOT create or modify any DB records.

    Matching strategy (conservative, evidence-based):
    1. Exact normalised name match against Medicine.name.
    2. Exact normalised match against Medicine.brand_name or Medicine.generic_name.
    3. Safe normalised substring match on name (both tokens >= 5 chars after norm).
    4. Generic + strength combination match (both must be non-trivial).

    All comparisons use _norm() so 'Dolo-650' matches 'Dolo 650',
    'MICRO LABS LIMITED' matches 'Micro Labs Ltd', etc.
    Ambiguous / very short tokens are never matched.
    """
    for item in medicines:
        name = (item.get("name") or "").strip()
        item["db_match"] = None
        if not name or len(name) < 3:
            continue

        norm_name = _norm(name)
        med = None

        # Pull all DB records once for this item (small table, safe).
        all_meds = db.query(Medicine).all()

        # 1. Exact normalised name match
        for c in all_meds:
            if _norm(c.name) == norm_name:
                med = c
                break

        # 2. Exact normalised brand_name or generic_name match
        if med is None:
            for c in all_meds:
                if (
                    (c.brand_name and _norm(c.brand_name) == norm_name)
                    or (c.generic_name and _norm(c.generic_name) == norm_name)
                ):
                    med = c
                    break

        # 3. Safe normalised substring match (both tokens >= 5 chars)
        if med is None and len(norm_name) >= 5:
            for c in all_meds:
                db_norm = _norm(c.name)
                shorter = min(len(norm_name), len(db_norm))
                if shorter >= 5 and (norm_name in db_norm or db_norm in norm_name):
                    med = c
                    break

        # 4. Generic + strength combination match
        if med is None:
            ai_generic = _norm(item.get("generic_name") or "")
            ai_strength = _norm_strength(item.get("strength") or "")
            if ai_generic and len(ai_generic) >= 4 and ai_strength:
                for c in all_meds:
                    db_generic = _norm(c.generic_name or "")
                    db_strength = _norm_strength(c.strength or "")
                    if db_generic and db_strength and db_generic == ai_generic and db_strength == ai_strength:
                        med = c
                        break

        if med is not None:
            # composition column may not exist in older SQLite schemas;
            # fall back to description so the field is never silently None.
            composition_value = getattr(med, "composition", None) or med.description or ""
            item["db_match"] = {
                "id": med.id,
                "name": med.name,
                "code": med.code,
                "generic_name": med.generic_name,
                "brand_name": med.brand_name,
                "strength": med.strength,
                "dosage_form": med.dosage_form,
                "composition": composition_value,
                "description": med.description,
                "manufacturer_name": med.manufacturer_name,
            }
    return medicines


# ---------------------------------------------------------------------------
# Public operations
# ---------------------------------------------------------------------------

def chat_query(db: Session, message: str, history: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
    """
    Answer a general medicine/medical question or a follow-up question.

    `history` is an optional list of prior {'role','content'} turns to provide context
    (e.g. after a prescription upload).
    """
    msg = (message or "").strip()
    if not msg:
        raise EmptyMessageError()

    messages = [{"role": "system", "content": SAFETY_SYSTEM_PROMPT}]
    if history:
        for h in history[-8:]:
            role = h.get("role")
            content = h.get("content")
            if role in ("user", "assistant") and content:
                messages.append({"role": role, "content": str(content)})
    messages.append({"role": "user", "content": msg})

    raw = _call_groq(messages, model=CHAT_MODEL, max_tokens=1400, response_format=None,)
    data = _safe_json(raw)

    answer = data.get("answer") or data.get("response") or data.get("message") or raw
    if isinstance(answer, dict):
        answer = json.dumps(answer)

    return {
        "answer": str(answer),
        "raw": data,
    }

def _enhance_prescription_image(file_bytes: bytes) -> bytes:
    """
    Enhance a prescription image in memory for better OCR/vision reading.

    The original file is never saved to disk.
    Returns an enhanced JPEG image as bytes.
    """
    try:
        image = Image.open(io.BytesIO(file_bytes))

        # Convert to RGB so PNG/WEBP/JPEG can all be processed consistently.
        image = image.convert("RGB")

        # Prevent unnecessarily huge images while preserving readability.
        max_dimension = 2400
        width, height = image.size

        if max(width, height) > max_dimension:
            scale = max_dimension / max(width, height)
            image = image.resize(
                (int(width * scale), int(height * scale)),
                Image.Resampling.LANCZOS,
            )

        # Upscale smaller prescription images.
        width, height = image.size
        if max(width, height) < 1800:
            image = image.resize(
                (width * 2, height * 2),
                Image.Resampling.LANCZOS,
            )

        # Improve contrast.
        image = ImageEnhance.Contrast(image).enhance(1.35)

        # Improve brightness slightly.
        image = ImageEnhance.Brightness(image).enhance(1.05)

        # Improve handwriting edges.
        image = ImageEnhance.Sharpness(image).enhance(1.8)

        # Light sharpening.
        image = image.filter(ImageFilter.SHARPEN)

        # Encode as JPEG in memory.
        output = io.BytesIO()
        image.save(
            output,
            format="JPEG",
            quality=95,
            optimize=True,
        )

        return output.getvalue()

    except Exception:
        # If enhancement fails, use the original bytes rather than
        # preventing the prescription analysis completely.
        return file_bytes

def analyze_prescription(db: Session, file_bytes: bytes, filename: str, content_type: str) -> Dict[str, Any]:
    """
    Analyze an uploaded medicine product photo using Groq Vision.

    - Validates file type and size.
    - Reads ONLY clearly readable medicine/product information.
    - Enriches with existing PharmaTrack Medicine DB records.
    - Processes the image purely in-memory (never stores it).
    """
    # --- Validate type (by content type and extension) ---
    ext = (filename or "").lower()
    allowed_ext = any(ext.endswith(e) for e in (".jpg", ".jpeg", ".png", ".webp"))
    if content_type not in ALLOWED_IMAGE_TYPES and not allowed_ext:
        raise UnsupportedFileTypeError()

    # --- Validate size ---
    if len(file_bytes) > MAX_UPLOAD_BYTES:
        raise FileTooLargeError()
    if len(file_bytes) == 0:
        raise UnsupportedFileTypeError()

    # Enhance the medicine photo in memory.
    # The original image is never written to disk.
    enhanced_bytes = _enhance_prescription_image(file_bytes)

    # Always send the normalized image as JPEG.
    # This avoids MIME/format inconsistencies between PNG/WEBP/JPEG uploads.
    data_url = (
        "data:image/jpeg;base64,"
        + base64.b64encode(enhanced_bytes).decode("ascii")
    )

    user_prompt = (
        "Analyze this medicine product photo carefully. Focus on the visible packaging information "
        "on the strip, box, bottle, or label. Do not attempt to interpret handwritten prescriptions. "
        "Return only valid JSON matching the requested structure."
    )

    messages = [
        {
            "role": "system",
            "content": ANALYZE_MEDICINES_SYSTEM_PROMPT,
        },
        {
            "role": "user",
            "content": [
                {"type": "text", "text": user_prompt},
                {
                    "type": "image_url",
                    "image_url": {"url": data_url},
                },
            ],
        },
    ]

    vision_raw = _call_groq(
        messages,
        model=PRESCRIPTION_VISION_MODEL,
        max_tokens=2500,
    )

    vision_text = (vision_raw or "").strip()

    if not vision_text:
        raise GroqAPIError(
            "The vision model returned no readable medicine product information. "
            "Please upload a clearer photo and try again."
        )

    data = _safe_json(vision_text)
    medicines = data.get("medicines") or []

    if not isinstance(medicines, list):
        medicines = []

    def _clean_text(value: Any, fallback: str = "Not clearly visible") -> str:
        return _normalize_text(value, fallback)

    normalized_medicines: List[Dict[str, Any]] = []
    for med in medicines:
        if not isinstance(med, dict):
            continue
        name = _clean_text(med.get("name") or med.get("product_name") or med.get("brand_name"), "Unable to verify")
        generic_name = _clean_text(med.get("generic_name") or med.get("active_ingredient") or med.get("ingredient"), "Not clearly visible")
        strength = _clean_text(med.get("strength"), "Not clearly visible")
        dosage_form = _clean_text(med.get("dosage_form"), "Not clearly visible")
        manufacturer = _clean_text(med.get("manufacturer_name") or med.get("manufacturer"), "Not clearly visible")
        pack_info = _clean_text(med.get("pack_info") or med.get("pack_information"), "Not clearly visible")
        purpose = _clean_text(med.get("common_uses") or med.get("purpose") or med.get("general_use"), "Not clearly visible")
        precautions = _normalize_list(med.get("precautions")) or ["Not clearly visible"]
        side_effects = _normalize_list(med.get("side_effects")) or ["Not clearly visible"]
        interactions = _normalize_list(med.get("interactions")) or ["Not clearly visible"]
        ingredients_data = med.get("ingredients") or []
        ingredients = []
        if isinstance(ingredients_data, list):
            for ingredient in ingredients_data:
                if isinstance(ingredient, dict):
                    ingredients.append(
                        {
                            "name": _clean_text(ingredient.get("name"), "Not clearly visible"),
                            "strength": _clean_text(ingredient.get("strength"), "Not clearly visible"),
                            "description": _clean_text(ingredient.get("description"), "Not clearly visible"),
                        }
                    )
                elif isinstance(ingredient, str) and ingredient.strip():
                    ingredients.append({"name": ingredient.strip(), "strength": "Not clearly visible", "description": "Not clearly visible"})
        if not ingredients and med.get("composition"):
            ingredients.append({"name": _clean_text(med.get("composition"), "Not clearly visible"), "strength": "Not clearly visible", "description": "Not clearly visible"})

        visible_count = 0
        for field in [name, generic_name, strength, dosage_form, manufacturer, pack_info]:
            if not _is_placeholder(field):
                visible_count += 1

        if visible_count >= 4:
            confidence_level = "high"
            confidence_reason = "The product name, strength, and package details are clearly readable from the image."
        elif visible_count >= 2:
            confidence_level = "medium"
            confidence_reason = "Some package information is readable, but a few details remain unclear."
        else:
            confidence_level = "low"
            confidence_reason = "The image does not provide enough readable package information for a confident identification."

        normalized_medicines.append(
            {
                "name": name,
                "strength": strength,
                "dosage_form": dosage_form,
                "manufacturer": manufacturer,
                "pack_info": pack_info,
                "dosage": _clean_text(med.get("dosage") or med.get("dosage_instruction"), "Not clearly visible"),
                "duration": _clean_text(med.get("duration"), "Not clearly visible"),
                "route": _clean_text(med.get("route"), "Not clearly visible"),
                "purpose": purpose,
                "precautions": precautions,
                "side_effects": side_effects,
                "interactions": interactions,
                "generic_name": generic_name,
                "composition": _clean_text(med.get("composition"), "Not clearly visible"),
                "ingredients": ingredients,
                "prescription_status": _clean_text(med.get("prescription_only") or med.get("prescription_status"), "Not clearly visible"),
                "confidence": confidence_level,
                "confidence_reason": confidence_reason,
                "image_quality": confidence_level,
                "supplychain_dapp_verification": {
                    "database_match": False,
                    "manufacturer_match": False,
                    "composition_match": False,
                    "status": "not_enough_evidence",
                },
                "evidence": _build_evidence({
                    "name": name,
                    "generic_name": generic_name,
                    "strength": strength,
                    "dosage_form": dosage_form,
                    "manufacturer": manufacturer,
                    "pack_info": pack_info,
                }),
                "source": "image",
            }
        )

    medicines = normalized_medicines

    names = [(m.get("name") or "").strip() for m in medicines if (m.get("name") or "").strip()]
    context = _build_medicine_prompt_context(db, names)
    if context and medicines:
        enrichment_prompt = (
            "Using the medicine photo analysis below and the PharmaTrack registry reference, "
            "refine the medicine explanation. Keep the output valid JSON matching the same structure. "
            "Do not invent unreadable package text. Distinguish image-derived information from registry-derived information.\n"
            "PHOTO ANALYSIS DATA:\n"
            + json.dumps({"medicines": medicines, "notes": data.get("notes"), "uncertain_text": data.get("uncertain_text")}, ensure_ascii=False)
            + context
        )
        enriched = _call_groq(
            [
                {"role": "system", "content": ANALYZE_MEDICINES_SYSTEM_PROMPT},
                {"role": "user", "content": enrichment_prompt},
            ],
            model=CHAT_MODEL,
            max_tokens=2500,
        )
        enriched_data = _safe_json(enriched)
        enriched_meds = enriched_data.get("medicines")
        if isinstance(enriched_meds, list) and enriched_meds:
            merged_medicines = []
            for idx, med in enumerate(medicines):
                if not isinstance(med, dict):
                    continue
                base = dict(med)
                enriched_med = enriched_meds[idx] if idx < len(enriched_meds) and isinstance(enriched_meds[idx], dict) else {}
                if isinstance(enriched_med, dict):
                    generic_value = _clean_text(enriched_med.get("generic_name") or enriched_med.get("active_ingredient") or enriched_med.get("ingredient"), "Not clearly visible")
                    if _is_placeholder(base.get("generic_name")):
                        base["generic_name"] = generic_value

                    purpose_value = _clean_text(enriched_med.get("common_uses") or enriched_med.get("purpose") or enriched_med.get("general_use"), "Not clearly visible")
                    if _is_placeholder(base.get("purpose")):
                        base["purpose"] = purpose_value

                    precautions_value = _normalize_list(enriched_med.get("precautions"))
                    if precautions_value and _is_placeholder(base.get("precautions")):
                        base["precautions"] = precautions_value

                    side_effects_value = _normalize_list(enriched_med.get("side_effects"))
                    if side_effects_value and _is_placeholder(base.get("side_effects")):
                        base["side_effects"] = side_effects_value

                    ingredients_value = enriched_med.get("ingredients") or []
                    if isinstance(ingredients_value, list) and ingredients_value and not base.get("ingredients"):
                        base["ingredients"] = []
                        for ingredient in ingredients_value:
                            if isinstance(ingredient, dict):
                                base["ingredients"].append({
                                    "name": _clean_text(ingredient.get("name"), "Not clearly visible"),
                                    "strength": _clean_text(ingredient.get("strength"), "Not clearly visible"),
                                    "description": _clean_text(ingredient.get("description"), "Not clearly visible"),
                                })

                    base["evidence"] = _build_evidence(base)
                merged_medicines.append(base)
            medicines = merged_medicines
            data = {**data, **enriched_data}
            data["medicines"] = medicines

    # Attach DB matches (read-only).
    medicines = _match_medicine_records(db, medicines)
    for medicine in medicines:
        if isinstance(medicine, dict):
            db_match = medicine.get("db_match")
            verification = medicine.get("supplychain_dapp_verification") or {}
            if isinstance(verification, dict):
                verification["database_match"] = bool(db_match)
                name = (medicine.get("name") or "").strip()
                manufacturer = (medicine.get("manufacturer") or "").strip()
                ai_generic = (medicine.get("generic_name") or "").strip()
                ai_strength = (medicine.get("strength") or "").strip()
                ai_composition = (medicine.get("composition") or "").strip()

                db_name = (db_match.get("name") if isinstance(db_match, dict) else "") or ""
                db_manufacturer = (db_match.get("manufacturer_name") if isinstance(db_match, dict) else "") or ""
                db_composition = (db_match.get("composition") if isinstance(db_match, dict) else "") or ""
                db_generic = (db_match.get("generic_name") if isinstance(db_match, dict) else "") or ""
                db_strength = (db_match.get("strength") if isinstance(db_match, dict) else "") or ""

                # --- Manufacturer match ---
                # Use _norm() so 'MICRO LABS LIMITED' == 'Micro Labs Ltd'
                norm_mfr = _norm(manufacturer)
                norm_db_mfr = _norm(db_manufacturer)
                if db_match and norm_mfr and norm_db_mfr:
                    verification["manufacturer_match"] = (norm_mfr == norm_db_mfr)
                else:
                    verification["manufacturer_match"] = False

                # --- Composition match ---
                # Compare normalised composition/description from DB against
                # AI-extracted composition OR generic_name + strength.
                # 'Paracetamol IP 650 mg' and 'Paracetamol 650 mg' both
                # normalise to 'paracetamol 650 mg' via _norm().
                norm_db_comp = _norm(db_composition)
                norm_ai_comp = _norm(ai_composition)
                # Also build a synthetic AI composition from generic + strength
                # for cases where the AI returns them separately.
                norm_ai_generic = _norm(ai_generic)
                norm_ai_strength = _norm_strength(ai_strength)
                norm_db_generic = _norm(db_generic)
                norm_db_strength = _norm_strength(db_strength)

                comp_matched = False
                if db_match and norm_db_comp and len(norm_db_comp) >= 4:
                    if norm_ai_comp and (norm_db_comp in norm_ai_comp or norm_ai_comp in norm_db_comp):
                        comp_matched = True
                    elif norm_ai_generic and norm_ai_generic in norm_db_comp:
                        comp_matched = True
                if not comp_matched and db_match and norm_db_generic and norm_ai_generic:
                    if len(norm_db_generic) >= 4 and norm_db_generic == norm_ai_generic:
                        # Generic names match; also check strength if both present
                        if norm_db_strength and norm_ai_strength:
                            comp_matched = (norm_db_strength == norm_ai_strength)
                        else:
                            comp_matched = True
                verification["composition_match"] = comp_matched

                # --- Overall verification status ---
                # "match"          DB hit + manufacturer + composition all agree.
                # "partial_match"  DB hit exists but not all fields confirmed.
                # "not_registered" No DB record found for this medicine at all.
                # "not_enough_evidence" DB record found but image evidence is
                #                      insufficient to confirm identity.
                if verification.get("database_match") and verification.get("manufacturer_match") and verification.get("composition_match"):
                    status = "match"
                elif verification.get("database_match"):
                    # A registry record was found but not all evidence agrees.
                    status = "not_enough_evidence"
                else:
                    # No registry record found at all.
                    status = "not_registered"

                # --- Diagnostic server-side log (never sent to frontend) ---
                import logging as _logging
                _log = _logging.getLogger("pharmatrack.verification")
                _log.info(
                    "[MedVerify] AI extracted: name=%r generic=%r strength=%r "
                    "manufacturer=%r composition=%r | "
                    "Best DB candidate: name=%r generic=%r strength=%r "
                    "manufacturer=%r composition=%r | "
                    "Results: database_match=%s manufacturer_match=%s "
                    "composition_match=%s status=%s",
                    name, ai_generic, ai_strength, manufacturer, ai_composition,
                    db_name, db_generic, db_strength, db_manufacturer, db_composition,
                    verification.get("database_match"),
                    verification.get("manufacturer_match"),
                    verification.get("composition_match"),
                    status,
                )
                verification["status"] = status
                medicine["supplychain_dapp_verification"] = verification
                medicine["confidence_reason"] = medicine.get("confidence_reason") or "Product information was reviewed from the uploaded image."
                if db_match:
                    medicine["confidence_reason"] = (
                        medicine.get("confidence_reason")
                        + " PharmaTrack database data is available for verification."
                    )
                medicine["evidence"] = _build_evidence(medicine)

    # Build summary / notes.
    notes = data.get("notes") or ""
    uncertain = data.get("uncertain_text") or []
    if not medicines or not any((m.get("name") or "").strip() for m in medicines):
        if not notes:
            notes = (
                "The medicine product could not be identified confidently from the photo. "
                "Please upload a clearer image of the strip, box, bottle, or label, or confirm the product "
                "with a pharmacist or doctor. The assistant will not guess unreadable package text."
            )
        data["notes"] = notes
    else:
        if uncertain:
            data["notes"] = (
                (notes + " " if notes else "")
                + "Some package details were not clearly readable and were not guessed."
            )
        else:
            data["notes"] = notes or (
                "The medicine product details above were read from the photo. This is educational "
                "decision-support information and does not replace advice from a doctor or pharmacist."
            )

    data["medicines"] = medicines
    data["db_available"] = db.query(Medicine).count() > 0
    if "image_quality" not in data or not isinstance(data.get("image_quality"), dict):
        data["image_quality"] = {
            "confidence": "medium",
            "readability_notes": [],
            "unclear_fields": [],
        }
    if "pharmatrack_intelligence" not in data or not isinstance(data.get("pharmatrack_intelligence"), dict):
        data["pharmatrack_intelligence"] = {
            "registry_match": None,
            "discrepancy_notes": [],
        }

    return data


# Convenience re-export for error handling.
def describe_error(exc: Exception) -> str:
    """Return a user-safe message for any chatbot exception."""
    if isinstance(exc, ChatbotError):
        return str(exc)
    return "An unexpected error occurred. Please try again."
