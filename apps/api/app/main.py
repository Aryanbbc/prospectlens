from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.database import engine, Base
from app.models import BusinessModel, LeadModel, WebsiteAuditModel
from app.api.routes import discovery, leads, website_audits

# Create database tables
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="ProspectLens API",
    description="Open-source business discovery and website intelligence platform.",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(discovery.router, prefix="/api/v1/discovery", tags=["discovery"])
app.include_router(leads.router, prefix="/api/v1/leads", tags=["leads"])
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
            "lead_scoring": False,
            "ai_analysis": False,
        },
    }
