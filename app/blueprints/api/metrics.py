from flask import current_app, jsonify, request
from flask_login import current_user, login_required
from sqlalchemy import text

from app.blueprints.api.analyze import api_bp
from app.extensions import db


def _services():
    return current_app.extensions["services"]


@api_bp.route("/analytics", methods=["GET"])
@login_required
def get_analytics():
    days = min(365, max(7, request.args.get("days", 30, type=int)))
    summary = _services()["analytics"].get_dashboard_summary(current_user.id, days=days)
    return jsonify({"data": summary})


@api_bp.route("/model-metrics", methods=["GET"])
@login_required
def get_model_metrics():
    svc = _services()
    svc["orchestrator"].sync_model_run_from_artifact()
    metrics = svc["analytics"].get_active_model_metrics()
    return jsonify({
        "data": {
            "model_run": metrics,
            "engines": svc["orchestrator"].engine_status(),
        }
    })


@api_bp.route("/health", methods=["GET"])
def health_check():
    status = _services()["orchestrator"].engine_status()
    db_ok = True
    try:
        db.session.execute(text("SELECT 1"))
    except Exception:
        current_app.logger.exception("Database health check failed.")
        db.session.rollback()
        db_ok = False

    if not db_ok:
        return jsonify({
            "status": "unhealthy",
            "database": {"ok": False, "error": "Database connection unavailable."},
            "engines": status,
        }), 503

    return jsonify({
        "status": "ok",
        "database": {"ok": True},
        "engines": status,
    }), 200
