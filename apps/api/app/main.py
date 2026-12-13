from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from app.core.config import settings
from app.core.database import engine, Base, SessionLocal
from app.models import BusinessModel, LeadModel, WebsiteAuditModel, SignalDefinition, DetectedOpportunity
from app.api.routes import discovery, leads, website_audits, intelligence
from app.services.intelligence import intelligence_service

# Create database tables in development only. In production the schema is
# owned by Alembic migrations (alembic upgrade head) — never create_all.
if settings.ENVIRONMENT != "production":
    Base.metadata.create_all(bind=engine)

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: Seed signal definitions safely using a dedicated session
    db = SessionLocal()
    try:
        intelligence_service.seed_signal_definitions(db)
    except Exception as e:
        import logging
        logging.getLogger(__name__).error("Failed to seed signal definitions on startup: %s", str(e))
    finally:
        db.close()
    yield
    # Shutdown: clean up if needed

app = FastAPI(
    title="ProspectLens API",
    description="Open-source business discovery and website intelligence platform.",
    version="0.1.0",
    lifespan=lifespan,
)

_cors_origins = [o.strip() for o in settings.CORS_ORIGINS.split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins or ["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(discovery.router, prefix="/api/v1/discovery", tags=["discovery"])
app.include_router(leads.router, prefix="/api/v1/leads", tags=["leads"])
app.include_router(intelligence.router, prefix="/api/v1/intelligence", tags=["intelligence"])
app.include_router(website_audits.router, prefix="/api/v1", tags=["website-audits"])


@app.get("/")
async def root():
    return {
        "name": "ProspectLens",
        "version": "0.1.0",
        "status": "running",
    }


@app.get("/health")
async def health():
    return {
        "status": "healthy",
        "service": "prospectlens-api",
    }


@app.get("/api/v1/meta")
async def metadata():
    return {
        "product": "ProspectLens",
        "version": "0.1.0",
        "environment": "development",
        "discovery_providers": ["openstreetmap"],
        "features": {
            "business_discovery": True,
            "website_detection": True,
            "lead_scoring": True,
            "ai_analysis": False,
        },
    }
