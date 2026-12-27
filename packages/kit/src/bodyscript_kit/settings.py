from pydantic_settings import BaseSettings, SettingsConfigDict


class ServiceSettings(BaseSettings):
    """Settings every service shares. Read from BODYSCRIPT_* environment variables (or .env)."""

    model_config = SettingsConfigDict(env_prefix="BODYSCRIPT_", env_file=".env", extra="ignore")

    service_name: str = "service"
    environment: str = "local"
    log_level: str = "INFO"
    cors_origins: list[str] = ["http://localhost:3000"]

    database_url: str = "sqlite+aiosqlite:///:memory:"
    rabbitmq_url: str | None = None
    temporal_address: str = "localhost:7233"
    temporal_namespace: str = "default"

    valkey_url: str | None = None  # rate limits; without it nothing is limited (tests, quick local runs)
    requests_per_minute: int = 300  # per account and service; the app itself needs about 40

    s3_endpoint_url: str | None = None  # MinIO locally; leave empty for AWS-style hosts
    s3_access_key: str | None = None
    s3_secret_key: str | None = None
    s3_region: str = "us-east-1"
    s3_bucket: str = "bodyscript"
    local_storage_dir: str | None = None  # use a folder instead of S3 (tests, quick local runs)

    auth_issuer: str = "http://localhost:8080/realms/bodyscript"
    auth_jwks_url: str | None = None  # defaults to the issuer's certs endpoint
    auth_audience: str | None = None

    @property
    def jwks_url(self) -> str:
        return self.auth_jwks_url or f"{self.auth_issuer}/protocol/openid-connect/certs"
