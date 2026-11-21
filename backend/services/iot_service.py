import uuid
import datetime
import hashlib
import json
import logging
from sqlalchemy.orm import Session
from typing import Optional, Dict, Any

from ..models.models import Telemetry, Batch, Alert, BlockchainTransaction, IoTDevice
from ..services.alert_service import AlertService
from ..ai.predictor import predict_batch_status
from ..ipfs import upload_json, store_cid_in_db

logger = logging.getLogger("iot_service")

# Alert deduplication cooldown (seconds)
ALERT_DEDUP_COOLDOWN = 300  # 5 minutes

class IoTService:
    @staticmethod
    def _update_device_status(db: Session, device_id: str, temperature: float, humidity: float):
        """Update device last_seen and latest readings."""
        device = db.query(IoTDevice).filter(IoTDevice.device_id == device_id).first()
        if device:
            now = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
            device.last_seen = now
            device.last_temperature = temperature
            device.last_humidity = humidity
            if device.status == "Offline":
                device.status = "Active"
            db.add(device)

    @staticmethod
    def _find_active_alert(db: Session, batch_id: str, alert_type: str) -> Optional[Alert]:
        """Find an active alert of the given type for the batch, within cooldown period."""
        cooldown_threshold = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None) - datetime.timedelta(seconds=ALERT_DEDUP_COOLDOWN)
        return db.query(Alert).filter(
            Alert.batch_id == batch_id,
            Alert.type == alert_type,
            Alert.status == "Active",
            Alert.timestamp >= cooldown_threshold
        ).first()

    @staticmethod
    def _resolve_alerts_on_recovery(db: Session, batch_id: str, temperature: float, humidity: float, medicine):
        """Resolve active alerts when readings return to normal."""
        if not medicine:
            return
        temp_ok = medicine.min_temp <= temperature <= medicine.max_temp
        hum_ok = medicine.min_humidity <= humidity <= medicine.max_humidity

        if temp_ok and hum_ok:
            active_alerts = db.query(Alert).filter(
                Alert.batch_id == batch_id,
                Alert.status == "Active",
                Alert.type.in_(["HighTemperature", "LowTemperature", "HighHumidity", "LowHumidity", "ColdChainBreach"])
            ).all()
            for alert in active_alerts:
                alert.status = "Resolved"
                alert.updated_at = datetime.datetime.utcnow()
                db.add(alert)
                logger.info(f"Resolved alert {alert.id} for batch {batch_id}: conditions returned to normal.")

    @staticmethod
    def process_device_reading(
        db: Session,
        batch_id: str,
        temperature: float,
        humidity: float,
        device_id: str,
        gps_latitude: Optional[float] = None,
        gps_longitude: Optional[float] = None,
        sensor_status: Optional[str] = "OK"
    ) -> Dict[str, Any]:
        """
        Process incoming real-time IoT DHT11 sensor readings.
        1. Resolve the target batch: if the device is bound to a batch, use that.
        2. Store telemetry in database (MySQL).
        3. Automatically trigger AI predictions (spoilage probability, expiry risk).
        4. Trigger alerts if thresholds are breached (with deduplication).
        5. Upload detailed telemetry log manifest to IPFS.
        6. Record telemetry hash and digital fingerprint on the blockchain.
        7. Update device last_seen and latest readings.
        """
        device = db.query(IoTDevice).filter(IoTDevice.device_id == device_id).first()
        bound_batch_id = device.batch_id if device and device.batch_id else None
        if bound_batch_id:
            batch_id = bound_batch_id

        # 1. Fetch batch
        batch = db.query(Batch).filter(Batch.id == batch_id).first()
        if not batch:
            logger.error(f"Batch with ID {batch_id} not found.")
            raise ValueError(f"Batch with ID {batch_id} not found.")

        # 2. Store Telemetry in DB
        telemetry_id = str(uuid.uuid4())
        received_at_utc = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
        db_telemetry = Telemetry(
            id=telemetry_id,
            batch_id=batch_id,
            temperature=temperature,
            humidity=humidity,
            gps_latitude=gps_latitude,
            gps_longitude=gps_longitude,
            device_id=device_id,
            timestamp=received_at_utc,
            sensor_status=sensor_status or "OK"
        )
        db.add(db_telemetry)
        db.flush()

        # 3. Update device status
        IoTService._update_device_status(db, device_id, temperature, humidity)

        # 4. Check physical limits and trigger alerts if thresholds exceeded
        alerts_created = []
        medicine = batch.medicine
        
        if medicine:
            temp_breach = temperature < medicine.min_temp or temperature > medicine.max_temp
            humidity_breach = humidity < medicine.min_humidity or humidity > medicine.max_humidity

            # Resolve alerts if conditions returned to normal
            IoTService._resolve_alerts_on_recovery(db, batch_id, temperature, humidity, medicine)

            # A simultaneous breach is a distinct emergency event
            if temp_breach and humidity_breach:
                existing = IoTService._find_active_alert(db, batch_id, "ColdChainBreach")
                if existing:
                    existing.timestamp = datetime.datetime.utcnow()
                    existing.message = (f"Emergency: Critical cold-chain breach detected for Batch {batch.batch_number} ({medicine.name}). "
                                       f"Temperature {temperature}C (safe {medicine.min_temp}-{medicine.max_temp}C); "
                                       f"humidity {humidity}% (safe {medicine.min_humidity}-{medicine.max_humidity}%).")
                    db.add(existing)
                    alerts_created.append(existing)
                else:
                    alert = Alert(
                        id=str(uuid.uuid4()), batch_id=batch_id, telemetry_id=telemetry_id,
                        type="ColdChainBreach", severity="Emergency", status="Active",
                        message=(f"Emergency: Critical cold-chain breach detected for Batch {batch.batch_number} ({medicine.name}). "
                                 f"Temperature {temperature}C (safe {medicine.min_temp}-{medicine.max_temp}C); "
                                 f"humidity {humidity}% (safe {medicine.min_humidity}-{medicine.max_humidity}%)."),
                        timestamp=datetime.datetime.utcnow()
                    )
                    db.add(alert)
                    alerts_created.append(alert)
                batch.status = "Flagged"

            # Temperature breaches
            if temperature > medicine.max_temp:
                existing = IoTService._find_active_alert(db, batch_id, "HighTemperature")
                if existing:
                    existing.temperature = temperature
                    existing.message = f"CRITICAL: Temperature reading of {temperature}°C exceeds the maximum safe threshold of {medicine.max_temp}°C."
                    existing.timestamp = datetime.datetime.utcnow()
                    db.add(existing)
                    alerts_created.append(existing)
                else:
                    alert = AlertService.create_high_temperature_alert(
                        db=db,
                        batch_id=batch_id,
                        temperature=temperature,
                        max_limit=medicine.max_temp,
                        telemetry_id=telemetry_id
                    )
                    alerts_created.append(alert)
                batch.status = "Flagged"
            elif temperature < medicine.min_temp:
                existing = IoTService._find_active_alert(db, batch_id, "LowTemperature")
                if existing:
                    existing.temperature = temperature
                    existing.message = f"CRITICAL: Temperature reading of {temperature}°C is below the minimum safe limit of {medicine.min_temp}°C for {medicine.name}."
                    existing.timestamp = datetime.datetime.utcnow()
                    db.add(existing)
                    alerts_created.append(existing)
                else:
                    alert = Alert(
                        id=str(uuid.uuid4()),
                        batch_id=batch_id,
                        telemetry_id=telemetry_id,
                        type="LowTemperature",
                        severity="Critical",
                        message=f"CRITICAL: Temperature reading of {temperature}°C is below the minimum safe limit of {medicine.min_temp}°C for {medicine.name}.",
                        status="Active",
                        timestamp=datetime.datetime.utcnow()
                    )
                    db.add(alert)
                    alerts_created.append(alert)
                batch.status = "Flagged"

            # Humidity breaches
            if humidity > medicine.max_humidity:
                existing = IoTService._find_active_alert(db, batch_id, "HighHumidity")
                if existing:
                    existing.humidity = humidity
                    existing.message = f"EMERGENCY: Humidity reading of {humidity}% exceeds the maximum safe threshold of {medicine.max_humidity}%."
                    existing.timestamp = datetime.datetime.utcnow()
                    db.add(existing)
                    alerts_created.append(existing)
                else:
                    alert = AlertService.create_high_humidity_alert(
                        db=db,
                        batch_id=batch_id,
                        humidity=humidity,
                        max_limit=medicine.max_humidity,
                        telemetry_id=telemetry_id
                    )
                    alerts_created.append(alert)
                batch.status = "Flagged"
            elif humidity < medicine.min_humidity:
                existing = IoTService._find_active_alert(db, batch_id, "LowHumidity")
                if existing:
                    existing.humidity = humidity
                    existing.message = f"WARNING: Humidity reading of {humidity}% is below the minimum safe limit of {medicine.min_humidity}%."
                    existing.timestamp = datetime.datetime.utcnow()
                    db.add(existing)
                    alerts_created.append(existing)
                else:
                    alert = Alert(
                        id=str(uuid.uuid4()),
                        batch_id=batch_id,
                        telemetry_id=telemetry_id,
                        type="LowHumidity",
                        severity="High",
                        message=f"WARNING: Humidity reading of {humidity}% is below the minimum safe limit of {medicine.min_humidity}%.",
                        status="Active",
                        timestamp=datetime.datetime.utcnow()
                    )
                    db.add(alert)
                    alerts_created.append(alert)
                batch.status = "Flagged"

        # Check near expiry alerts (with deduplication)
        days_left = (batch.expiry_date - datetime.datetime.utcnow()).days
        if days_left <= 30:
            existing = IoTService._find_active_alert(db, batch_id, "NearExpiry")
            if not existing:
                alert = AlertService.create_near_expiry_alert(db=db, batch_id=batch_id, days_left=days_left)
                alerts_created.append(alert)

        # 5. Trigger AI Prediction & Decision Engine Automatically
        from ..services.decision_service import DecisionService
        decision_result = DecisionService.run_decision_engine(db, batch_id)
        prediction = decision_result.get("decision", {})
        
        # Fetch active decision alerts
        active_decision_alerts = db.query(Alert).filter(
            Alert.batch_id == batch_id,
            Alert.status == "Active"
        ).all()
        for ala in active_decision_alerts:
            if ala not in alerts_created:
                alerts_created.append(ala)

        # 6. Store Detailed Telemetry Log on IPFS
        telemetry_log_manifest = {
            "telemetry_id": telemetry_id,
            "batch_id": batch_id,
            "batch_number": batch.batch_number,
            "device_id": device_id,
            "temperature": temperature,
            "humidity": humidity,
            "gps_latitude": gps_latitude,
            "gps_longitude": gps_longitude,
            "timestamp": db_telemetry.timestamp.replace(tzinfo=datetime.timezone.utc).isoformat().replace("+00:00", "Z"),
            "ai_prediction": prediction,
            "generated_alerts": [
                {
                    "id": a.id,
                    "type": a.type,
                    "severity": a.severity,
                    "message": a.message
                } for a in alerts_created
            ]
        }
        
        ipfs_cid = None
        try:
            ipfs_cid = upload_json(telemetry_log_manifest)
            batch.ipfs_hash = ipfs_cid
            logger.info(f"Pinned telemetry log manifest to IPFS. CID: {ipfs_cid}")
        except Exception as e:
            logger.error(f"Failed to upload telemetry log manifest to IPFS: {e}")

        # 7. Record Telemetry Fingerprint on Blockchain
        telemetry_serialized = json.dumps(telemetry_log_manifest, sort_keys=True)
        telemetry_hash = "0x" + hashlib.sha256(telemetry_serialized.encode("utf-8")).hexdigest()
        
        blockchain_tx = None
        try:
            from_addr = "0x" + hashlib.md5(device_id.encode("utf-8")).hexdigest() + "00000000"
            to_addr = "0x" + hashlib.md5(batch_id.encode("utf-8")).hexdigest() + "00000000"
            
            blockchain_tx = BlockchainTransaction(
                id=str(uuid.uuid4()),
                batch_id=batch_id,
                tx_hash=telemetry_hash,
                from_address=from_addr,
                to_address=to_addr,
                action="RECORD_IOT_TELEMETRY",
                block_number=2000000 + db.query(BlockchainTransaction).count()
            )
            db.add(blockchain_tx)
            logger.info(f"Recorded telemetry cryptographic hash on chain: {telemetry_hash}")
        except Exception as e:
            logger.error(f"Blockchain telemetry recording failed: {e}")
            blockchain_alert = AlertService.create_blockchain_failure_alert(
                db=db,
                batch_id=batch_id,
                error_message=str(e)
            )
            alerts_created.append(blockchain_alert)

        db.commit()
        db.refresh(db_telemetry)

        return {
            "telemetry": {
                "id": db_telemetry.id,
                "batch_id": db_telemetry.batch_id,
                "temperature": db_telemetry.temperature,
                "humidity": db_telemetry.humidity,
                "gps_latitude": db_telemetry.gps_latitude,
                "gps_longitude": db_telemetry.gps_longitude,
                "device_id": db_telemetry.device_id,
                "sensor_status": db_telemetry.sensor_status,
                "timestamp": db_telemetry.timestamp.replace(tzinfo=datetime.timezone.utc).isoformat().replace("+00:00", "Z")
            },
            "ai_prediction": prediction,
            "alerts": [
                {
                    "id": a.id,
                    "type": a.type,
                    "severity": a.severity,
                    "message": a.message
                } for a in alerts_created
            ],
            "ipfs_cid": ipfs_cid,
            "blockchain_tx_hash": telemetry_hash if blockchain_tx else None,
            "status": "Success"
        }
