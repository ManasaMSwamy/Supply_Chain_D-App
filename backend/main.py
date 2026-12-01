import os
from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

from .database import engine, Base, SessionLocal, seed_db
from .database.migrate_profile_fields import run_migration as run_profile_migration
from .database.migrate_batch_transfers import run_migration as run_batch_transfers_migration
from .database.migrate_f1 import run_migration as run_f1_migration
from .routes import (
    auth_router,
    admin_router,
    users_router,
    medicines_router,
    batches_router,
    batch_router,
    telemetry_router,
    blockchain_router,
    ipfs_router,
    ai_router,
    alerts_router,
    reports_router,
    verify_router,
    iot_devices_router,
    chatbot_router,
    redistribution_router,
    dose_usage_router,
    batch_transfers_router,
    tracking_router,
    ml_router,
    analytics_router,
    wallet_router,
    chain_operations_router,
)

# Initialize database tables
try:
    Base.metadata.create_all(bind=engine)
    # ``create_all`` does not add columns to an existing users table.  Keep the
    # self-service profile additions available for existing installations.
    run_profile_migration()
    run_batch_transfers_migration()
    run_f1_migration()
    # Seed default data
    db = SessionLocal()
    try:
        seed_db(db)
    finally:
        db.close()
except Exception as e:
    print(f"Database initialization warning: {e}")

app = FastAPI(
    title="SupplyChain D-App Supply Chain IoT & Blockchain API",
    description="Backend API for pharmaceutical tracking, safety monitoring, compliance ledger, and AI redistribution forecasting.",
    version="1.0.0",
)

# CORS Configuration
# Comma-separated list via CORS_ORIGINS (default "*" = allow all). The frontend
# authenticates with a Bearer token (not cookies), so credentials are disabled;
# allow_credentials=True together with allow_origins=["*"] is invalid per the
# Fetch spec and is rejected by browsers.
_cors_env = os.getenv("CORS_ORIGINS", "*")
origins = [o.strip() for o in _cors_env.split(",") if o.strip()] or ["*"]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Custom Exception Handlers
@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail},
    )

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={"detail": exc.errors()},
    )

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "An unexpected internal server error occurred.", "error": str(exc)},
    )

# JWT Auth Middleware (runs on request/response cycle)
@app.middleware("http")
async def jwt_auth_middleware(request: Request, call_next):
    # Custom logger / trace header injector / optional authorization pre-checks
    # Actual JWT validation and role checking is implemented in backend/auth/dependencies.py
    response = await call_next(request)
    return response

# API Router Registration under /api prefix
api_prefix = "/api"
app.include_router(auth_router, prefix=api_prefix)
app.include_router(admin_router, prefix=api_prefix)
app.include_router(users_router, prefix=api_prefix)
app.include_router(medicines_router, prefix=api_prefix)
app.include_router(batches_router, prefix=api_prefix)
app.include_router(batch_router, prefix=api_prefix)
app.include_router(telemetry_router, prefix=api_prefix)
app.include_router(blockchain_router, prefix=api_prefix)
app.include_router(ipfs_router, prefix=api_prefix)
app.include_router(ai_router, prefix=api_prefix)
app.include_router(alerts_router, prefix=api_prefix)
app.include_router(reports_router, prefix=api_prefix)
app.include_router(verify_router) # Support both /verify and /api/verify
app.include_router(iot_devices_router, prefix=api_prefix)
app.include_router(chatbot_router, prefix=api_prefix)
app.include_router(redistribution_router, prefix=api_prefix)
app.include_router(dose_usage_router, prefix=api_prefix)
app.include_router(batch_transfers_router, prefix=api_prefix)
app.include_router(tracking_router, prefix=api_prefix)
app.include_router(ml_router, prefix=api_prefix)
app.include_router(analytics_router, prefix=api_prefix)
app.include_router(wallet_router, prefix=api_prefix)
app.include_router(chain_operations_router, prefix=api_prefix)


@app.get("/")
async def root():
    return {
        "message": "Welcome to SupplyChain D-App IoT & Blockchain Ledger API",
        "documentation": "/docs",
        "status": "healthy"
    }

# Health check endpoint (used by the frontend to verify backend reachability)
@app.get("/api/health")
async def health():
    return {"status": "ok"}

