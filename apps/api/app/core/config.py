from typing import Optional
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    PROJECT_NAME: str = "ProspectLens"
    VERSION: str = "0.1.0"
    ENVIRONMENT: str = "development"
    DATABASE_URL: str = "sqlite:///./prospectlens.db"

    # Comma-separated browser origins allowed by CORS (frontend URLs).
    # Production example: "https://app.example.com,https://www.example.com"
    CORS_ORIGINS: str = "http://localhost:3000"

    # Clerk session-token verification (backend-only; never expose via
    # NEXT_PUBLIC_*). CLERK_JWT_KEY is the PEM public signing key from the
    # Clerk Dashboard (API keys page) — networkless verification, no secret
    # key required. CLERK_ISSUER is the instance Frontend API URL, e.g.
    # "https://<instance>.clerk.accounts.dev". CLERK_AUTHORIZED_PARTIES is a
    # comma-separated allowlist of frontend origins for the azp claim.
    CLERK_JWT_KEY: Optional[str] = None
    CLERK_ISSUER: str = ""
    CLERK_AUTHORIZED_PARTIES: str = ""

    # Discovery provider settings
    OVERPASS_URL: str = "https://api.overpass.ch/v1/interpreter"
    OVERPASS_API_KEY: Optional[str] = None
    NOMINATIM_URL: str = "https://nominatim.openstreetmap.org/search"
    OVERPASS_TIMEOUT: int = 25
    HTTP_TIMEOUT: float = 30.0
    CACHE_TTL_SECONDS: int = 3600
    SLOW_RESPONSE_THRESHOLD_MS: float = 2000.0

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

settings = Settings()
