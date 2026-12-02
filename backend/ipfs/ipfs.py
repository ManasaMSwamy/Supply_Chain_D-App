import os
import json
import hashlib
import logging
import requests
from typing import Union, Dict, Any, Optional
from dotenv import load_dotenv

from ..models.batch import Batch

# Load env variables
base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
dotenv_path = os.path.join(base_dir, ".env")
if os.path.exists(dotenv_path):
    load_dotenv(dotenv_path)

logger = logging.getLogger("ipfs_service")

# Configurations
IPFS_GATEWAY = os.getenv("IPFS_GATEWAY", "https://ipfs.io/ipfs/")
IPFS_API_URL = os.getenv("IPFS_API_URL", "http://localhost:5001/api/v0")
PINATA_API_KEY = os.getenv("PINATA_API_KEY")
PINATA_SECRET_API_KEY = os.getenv("PINATA_SECRET_API_KEY")
# Pinata gateway for public retrieval (no API key required)
# Accepts hostname (e.g., "gateway.pinata.cloud") or full URL
PINATA_GATEWAY = os.getenv("PINATA_GATEWAY", "").strip()

# Diagnostic: record whether Pinata credentials are present (never log key values)
logger.info(f"Pinata API key configured: {bool(PINATA_API_KEY)}")
logger.info(f"Pinata secret API key configured: {bool(PINATA_SECRET_API_KEY)}")


def _normalize_gateway_url(gateway: str) -> str:
    """
    Normalize gateway URL to ensure it ends with a single slash.
    Accepts hostname (gateway.pinata.cloud) or full URL (https://gateway.pinata.cloud/ipfs/).
    Returns empty string if gateway is empty or whitespace-only.
    """
    if not gateway:
        return ""
    gateway = gateway.strip()
    if not gateway:
        return ""
    # If it's just a hostname, add https:// and /ipfs/
    if not gateway.startswith("http://") and not gateway.startswith("https://"):
        return f"https://{gateway.rstrip('/')}/ipfs/"
    # If it already has /ipfs/ path, ensure it ends with /
    if gateway.rstrip('/').endswith('/ipfs'):
        return f"{gateway.rstrip('/')}/"
    # If it's a full URL without /ipfs/, add it
    return f"{gateway.rstrip('/')}/ipfs/"


def _sanitize_gateway_label(gateway: str) -> str:
    """
    Extract a safe hostname label from a gateway URL for logging.
    Never exposes credentials, query parameters, or full URLs.
    """
    if not gateway:
        return "Pinata gateway"
    gateway = gateway.strip()
    # Remove protocol
    if gateway.startswith("http://"):
        gateway = gateway[7:]
    elif gateway.startswith("https://"):
        gateway = gateway[8:]
    # Extract hostname (before first /, ?, or @)
    hostname = gateway.split('/')[0].split('?')[0].split('@')[-1]
    # Remove port if present
    hostname = hostname.split(':')[0]
    return hostname if hostname else "Pinata gateway"


def _truncate_response_body(text: Optional[str], max_chars: int = 300) -> str:
    """
    Return a safe, truncated representation of a response body for diagnostic logging.
    Never returns more than max_chars characters; collapses whitespace to single lines.
    Never exposes secret values.
    """
    if text is None:
        return "<no body>"
    safe = " ".join(str(text).split())
    if len(safe) > max_chars:
        return safe[:max_chars] + "..."
    return safe


