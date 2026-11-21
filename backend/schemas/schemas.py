from pydantic import BaseModel, EmailStr, Field, validator
from typing import Optional, List
from datetime import datetime

# ---------------------------------------------------------------------------
# User Schemas
# ---------------------------------------------------------------------------
class UserBase(BaseModel):
    username: str = Field(..., max_length=100)
    email: EmailStr
    role: str = Field(..., description="Admin, Manufacturer, Distributor, Pharmacy, Hospital")
    is_active: Optional[bool] = True

class UserCreate(UserBase):
    password: str = Field(..., min_length=8)
    # F1: optional profile fields for registration
    organization_name: Optional[str] = Field(None, max_length=255)
    license_number: Optional[str] = Field(None, max_length=100)
    regulatory_number: Optional[str] = Field(None, max_length=100)
    contact_person: Optional[str] = Field(None, max_length=255)
    phone: Optional[str] = Field(None, max_length=50)
    address: Optional[str] = None
    city: Optional[str] = Field(None, max_length=100)
    state: Optional[str] = Field(None, max_length=100)
    country: Optional[str] = Field(None, max_length=100)
    postal_code: Optional[str] = Field(None, max_length=20)
    compliance_doc_data: Optional[str] = None

class UserUpdate(BaseModel):
    username: Optional[str] = Field(None, max_length=100)
    email: Optional[EmailStr] = Field(None)
    role: Optional[str] = Field(None, description="Admin, Manufacturer, Distributor, Pharmacy, Hospital")
    is_active: Optional[bool] = None
    password: Optional[str] = Field(None, min_length=6)
    # F1: approval lifecycle fields (Admin-managed)
    approval_status: Optional[str] = Field(None, description="Pending, Approved, Rejected, Suspended")
    rejection_reason: Optional[str] = None
    # F1: profile fields
    organization_name: Optional[str] = Field(None, max_length=255)
    license_number: Optional[str] = Field(None, max_length=100)
    regulatory_number: Optional[str] = Field(None, max_length=100)
    contact_person: Optional[str] = Field(None, max_length=255)
    phone: Optional[str] = Field(None, max_length=50)
    address: Optional[str] = None
    city: Optional[str] = Field(None, max_length=100)
    state: Optional[str] = Field(None, max_length=100)
    country: Optional[str] = Field(None, max_length=100)
    postal_code: Optional[str] = Field(None, max_length=20)

class UserResponse(UserBase):
    id: str
    # F1: approval fields exposed in responses
    approval_status: str = "Approved"
    approved_by: Optional[str] = None
    approved_at: Optional[datetime] = None
    rejection_reason: Optional[str] = None
    created_by_id: Optional[str] = None
    # F1: profile fields
    organization_name: Optional[str] = None
    license_number: Optional[str] = None
    regulatory_number: Optional[str] = None
    contact_person: Optional[str] = None
    phone: Optional[str] = None
    address: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    country: Optional[str] = None
    postal_code: Optional[str] = None
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class UserProfileUpdate(BaseModel):
    """Self-service profile fields; username, role, approval and password are excluded."""
    email: Optional[EmailStr] = None
    organization_name: Optional[str] = Field(None, max_length=255)
    license_number: Optional[str] = Field(None, max_length=100)
    regulatory_number: Optional[str] = Field(None, max_length=100)
    contact_person: Optional[str] = Field(None, max_length=255)
    phone: Optional[str] = Field(None, max_length=50)
    address: Optional[str] = None
    city: Optional[str] = Field(None, max_length=100)
    state: Optional[str] = Field(None, max_length=100)
    country: Optional[str] = Field(None, max_length=100)
    postal_code: Optional[str] = Field(None, max_length=20)
    profile_description: Optional[str] = Field(None, max_length=2000)
    designation: Optional[str] = Field(None, max_length=150)
    operating_region: Optional[str] = Field(None, max_length=255)
    department: Optional[str] = Field(None, max_length=255)


class UserProfileResponse(UserResponse):
    profile_photo: Optional[str] = None
    profile_description: Optional[str] = None
    designation: Optional[str] = None
    operating_region: Optional[str] = None
    department: Optional[str] = None


# F1: Admin approval action schemas
class UserApprovalAction(BaseModel):
    rejection_reason: Optional[str] = None  # required when rejecting


