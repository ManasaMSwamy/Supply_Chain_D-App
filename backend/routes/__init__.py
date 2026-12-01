from .auth import router as auth_router
from .admin import router as admin_router
from .users import router as users_router
from .medicines import router as medicines_router
from .batches import router as batches_router, batch_router
from .telemetry import router as telemetry_router
from .blockchain import router as blockchain_router
from .ipfs import router as ipfs_router
from .ai import router as ai_router
from .alerts import router as alerts_router
from .reports import router as reports_router
from .verify import router as verify_router
from .iot_devices import router as iot_devices_router
from .chatbot import router as chatbot_router
from .redistribution import router as redistribution_router
from .dose_usage import router as dose_usage_router
from .batch_transfers import router as batch_transfers_router
from .tracking import router as tracking_router
from .ml_router import router as ml_router
from .analytics import router as analytics_router
from .wallet import router as wallet_router
from .chain_operations import router as chain_operations_router

__all__ = [
    "auth_router",
    "admin_router",
    "users_router",
    "medicines_router",
    "batches_router",
    "batch_router",
    "telemetry_router",
    "blockchain_router",
    "ipfs_router",
    "ai_router",
    "alerts_router",
    "reports_router",
    "verify_router",
    "iot_devices_router",
    "chatbot_router",
    "redistribution_router",
    "dose_usage_router",
    "batch_transfers_router",
    "tracking_router",
    "ml_router",
    "analytics_router",
    "wallet_router",
    "chain_operations_router",
]