def upload_json(data: dict) -> str:
    """
    Upload a JSON object to IPFS.
    Returns the CID of the uploaded JSON document.
    Raises RuntimeError if IPFS is unavailable.
    """
    json_bytes = json.dumps(data, sort_keys=True).encode('utf-8')

    # Try local IPFS node
    if IPFS_API_URL:
        try:
            files = {'file': json_bytes}
            response = requests.post(f"{IPFS_API_URL}/add", files=files, timeout=5)
            if response.status_code == 200:
                cid = response.json().get("Hash")
                if cid:
                    logger.info(f"Successfully uploaded JSON to local IPFS. CID: {cid}")
                    return cid
        except Exception as e:
            logger.debug(f"Local IPFS daemon upload failed: {e}")

    # Try Pinata pinning service if credentials exist
    if PINATA_API_KEY and PINATA_SECRET_API_KEY:
        try:
            url = "https://api.pinata.cloud/pinning/pinJSONToIPFS"
            headers = {
                "pinata_api_key": PINATA_API_KEY,
                "pinata_secret_api_key": PINATA_SECRET_API_KEY,
                "Content-Type": "application/json"
            }
            response = requests.post(url, json={"pinataContent": data}, headers=headers, timeout=10)
            status_code = response.status_code
            logger.info(f"Pinata JSON upload HTTP status: {status_code}")
            if response.status_code == 200:
                cid = response.json().get("IpfsHash")
                if cid:
                    logger.info(f"Successfully uploaded JSON to Pinata. CID: {cid}")
                    return cid
            # Non-200 response from Pinata: log sanitized, truncated body
            error_body = _truncate_response_body(response.text)
            logger.warning(f"Pinata JSON upload returned HTTP {status_code}; body: {error_body}")
        except Exception as e:
            logger.warning(f"Pinata JSON upload request error: {type(e).__name__}")

    raise RuntimeError(
        "IPFS is unavailable. Ensure the local IPFS daemon is running at "
        f"{IPFS_API_URL} or Pinata credentials are configured."
    )


def upload_report(file_bytes: bytes, filename: str) -> str:
    """
    Upload raw report file bytes to IPFS.
    Returns the CID of the uploaded file.
    Raises RuntimeError if IPFS is unavailable.
    """
    # Try local IPFS node
    if IPFS_API_URL:
        try:
            files = {'file': (filename, file_bytes)}
            response = requests.post(f"{IPFS_API_URL}/add", files=files, timeout=5)
            if response.status_code == 200:
                cid = response.json().get("Hash")
                if cid:
                    logger.info(f"Successfully uploaded report {filename} to local IPFS. CID: {cid}")
                    return cid
        except Exception as e:
            logger.debug(f"Local IPFS daemon report upload failed: {e}")

    # Try Pinata pinning service if credentials exist
    if PINATA_API_KEY and PINATA_SECRET_API_KEY:
        try:
            url = "https://api.pinata.cloud/pinning/pinFileToIPFS"
            headers = {
                "pinata_api_key": PINATA_API_KEY,
                "pinata_secret_api_key": PINATA_SECRET_API_KEY
            }
            files = {
                'file': (filename, file_bytes)
            }
            response = requests.post(url, files=files, headers=headers, timeout=15)
            status_code = response.status_code
            logger.info(f"Pinata file upload HTTP status: {status_code}")
            if response.status_code == 200:
                cid = response.json().get("IpfsHash")
                if cid:
                    logger.info(f"Successfully uploaded report {filename} to Pinata. CID: {cid}")
                    return cid
            # Non-200 response from Pinata: log sanitized, truncated body
            error_body = _truncate_response_body(response.text)
            logger.warning(f"Pinata file upload returned HTTP {status_code}; body: {error_body}")
        except Exception as e:
            logger.warning(f"Pinata file upload request error: {type(e).__name__}")

    raise RuntimeError(
        "IPFS is unavailable. Ensure the local IPFS daemon is running at "
        f"{IPFS_API_URL} or Pinata credentials are configured."
    )


def upload_file(file_bytes: bytes, filename: str) -> str:
    """
    Upload raw file bytes to IPFS.
    Returns the CID of the uploaded file.
    """
    return upload_report(file_bytes, filename)