# ---------------------------------------------------------------------------
# Medicine Schemas
# ---------------------------------------------------------------------------
class MedicineBase(BaseModel):
    name: str = Field(..., max_length=255)
    code: str = Field(..., max_length=100)
    description: Optional[str] = None
    min_temp: float
    max_temp: float
    min_humidity: float
    max_humidity: float
    generic_name: Optional[str] = None
    brand_name: Optional[str] = None
    manufacturer_name: Optional[str] = None
    license_number: Optional[str] = None
    dosage_form: Optional[str] = None
    strength: Optional[str] = None
    shelf_life: Optional[str] = None
    image_data: Optional[str] = None
    # F4: composition / active ingredients
    composition: Optional[str] = None

class MedicineCreate(BaseModel):
    name: str = Field(..., max_length=255)
    code: str = Field(..., max_length=100)
    description: Optional[str] = None
    min_temp: float
    max_temp: float
    min_humidity: float
    max_humidity: float
    generic_name: str = Field(..., max_length=255)
    brand_name: str = Field(..., max_length=255)
    manufacturer_name: str = Field(..., max_length=255)
    license_number: str = Field(..., max_length=100)
    dosage_form: str = Field(..., max_length=100)
    strength: str = Field(..., max_length=100)
    shelf_life: str = Field(..., max_length=100)
    image_data: str
    # F4: composition / active ingredients (separate from description)
    composition: Optional[str] = None
    # F1: optional additional evidence images
    packaging_image: Optional[str] = None
    license_image: Optional[str] = None

class MedicineUpdate(BaseModel):
    name: Optional[str] = Field(None, max_length=255)
    code: Optional[str] = Field(None, max_length=100)
    description: Optional[str] = None
    min_temp: Optional[float] = None
    max_temp: Optional[float] = None
    min_humidity: Optional[float] = None
    max_humidity: Optional[float] = None
    generic_name: Optional[str] = None
    brand_name: Optional[str] = None
    manufacturer_name: Optional[str] = None
    license_number: Optional[str] = None
    dosage_form: Optional[str] = None
    strength: Optional[str] = None
    shelf_life: Optional[str] = None
    image_data: Optional[str] = None
    # F4: composition / active ingredients
    composition: Optional[str] = None
    # F1: optional additional evidence images
    packaging_image: Optional[str] = None
    license_image: Optional[str] = None

class MedicineResponse(MedicineBase):
    id: str
    qr_code_value: Optional[str] = None
    manufacturer_id: Optional[str] = None
    # F1: approval lifecycle fields
    approval_status: str = "Approved"
    submitted_at: Optional[datetime] = None
    approved_by: Optional[str] = None
    approved_at: Optional[datetime] = None
    rejection_reason: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# F1: Admin medicine approval action schema
class MedicineApprovalAction(BaseModel):
    rejection_reason: Optional[str] = None  # required when rejecting


# ---------------------------------------------------------------------------
# F4: Admin medicine approval schemas
# ---------------------------------------------------------------------------
class MedicineRejectRequest(BaseModel):
    rejection_reason: str = Field(..., min_length=1, description="Mandatory rejection reason")


class MedicineAdminResponse(MedicineResponse):
    """Admin-only medicine detail that includes sensitive compliance evidence."""
    packaging_image: Optional[str] = None
    license_image: Optional[str] = None
    manufacturer_org: Optional[str] = None

    class Config:
        from_attributes = True


# ---------------------------------------------------------------------------
# Telemetry Schemas
# ---------------------------------------------------------------------------
class TelemetryBase(BaseModel):
    batch_id: str
    temperature: float
    humidity: float
    # GPS is optional for DHT11-only devices, but supplied coordinates must be real geographic values.
    gps_latitude: Optional[float] = Field(None, ge=-90, le=90)
    gps_longitude: Optional[float] = Field(None, ge=-180, le=180)
    device_id: str = Field(..., max_length=100)
    sensor_status: Optional[str] = Field("OK", description="Sensor status: OK, ERROR, or CALIBRATING")


class TelemetryCreate(TelemetryBase):
    @validator("sensor_status")
    def validate_sensor_status(cls, v: str) -> str:
        allowed = {"OK", "ERROR", "CALIBRATING"}
        if v is None:
            return "OK"
        normalized = str(v).strip().upper()
        if normalized not in allowed:
            raise ValueError(f"sensor_status must be one of {sorted(allowed)}, got '{v}'")
        return normalized


class TelemetryResponse(TelemetryBase):
    id: str
    timestamp: datetime

    class Config:
        from_attributes = True


