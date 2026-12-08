import pytest

from app import create_app
from app.config import _build_database_uri


def test_sqlite_uri_builder_default_and_explicit(monkeypatch, tmp_path):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    default_uri = _build_database_uri(instance_path=tmp_path)
    assert default_uri == f"sqlite:///{tmp_path / 'sentiment_app.db'}"

    explicit_db = tmp_path / "explicit.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{explicit_db}")
    assert _build_database_uri() == f"sqlite:///{explicit_db}"

    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@localhost/db")
    with pytest.raises(RuntimeError, match="Only SQLite"):
        _build_database_uri()


def test_create_app_reads_runtime_env_dynamically(monkeypatch, tmp_path):
    custom_db = tmp_path / "dynamic_dev.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{custom_db}")
    monkeypatch.setenv("SECRET_KEY", "runtime-dev-secret-value")

    application = create_app("development")
    assert application.config["SQLALCHEMY_DATABASE_URI"] == f"sqlite:///{custom_db}"
    assert application.config["SECRET_KEY"] == "runtime-dev-secret-value"


def test_production_config_requires_strong_secret(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'prod.db'}")
    monkeypatch.setenv("SECRET_KEY", "dev-insecure-key-change-in-production")

    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        create_app("production")

    monkeypatch.setenv("SECRET_KEY", "a-very-strong-random-production-secret-key")
    application = create_app("production")
    assert application.config["SQLALCHEMY_DATABASE_URI"] == f"sqlite:///{tmp_path / 'prod.db'}"