def get_file(cid: str) -> bytes:
    """
    Fetch file bytes from IPFS using CID.
    Tries in order: local IPFS daemon, public IPFS gateway, Pinata gateway.
    Raises FileNotFoundError if the CID cannot be resolved.
    """
    # Try local IPFS node gateway/cat API
    if IPFS_API_URL:
        try:
            response = requests.post(f"{IPFS_API_URL}/cat", params={"arg": cid}, timeout=5)
            if response.status_code == 200:
                content = response.content
                if content:
                    logger.info(f"Local IPFS daemon: retrieved CID {cid} ({len(content)} bytes)")
                    return content
                logger.warning(f"Local IPFS daemon returned empty content for CID {cid} (HTTP 200)")
            elif response.status_code == 404:
                logger.warning(f"Local IPFS daemon returned 404 for CID {cid}")
            else:
                logger.warning(f"Local IPFS daemon returned status {response.status_code} for CID {cid}")
        except requests.exceptions.Timeout:
            logger.warning(f"Local IPFS daemon request timed out for CID {cid}")
        except requests.exceptions.ConnectionError as e:
            logger.warning(f"Local IPFS daemon connection error for CID {cid}: {type(e).__name__}")
        except requests.exceptions.RequestException as e:
            logger.warning(f"Local IPFS daemon request error for CID {cid}: {type(e).__name__}: {e}")
        except Exception as e:
            logger.warning(f"Local IPFS daemon unexpected error for CID {cid}: {type(e).__name__}: {e}")

    # Try public IPFS gateway
    if IPFS_GATEWAY:
        try:
            gateway_url = f"{IPFS_GATEWAY.rstrip('/')}/{cid}"
            response = requests.get(gateway_url, timeout=10)
            status_code = response.status_code
            content_length = len(response.content) if response.content else 0
            gateway_label = _sanitize_gateway_label(IPFS_GATEWAY)
            logger.info(f"Public IPFS gateway ({gateway_label}): HTTP {status_code}, {content_length} bytes for CID {cid}")
            if response.status_code == 200:
                content = response.content
                if content:
                    logger.info(f"Public IPFS gateway ({gateway_label}): retrieved CID {cid} ({len(content)} bytes)")
                    return content
                logger.warning(f"Public IPFS gateway ({gateway_label}) returned empty content for CID {cid} (HTTP 200)")
            elif response.status_code == 404:
                logger.warning(f"Public IPFS gateway ({gateway_label}) returned 404 for CID {cid}")
            elif response.status_code == 403:
                logger.warning(f"Public IPFS gateway ({gateway_label}) returned 403 (forbidden) for CID {cid}")
            elif response.status_code == 429:
                logger.warning(f"Public IPFS gateway ({gateway_label}) returned 429 (rate limited) for CID {cid}")
            else:
                logger.warning(f"Public IPFS gateway ({gateway_label}) returned status {response.status_code} for CID {cid}")
        except requests.exceptions.Timeout:
            gateway_label = _sanitize_gateway_label(IPFS_GATEWAY)
            logger.warning(f"Public IPFS gateway ({gateway_label}) request timed out for CID {cid}")
        except requests.exceptions.ConnectionError as e:
            gateway_label = _sanitize_gateway_label(IPFS_GATEWAY)
            logger.warning(f"Public IPFS gateway ({gateway_label}) connection error for CID {cid}: {type(e).__name__}")
        except requests.exceptions.RequestException as e:
            gateway_label = _sanitize_gateway_label(IPFS_GATEWAY)
            logger.warning(f"Public IPFS gateway ({gateway_label}) request error for CID {cid}: {type(e).__name__}: {e}")
        except Exception as e:
            gateway_label = _sanitize_gateway_label(IPFS_GATEWAY)
            logger.warning(f"Public IPFS gateway ({gateway_label}) unexpected error for CID {cid}: {type(e).__name__}: {e}")

    # Try Pinata gateway (if configured)
    pinata_gateway = _normalize_gateway_url(PINATA_GATEWAY)
    pinata_label = _sanitize_gateway_label(PINATA_GATEWAY)
    if pinata_gateway:
        try:
            gateway_url = f"{pinata_gateway.rstrip('/')}/{cid}"
            response = requests.get(gateway_url, timeout=10)
            status_code = response.status_code
            content_length = len(response.content) if response.content else 0
            logger.info(f"Pinata gateway ({pinata_label}): HTTP {status_code}, {content_length} bytes for CID {cid}")
            if response.status_code == 200:
                content = response.content
                if content:
                    logger.info(f"Pinata gateway ({pinata_label}): retrieved CID {cid} ({len(content)} bytes)")
                    return content
                logger.warning(f"Pinata gateway ({pinata_label}) returned empty content for CID {cid} (HTTP 200)")
            elif response.status_code == 404:
                logger.warning(f"Pinata gateway ({pinata_label}) returned 404 for CID {cid}")
            elif response.status_code == 403:
                logger.warning(f"Pinata gateway ({pinata_label}) returned 403 (forbidden) for CID {cid}")
            elif response.status_code == 429:
                logger.warning(f"Pinata gateway ({pinata_label}) returned 429 (rate limited) for CID {cid}")
            else:
                logger.warning(f"Pinata gateway ({pinata_label}) returned status {response.status_code} for CID {cid}")
        except requests.exceptions.Timeout:
            logger.warning(f"Pinata gateway ({pinata_label}) request timed out for CID {cid}")
        except requests.exceptions.ConnectionError as e:
            logger.warning(f"Pinata gateway ({pinata_label}) connection error for CID {cid}: {type(e).__name__}")
        except requests.exceptions.RequestException as e:
            logger.warning(f"Pinata gateway ({pinata_label}) request error for CID {cid}: {type(e).__name__}: {e}")
        except Exception as e:
            logger.warning(f"Pinata gateway ({pinata_label}) unexpected error for CID {cid}: {type(e).__name__}: {e}")

    raise FileNotFoundError(
        f"Content for CID {cid} could not be retrieved from IPFS gateways. "
        "Verify the CID exists and the IPFS daemon is running."
    )