# ---------------------------------------------------------------------------
# Alert Schemas
# ---------------------------------------------------------------------------
class AlertBase(BaseModel):
    batch_id: str
    telemetry_id: Optional[str] = None
    type: str = Field(..., max_length=50, description="TemperatureBreach, HumidityBreach, etc.")
    severity: str = Field(..., max_length=50, description="Low, Medium, High, Critical")
    message: str
    status: Optional[str] = "Active"

class AlertCreate(AlertBase):
    pass

class AlertResponse(AlertBase):
    id: str
    timestamp: datetime
    medicine_name: Optional[str] = None
    temperature: Optional[float] = None
    humidity: Optional[float] = None
    device_id: Optional[str] = None
    gps_latitude: Optional[float] = None
    gps_longitude: Optional[float] = None

    class Config:
        from_attributes = True


# ---------------------------------------------------------------------------
# BlockchainTransaction Schemas
# ---------------------------------------------------------------------------
class BlockchainTransactionBase(BaseModel):
    # batch_id is nullable in the database (e.g. RegisterMedicine events have no batch).
    # Treat it as Optional here so listing endpoints do not 500 when a NULL row exists.
    batch_id: Optional[str] = None
    tx_hash: str = Field(..., max_length=255)
    from_address: str = Field(..., max_length=255)
    to_address: Optional[str] = Field(None, max_length=255)
    action: str = Field(..., max_length=100)
    block_number: Optional[int] = None
    block_hash: Optional[str] = None

class BlockchainTransactionCreate(BlockchainTransactionBase):
    pass

class BlockchainTransactionResponse(BlockchainTransactionBase):
    id: str
    timestamp: datetime

    class Config:
        from_attributes = True


# ---------------------------------------------------------------------------
# RedistributionSuggestion Schemas
# ---------------------------------------------------------------------------
class RedistributionSuggestionBase(BaseModel):
    batch_id: str
    source_owner_id: str
    target_owner_id: str
    suggested_quantity: int
    reason: Optional[str] = None
    ai_confidence_score: float
    status: Optional[str] = "Pending"

class RedistributionSuggestionCreate(RedistributionSuggestionBase):
    pass

class RedistributionSuggestionResponse(RedistributionSuggestionBase):
    id: str
    created_at: datetime

    class Config:
        from_attributes = True


# ---------------------------------------------------------------------------
# Redistribution Request Schemas (Hospital-to-Hospital manual workflow)
# ---------------------------------------------------------------------------
class RedistributionRequestBase(BaseModel):
    batch_id: str
    requesting_hospital_id: str
    target_hospital_id: str
    requested_quantity: int
    reason: Optional[str] = None
    status: Optional[str] = "REQUESTED"

class RedistributionRequestCreate(RedistributionRequestBase):
    requesting_hospital_id: Optional[str] = None

class RedistributionRequestUpdate(BaseModel):
    status: Optional[str] = None
    dispatched_at: Optional[datetime] = None
    received_at: Optional[datetime] = None

class RedistributionRequestResponse(RedistributionRequestBase):
    id: str
    dispatched_at: Optional[datetime] = None
    received_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# ---------------------------------------------------------------------------
# Batch Schemas
# ---------------------------------------------------------------------------
class BatchBase(BaseModel):
    batch_number: str = Field(..., max_length=100)
    medicine_id: str
    manufacturer_id: str
    current_owner_id: str
    quantity: int
    manufacture_date: datetime
    expiry_date: datetime
    status: Optional[str] = "Created"
    qr_code_hash: Optional[str] = None
    ipfs_hash: Optional[str] = Field(None, max_length=255)
    smart_contract_address: Optional[str] = Field(None, max_length=255)
    parent_batch_id: Optional[str] = Field(None, max_length=36)
    ai_decision_status: Optional[str] = None
    ai_decision_priority: Optional[str] = None
    ai_recommendation_msg: Optional[str] = None
    ai_last_analyzed: Optional[datetime] = None

class BatchCreate(BatchBase):
    pass

class BatchUpdate(BaseModel):
    batch_number: Optional[str] = Field(None, max_length=100)
    medicine_id: Optional[str] = None
    manufacturer_id: Optional[str] = None
    current_owner_id: Optional[str] = None
    quantity: Optional[int] = None
    manufacture_date: Optional[datetime] = None
    expiry_date: Optional[datetime] = None
    status: Optional[str] = None
    qr_code_hash: Optional[str] = None
    ipfs_hash: Optional[str] = None
    smart_contract_address: Optional[str] = None
    ai_decision_status: Optional[str] = None
    ai_decision_priority: Optional[str] = None
    ai_recommendation_msg: Optional[str] = None
    ai_last_analyzed: Optional[datetime] = None

