from __future__ import annotations

import os
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Settings:
    app_name: str = "AEGIS City"
    env: str = field(default_factory=lambda: os.getenv("AEGIS_ENV", "development"))
    log_level: str = field(default_factory=lambda: os.getenv("AEGIS_LOG_LEVEL", "INFO"))
    secret_key: str = field(
        default_factory=lambda: os.getenv(
            "AEGIS_SECRET_KEY", "aegis-city-demo-secret-key-change-in-production"
        )
    )
    infra_mode: str = field(default_factory=lambda: os.getenv("AEGIS_INFRA_MODE", "auto"))
    database_url: str = field(
        default_factory=lambda: os.getenv(
            "DATABASE_URL", "postgresql://aegis:aegis_dev_pass@localhost:5432/aegis_city"
        )
    )
    sqlite_fallback_path: str = field(
        default_factory=lambda: os.getenv("SQLITE_FALLBACK_PATH", "./data/aegis_city.db")
    )
    redis_url: str = field(
        default_factory=lambda: os.getenv("REDIS_URL", "redis://localhost:6379/0")
    )
    minio_endpoint: str = field(
        default_factory=lambda: os.getenv("MINIO_ENDPOINT", "localhost:9000")
    )
    minio_access_key: str = field(
        default_factory=lambda: os.getenv("MINIO_ACCESS_KEY", "minioadmin")
    )
    minio_secret_key: str = field(
        default_factory=lambda: os.getenv("MINIO_SECRET_KEY", "minioadmin123")
    )
    minio_bucket: str = field(
        default_factory=lambda: os.getenv("MINIO_BUCKET", "aegis-evidence")
    )
    minio_secure: bool = field(
        default_factory=lambda: os.getenv("MINIO_SECURE", "false").lower() == "true"
    )
    otel_service_name: str = field(
        default_factory=lambda: os.getenv("OTEL_SERVICE_NAME", "aegis-city-backend")
    )
    otel_endpoint: str = field(
        default_factory=lambda: os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "")
    )
    llm_provider: str = field(
        default_factory=lambda: os.getenv("AEGIS_LLM_PROVIDER", "none")
    )
    llm_api_key: str = field(
        default_factory=lambda: os.getenv("AEGIS_LLM_API_KEY", "")
    )
    local_artifact_dir: str = field(
        default_factory=lambda: os.getenv("LOCAL_ARTIFACT_DIR", "./data/artifacts")
    )


settings = Settings()
