import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

INSECURE_SECRET_DEFAULTS = {
    "",
    "dev-insecure-key-change-in-production",
    "replace-with-a-strong-random-secret-key",
}


def _build_database_uri(instance_path: str | Path | None = None) -> str:
    explicit_url = (os.getenv("DATABASE_URL") or "").strip()
    if explicit_url:
        if not explicit_url.startswith("sqlite:"):
            raise RuntimeError("Only SQLite databases are supported by this configuration.")
        return explicit_url

    db_dir = Path(instance_path) if instance_path else (BASE_DIR / "instance")
    return f"sqlite:///{db_dir / 'sentiment_app.db'}"


def validate_production_settings(secret_key: str | None) -> None:
    if not secret_key or secret_key.strip() in INSECURE_SECRET_DEFAULTS:
        raise RuntimeError(
            "Production configuration error: set a strong SECRET_KEY environment variable."
        )


def _resolve_path(raw_path: str, default_rel: str) -> str:
    candidate = Path(raw_path or default_rel)
    if not candidate.is_absolute():
        candidate = BASE_DIR / candidate
    return str(candidate)


class BaseConfig:
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-insecure-key-change-in-production")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}

    # Security & cookies
    WTF_CSRF_ENABLED = True
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"

    # ML artifacts
    ML_MODEL_PATH = _resolve_path(os.getenv("ML_MODEL_PATH", ""), "ml/artifacts/model.joblib")
    ML_METRICS_PATH = _resolve_path(os.getenv("ML_METRICS_PATH", ""), "ml/artifacts/metrics.json")

    # Input & upload limits (0 = unlimited)
    MAX_CONTENT_LENGTH_MB = int(os.getenv("MAX_CONTENT_LENGTH_MB", "0"))
    MAX_CONTENT_LENGTH = MAX_CONTENT_LENGTH_MB * 1024 * 1024 if MAX_CONTENT_LENGTH_MB > 0 else None
    MAX_CSV_ROWS = int(os.getenv("MAX_CSV_ROWS", "0"))
    MAX_REVIEW_CHARS = int(os.getenv("MAX_REVIEW_CHARS", "5000"))
    HISTORY_PAGE_SIZE = 20


class DevelopmentConfig(BaseConfig):
    DEBUG = True


class TestingConfig(BaseConfig):
    TESTING = True
    WTF_CSRF_ENABLED = False
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}


class ProductionConfig(BaseConfig):
    DEBUG = False
    SESSION_COOKIE_SECURE = True


CONFIG_MAP = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}
