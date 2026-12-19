"""Application settings loaded from environment / .env (pydantic-settings)."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    app_name: str = "MathTricks API"
    environment: str = "local"  # local | staging | production
    debug: bool = True
    docs_enabled: bool = True
    log_level: str = "INFO"
    secret_key: str = "change-me-in-production"

    database_url: str = "postgresql+psycopg://mathtricks:mathtricks@localhost:5432/mathtricks"
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "redis://localhost:6379/1"
    celery_result_backend: str = "redis://localhost:6379/2"

    cors_origins: str = "http://localhost:3000,http://localhost:5173,http://localhost:8080"
    sentry_dsn: str = ""

    # --- Auth (Phase 4) ---
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 30
    mfa_pending_expire_minutes: int = 5
    frontend_base_url: str = "http://localhost:5173"
    # Phase 15 (D-059): absolute base for canonicals, OG tags and sitemap.
    public_site_url: str = "http://localhost:8000"
    # Phase 15 (D-061): where the public contact form delivers messages.
    contact_inbox: str = "hello@mathtricks.local"
    # D-145: secure by default. An admin who has not enrolled cannot sign in
    # to the admin surface at all; the login answers a correct password with
    # the D-144 enrolment pass and /admin/mfa, so a fresh install bootstraps
    # instead of deadlocking. Set REQUIRE_ADMIN_MFA=false to run without it.
    require_admin_mfa: bool = True
    google_client_ids: str = ""  # comma-separated OAuth client IDs (empty = google login not configured)

    # --- Email ---
    email_backend: str = "log"  # log | smtp
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from: str = "noreply@mathtricks.local"

    s3_endpoint_url: str = "http://localhost:9000"
    s3_access_key: str = "minioadmin"
    s3_secret_key: str = "minioadmin"
    s3_bucket: str = "mathtricks"
    s3_region: str = "us-east-1"

    # --- Razorpay (D-171): empty everywhere by default, so local and CI
    # run with payments disabled (endpoints answer 503, no gateway calls).
    # The app reads key_id from the order response; the secret never
    # leaves the server.
    razorpay_key_id: str = ""
    razorpay_key_secret: str = ""
    razorpay_webhook_secret: str = ""

    # --- FCM (D-172b): empty everywhere by default, so push sending is
    # disabled (503) until the Firebase service-account key arrives.
    # The key travels base64-encoded so it fits a single .env line.
    fcm_project_id: str = ""
    fcm_service_account_b64: str = ""

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_production(self) -> bool:
        return self.environment == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()
