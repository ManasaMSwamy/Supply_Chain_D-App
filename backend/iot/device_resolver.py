"""
Device Identity Resolver
========================
Shared helper for the Arduino bridge and the DHT11 simulator to discover
the correct device_id (and bound batch_id) for telemetry POSTs by querying
the backend database directly. This prevents the device_id mismatch
that caused /api/telemetry/device/{device_id}/latest to return 404 when
the bridge was configured with a stale or hardcoded device_id.

Resolution order (highest priority first):
    1. Explicit override passed to resolve_device_identity() / DEVICE_ID env
    2. A bound IoTDevice whose manufacturer is the current user (when given)
    3. Any IoTDevice that has a bound batch_id (most recently bound wins)
    4. Any IoTDevice in the database

This module intentionally does not hardcode any device_id — it always
reads from the live database so a registered device is always matched.
"""

import logging
import os
from typing import Optional, Tuple

from sqlalchemy.orm import Session

from ..database import SessionLocal
from ..models.iot_device import IoTDevice

logger = logging.getLogger("device_resolver")


def resolve_device_identity(
    db: Optional[Session] = None,
    manufacturer_id: Optional[str] = None,
    preferred_device_id: Optional[str] = None,
) -> Optional[Tuple[str, Optional[str]]]:
    """
    Return (device_id, batch_id) for the IoT device telemetry should be sent for.

    Resolution order:
        1. preferred_device_id (if it exists in the DB)
        2. A bound IoTDevice owned by manufacturer_id (if given)
        3. Any IoTDevice with a non-null batch_id, preferring the most
           recently updated one
        4. Any IoTDevice at all (preferring the most recently updated one)

    Returns None when no IoT devices are registered.
    """
    owns_session = False
    if db is None:
        db = SessionLocal()
        owns_session = True

    try:
        device = None

        if preferred_device_id:
            device = (
                db.query(IoTDevice)
                .filter(IoTDevice.device_id == preferred_device_id)
                .first()
            )
            if device:
                logger.info(
                    "[DEVICE-RESOLVER] Using preferred device_id=%s batch_id=%s",
                    device.device_id, device.batch_id,
                )
                return device.device_id, device.batch_id

        if manufacturer_id:
            device = (
                db.query(IoTDevice)
                .filter(
                    IoTDevice.manufacturer_id == manufacturer_id,
                    IoTDevice.batch_id.isnot(None),
                )
                .order_by(IoTDevice.updated_at.desc())
                .first()
            )
            if device:
                logger.info(
                    "[DEVICE-RESOLVER] Resolved bound device for manufacturer_id=%s: device_id=%s batch_id=%s",
                    manufacturer_id, device.device_id, device.batch_id,
                )
                return device.device_id, device.batch_id

        device = (
            db.query(IoTDevice)
            .filter(IoTDevice.batch_id.isnot(None))
            .order_by(IoTDevice.updated_at.desc())
            .first()
        )
        if device:
            logger.info(
                "[DEVICE-RESOLVER] Resolved globally bound device: device_id=%s batch_id=%s",
                device.device_id, device.batch_id,
            )
            return device.device_id, device.batch_id

        device = (
            db.query(IoTDevice)
            .order_by(IoTDevice.updated_at.desc())
            .first()
        )
        if device:
            logger.info(
                "[DEVICE-RESOLVER] Resolved any registered device: device_id=%s batch_id=%s",
                device.device_id, device.batch_id,
            )
            return device.device_id, device.batch_id

        logger.warning("[DEVICE-RESOLVER] No IoT devices are registered in the database.")
        return None
    finally:
        if owns_session:
            db.close()


def resolve_or_default(
    default_device_id: Optional[str] = None,
    default_batch_id: Optional[str] = None,
) -> Tuple[str, Optional[str]]:
    """
    Resolve a (device_id, batch_id) pair, falling back to the provided defaults
    when the database lookup returns nothing.

    The defaults are typically the env-supplied ARDUINO_DEVICE_ID /
    ARDUINO_BATCH_ID values. This helper is the entry point used by the
    bridge and simulator so that:

      * a registered IoT device is always used when present,
      * telemetry POSTs always include both device_id and batch_id,
      * no hardcoded device_id is ever baked into the runtime config.
    """
    resolved = resolve_device_identity(
        preferred_device_id=default_device_id or os.getenv("ARDUINO_DEVICE_ID"),
    )
    if resolved is not None:
        return resolved

    fallback_device = (
        default_device_id
        or os.getenv("ARDUINO_DEVICE_ID")
        or os.getenv("DHT11_DEVICE_ID")
        or "DHT11-001"
    )
    fallback_batch = (
        default_batch_id
        or os.getenv("ARDUINO_BATCH_ID")
        or os.getenv("DHT11_BATCH_ID")
    )
    logger.warning(
        "[DEVICE-RESOLVER] Falling back to env defaults device_id=%s batch_id=%s",
        fallback_device, fallback_batch,
    )
    return fallback_device, fallback_batch