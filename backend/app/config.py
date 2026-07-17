from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    APP_NAME: str = "GeoPin AI"

    # Database
    DATABASE_URL: str

    # JWT auth
    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # Google login OAuth (distinct from GBP-scoped OAuth below)
    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = ""
    GOOGLE_OAUTH_REDIRECT_URI: str = "http://localhost:8000/api/v1/auth/google/callback"

    # Frontend
    FRONTEND_URL: str = "http://localhost:3000"

    # GBP-scoped OAuth (separate from login OAuth; used by the GBP module
    # to connect a client's Google Business Profile account)
    GBP_OAUTH_CLIENT_ID: str = ""
    GBP_OAUTH_CLIENT_SECRET: str = ""
    GBP_OAUTH_REDIRECT_URI: str = ""
    GBP_API_BASE_URL: str = "https://mybusinessbusinessinformation.googleapis.com/v1"
    # Reviews live on the legacy My Business API v4 host, not the Business
    # Information API host above — Google never migrated reviews to the
    # newer split API surface.
    GBP_REVIEWS_API_BASE_URL: str = "https://mybusiness.googleapis.com/v4"

    # Fernet key used to encrypt GBP OAuth tokens at rest (separate from SECRET_KEY)
    TOKEN_ENCRYPTION_KEY: str = ""

    # AI provider layer
    AI_PROVIDER: str = "anthropic"  # "anthropic" | "openai"
    ANTHROPIC_API_KEY: str = ""
    OPENAI_API_KEY: str = ""
    AI_MODEL_ONBOARDING: str = "claude-sonnet-5"
    AI_MODEL_REVIEW_REPLY: str = "claude-sonnet-5"
    AI_MODEL_AUDIT_INSIGHTS: str = "claude-sonnet-5"
    RATE_LIMIT_AI_PER_HOUR: int = 50

    class Config:
        env_file = ".env"


settings = Settings()