class BatchResponse(BatchBase):
    id: str
    created_at: datetime
    medicine: Optional[MedicineResponse] = None
    current_owner: Optional[UserResponse] = None
    blockchain_tx_hash: Optional[str] = None
    blockchain_registration_status: Optional[str] = None

    class Config:
        from_attributes = True


class BatchExpiryResponse(BaseModel):
    batch_id: str
    batch_number: str
    medicine_name: str
    quantity: int
    expiration_date: datetime
    days_remaining: int
    expiry_status: str
    current_owner_name: Optional[str]
    redistribution_available: bool

    class Config:
        from_attributes = False


class BatchSpoilagePredictionResponse(BaseModel):
    batch_id: str
    batch_number: str
    medicine_name: str
    prediction_status: str
    risk_score: Optional[int]
    prediction_label: str
    reason: str
    temperature_status: str
    humidity_status: str
    latest_temperature: Optional[float]
    latest_humidity: Optional[float]
    allowed_temperature: str
    allowed_humidity: str
    out_of_range_readings: int
    total_readings_analyzed: int
    latest_telemetry_timestamp: Optional[str]
    data_available: bool

    class Config:
        from_attributes = False


# ---------------------------------------------------------------------------
# AuditLog Schemas
# ---------------------------------------------------------------------------
class AuditLogBase(BaseModel):
    user_id: Optional[str] = None
    action: str = Field(..., max_length=255)
    table_name: Optional[str] = Field(None, max_length=100)
    record_id: Optional[str] = None
    old_value: Optional[str] = None
    new_value: Optional[str] = None

class AuditLogCreate(AuditLogBase):
    pass

class AuditLogResponse(AuditLogBase):
    id: str
    timestamp: datetime

    class Config:
        from_attributes = True


# ---------------------------------------------------------------------------
# IoTDevice Schemas
# ---------------------------------------------------------------------------
class IoTDeviceBase(BaseModel):
    device_id: str = Field(..., max_length=100)
    device_name: str = Field(..., max_length=255)
    device_type: str = Field("DHT11", max_length=50)
    sensor_type: Optional[str] = Field(None, max_length=50)
    batch_id: Optional[str] = None
    facility_id: Optional[str] = None
    status: str = Field("Active", max_length=50)
    location: Optional[str] = Field(None, max_length=255)
    last_seen: Optional[datetime] = None
    last_temperature: Optional[float] = None
    last_humidity: Optional[float] = None

class IoTDeviceCreate(IoTDeviceBase):
    manufacturer_id: str

class IoTDeviceUpdate(BaseModel):
    device_name: Optional[str] = Field(None, max_length=255)
    device_type: Optional[str] = Field(None, max_length=50)
    sensor_type: Optional[str] = Field(None, max_length=50)
    batch_id: Optional[str] = None
    facility_id: Optional[str] = None
    manufacturer_id: Optional[str] = None
    status: Optional[str] = Field(None, max_length=50)
    location: Optional[str] = Field(None, max_length=255)
    last_seen: Optional[datetime] = None
    last_temperature: Optional[float] = None
    last_humidity: Optional[float] = None

class IoTDeviceResponse(IoTDeviceBase):
    id: str
    manufacturer_id: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# ---------------------------------------------------------------------------
# BatchTransfer Schemas
# ---------------------------------------------------------------------------
class BatchTransferBase(BaseModel):
    batch_id: str
    sender_id: Optional[str] = None
    receiver_id: Optional[str] = None
    from_role: Optional[str] = None
    to_role: Optional[str] = None
    from_location: Optional[str] = None
    to_location: Optional[str] = None
    status: Optional[str] = "IN_TRANSIT"
    dispatched_at: Optional[datetime] = None
    received_at: Optional[datetime] = None
    quantity: Optional[int] = None
    blockchain_tx_hash: Optional[str] = None
    current_temperature: Optional[float] = None
    current_humidity: Optional[float] = None
    cold_chain_status: Optional[str] = None
    notes: Optional[str] = None


class BatchTransferCreate(BatchTransferBase):
    pass


class BatchTransferUpdate(BaseModel):
    status: Optional[str] = None
    received_at: Optional[datetime] = None
    current_temperature: Optional[float] = None
    current_humidity: Optional[float] = None
    cold_chain_status: Optional[str] = None
    notes: Optional[str] = None


class BatchTransferResponse(BatchTransferBase):
    id: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