def verify_hash(cid: str, original_data_or_hash: Union[bytes, str]) -> bool:
    """
    Verify if the content referenced by the CID matches the original data or expected SHA-256 hash.
    original_data_or_hash can be the raw bytes, a string, or a hex-encoded sha256 hash.
    """
    try:
        content = get_file(cid)
    except Exception as e:
        logger.error(f"Failed to fetch content for verification: {e}")
        return False

    # Calculate SHA-256 of the fetched content
    content_sha256 = hashlib.sha256(content).hexdigest()

    # Compare
    if isinstance(original_data_or_hash, bytes):
        expected_sha256 = hashlib.sha256(original_data_or_hash).hexdigest()
        return content_sha256 == expected_sha256
    elif isinstance(original_data_or_hash, str):
        # Could be a string payload, or a hex-encoded hash
        if len(original_data_or_hash) == 64 and all(c in '0123456789abcdefABCDEF' for c in original_data_or_hash):
            return content_sha256.lower() == original_data_or_hash.lower()
        else:
            expected_sha256 = hashlib.sha256(original_data_or_hash.encode('utf-8')).hexdigest()
            return content_sha256 == expected_sha256

    return False


def store_cid_in_db(db_session, batch_id: str, cid: str) -> bool:
    """
    Store the IPFS CID in the database under the given batch_id.
    """
    try:
        batch = db_session.query(Batch).filter(Batch.id == batch_id).first()
        if not batch:
            logger.error(f"Batch with ID {batch_id} not found in database.")
            return False

        batch.ipfs_hash = cid
        db_session.commit()
        db_session.refresh(batch)
        logger.info(f"Stored IPFS CID {cid} in database for batch {batch_id}.")
        return True
    except Exception as e:
        logger.error(f"Failed to store IPFS CID in database: {e}")
        db_session.rollback()
        return False
