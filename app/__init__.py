import os
from pathlib import Path

from flask import Flask, jsonify, redirect, request, url_for
from sqlalchemy import event
from sqlalchemy.engine import Engine

from app.config import (
    CONFIG_MAP,
    _build_database_uri,
    validate_production_settings,
)
from app.errors import register_error_handlers
from app.extensions import csrf, db, login_manager, migrate
from app.services import (
    AnalyticsService,
    AnalysisOrchestrator,
    BulkCSVService,
    CustomMLService,
)


@event.listens_for(Engine, "connect")
def _enable_sqlite_foreign_keys(dbapi_connection, connection_record) -> None:
    """Enforce foreign key constraints on SQLite connections."""
    if type(dbapi_connection).__module__.startswith("sqlite3"):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


def _configure_runtime_settings(app: Flask, env_name: str) -> None:
    """Resolve environment-driven SQLite DB and secret settings at app creation time."""
    if not app.config.get("TESTING"):
        app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", app.config.get("SECRET_KEY"))
        app.config["SQLALCHEMY_DATABASE_URI"] = _build_database_uri(instance_path=app.instance_path)
        app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {"pool_pre_ping": True}

        if env_name == "production":
            validate_production_settings(secret_key=app.config.get("SECRET_KEY"))


def create_app(config_name: str | None = None) -> Flask:
    app = Flask(__name__, instance_relative_config=True)

    env_name = (config_name or os.getenv("FLASK_ENV") or "development").lower()
    config_cls = CONFIG_MAP.get(env_name, CONFIG_MAP["development"])
    app.config.from_object(config_cls)

    Path(app.instance_path).mkdir(parents=True, exist_ok=True)
    _configure_runtime_settings(app, env_name)

    # Initialize Flask extensions
    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    csrf.init_app(app)

    @login_manager.unauthorized_handler
    def _unauthorized():
        if request.path.startswith("/api/"):
            return jsonify({"error": "unauthorized", "message": "Authentication is required."}), 401
        return redirect(url_for("auth.login", next=request.full_path if request.query_string else request.path))

    # Initialize application services
    ml_service = CustomMLService(
        model_path=app.config["ML_MODEL_PATH"],
        metrics_path=app.config["ML_METRICS_PATH"],
    )
    orchestrator = AnalysisOrchestrator(ml_service=ml_service)
    csv_service = BulkCSVService(
        ml_service=ml_service,
        max_rows=app.config["MAX_CSV_ROWS"],
        max_chars=app.config["MAX_REVIEW_CHARS"],
    )
    analytics_service = AnalyticsService()

    app.extensions["services"] = {
        "ml": ml_service,
        "orchestrator": orchestrator,
        "csv": csv_service,
        "analytics": analytics_service,
    }

    # Import models so SQLAlchemy / Alembic detect all metadata
    from app import models  # noqa: F401

    # Register blueprints
    from app.blueprints.api import api_bp
    from app.blueprints.auth import auth_bp
    from app.blueprints.dashboard import dashboard_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(api_bp)

    register_error_handlers(app)
    _register_cli_commands(app)

    return app


def _register_cli_commands(app: Flask) -> None:
    @app.cli.command("init-db")
    def init_db_command():
        """Create database tables (if missing) and sync active ML model metrics."""
        db.create_all()
        app.extensions["services"]["orchestrator"].sync_model_run_from_artifact()
        print("Database initialized.")
