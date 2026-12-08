import io
from flask import Blueprint, Response, current_app, render_template, request
from flask_login import current_user, login_required

from app.models.review import AnalysisBatch
from app.services.review_queries import build_filtered_reviews_query

dashboard_bp = Blueprint("dashboard", __name__)


def _services():
    return current_app.extensions["services"]


@dashboard_bp.route("/")
@login_required
def overview():
    svc = _services()
    summary = svc["analytics"].get_dashboard_summary(current_user.id)
    engine_status = svc["orchestrator"].engine_status()
    return render_template(
        "dashboard/overview.html",
        summary=summary,
        engine_status=engine_status,
        active_nav="overview",
    )


@dashboard_bp.route("/analyze")
@login_required
def analyze():
    svc = _services()
    engine_status = svc["orchestrator"].engine_status()
    return render_template(
        "dashboard/analyze.html",
        engine_status=engine_status,
        max_chars=current_app.config.get("MAX_REVIEW_CHARS", 5000),
        active_nav="analyze",
    )


@dashboard_bp.route("/bulk")
@login_required
def bulk():
    svc = _services()
    engine_status = svc["orchestrator"].engine_status()
    batches = (
        AnalysisBatch.query.filter_by(user_id=current_user.id)
        .order_by(AnalysisBatch.created_at.desc())
        .limit(20)
        .all()
    )
    return render_template(
        "dashboard/bulk.html",
        engine_status=engine_status,
        batches=batches,
        max_rows=current_app.config.get("MAX_CSV_ROWS", 0),
        max_mb=current_app.config.get("MAX_CONTENT_LENGTH_MB", 0),
        active_nav="bulk",
    )


@dashboard_bp.route("/bulk/template")
@login_required
def download_csv_template():
    template_csv = (
        "product_name,product_category,rating,review_text\n"
        "\"Studio Wireless Headphones\",\"Audio\",5,\"Crystal clear sound and battery easily lasts all week.\"\n"
        "\"ErgoMesh Office Chair\",\"Furniture\",2,\"Lumbar support snapped after two weeks and assembly instructions were unclear.\"\n"
        "\"Smart Kettle Pro\",\"Kitchen\",3,\"Heats water quickly as advertised, though the lid feels slightly loose.\"\n"
        "\"USB-C Travel Hub\",\"Accessories\",5,\"Compact, solid aluminum build, and handles dual 4K monitors without overheating.\"\n"
    )
    return Response(
        io.BytesIO(template_csv.encode("utf-8")),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=sample_reviews_template.csv"},
    )


@dashboard_bp.route("/history")
@login_required
def history():
    q = (request.args.get("q") or "").strip()
    sentiment = (request.args.get("sentiment") or "").strip().lower()
    source = (request.args.get("source") or "").strip().lower()
    page = max(1, request.args.get("page", 1, type=int))
    per_page = current_app.config.get("HISTORY_PAGE_SIZE", 20)

    query = build_filtered_reviews_query(
        current_user.id,
        q=q,
        sentiment=sentiment,
        source=source,
    )

    pagination = query.paginate(page=page, per_page=per_page, error_out=False)
    items = [rev.to_dict() for rev in pagination.items]

    return render_template(
        "dashboard/history.html",
        reviews=items,
        pagination=pagination,
        filters={"q": q, "sentiment": sentiment, "source": source},
        engine_status=_services()["orchestrator"].engine_status(),
        active_nav="history",
    )


@dashboard_bp.route("/model-metrics")
@login_required
def model_metrics():
    svc = _services()
    svc["orchestrator"].sync_model_run_from_artifact()
    metrics = svc["analytics"].get_active_model_metrics()
    engine_status = svc["orchestrator"].engine_status()

    return render_template(
        "dashboard/model_metrics.html",
        metrics=metrics,
        engine_status=engine_status,
        active_nav="model_metrics",
    )
