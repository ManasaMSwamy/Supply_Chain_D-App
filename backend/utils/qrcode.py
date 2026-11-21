import json
import base64
import logging
from typing import Dict, Any, Optional, Union

logger = logging.getLogger("qrcode_utils")

try:
    import qrcode
    from qrcode.image.svg import SvgImage
    QRCODE_AVAILABLE = True
except ImportError:
    QRCODE_AVAILABLE = False
    logger.error("qrcode library is not installed.")


def generate_qr(
    batch_id: str,
    medicine_id: str,
    blockchain_hash: str,
    ipfs_cid: str,
    format: str = "png"
) -> bytes:
    """
    Generate a real QR Code.
    """

    if not QRCODE_AVAILABLE:
        raise RuntimeError(
            "qrcode library is not installed. Run: pip install qrcode pillow"
        )

    # Use a short payload for fast and reliable scanning.
    payload = {
        "batch_id": batch_id
    }

    payload_str = json.dumps(payload)

    # Alternatively, use this instead:
    # payload_str = f"http://10.98.30.159:3000/verify?batch_id={batch_id}"

    try:
        import io

        qr = qrcode.QRCode(
            version=None,
            error_correction=qrcode.constants.ERROR_CORRECT_H,
            box_size=12,
            border=4,
        )

        qr.add_data(payload_str)
        qr.make(fit=True)

        img_bytes = io.BytesIO()

        if format.lower() == "svg":
            img = qr.make_image(image_factory=SvgImage)
            img.save(img_bytes)
        else:
            img = qr.make_image(fill_color="black", back_color="white")
            img.save(img_bytes, format="PNG")

        return img_bytes.getvalue()

    except Exception as e:
        logger.exception("QR generation failed")
        raise RuntimeError(f"Unable to generate QR Code: {e}")


def download_qr(
    batch_id: str,
    medicine_id: str,
    blockchain_hash: str,
    ipfs_cid: str,
    filename: Optional[str] = None,
    format: str = "png"
) -> Dict[str, Any]:

    qr_bytes = generate_qr(
        batch_id,
        medicine_id,
        blockchain_hash,
        ipfs_cid,
        format=format
    )

    return {
        "filename": filename or f"qr_batch_{batch_id}.{format}",
        "content_type": (
            "image/svg+xml"
            if format.lower() == "svg"
            else "image/png"
        ),
        "data_base64": base64.b64encode(qr_bytes).decode(),
        "bytes": qr_bytes,
    }


def verify_qr(qr_content_or_image_bytes: Union[str, bytes]) -> Dict[str, Any]:
    """
    Verify QR payload.
    """

    raw = ""

    if isinstance(qr_content_or_image_bytes, bytes):
        try:
            raw = qr_content_or_image_bytes.decode("utf-8")
        except Exception:
            return {
                "valid": False,
                "message": "Cannot decode QR bytes."
            }
    else:
        raw = qr_content_or_image_bytes

    try:
        data = json.loads(raw)

        return {
            "valid": True,
            "batch_id": data.get("batch_id"),
            "medicine_id": data.get("medicine_id"),
            "blockchain_hash": data.get("blockchain_hash"),
            "ipfs_cid": data.get("ipfs_cid"),
            "message": "QR Code verified successfully"
        }

    except Exception:
        return {
            "valid": False,
            "message": "Invalid QR payload."
        }