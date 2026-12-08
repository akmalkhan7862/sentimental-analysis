from flask import Blueprint, Response, current_app, jsonify, request
from flask_login import current_user, login_required

from app.extensions import db
from app.models.review import AnalysisBatch, Review
from app.services.orchestrator import ServiceUnavailableError
from app.utils.validators import InputValidationError, validate_review_payload

api_bp = Blueprint("api", __name__, url_prefix="/api/v1")


def _services():
    return current_app.extensions["services"]


@api_bp.route("/analyze", methods=["POST"])
@login_required
def analyze_single_review():
    payload = request.get_json(silent=True)
    max_chars = current_app.config.get("MAX_REVIEW_CHARS", 5000)

    try:
        validated = validate_review_payload(payload, max_chars=max_chars)
        result = _services()["orchestrator"].analyze_single(
            user_id=current_user.id,
            review_text=validated["review_text"],
            engine_mode=validated["engine"],
            product_name=validated["product_name"],
            product_category=validated["product_category"],
        )
        return jsonify({"data": result}), 201
    except InputValidationError as exc:
        return jsonify({"error": "validation_error", "message": exc.message, "field": exc.field}), 400
    except ServiceUnavailableError as exc:
        return jsonify({"error": "engine_unavailable", "message": str(exc)}), 503


@api_bp.route("/bulk", methods=["POST"])
@login_required
def analyze_bulk_csv():
    file_storage = request.files.get("file")
    engine_mode = request.form.get("engine", "custom_ml")
    text_column = request.form.get("text_column") or None
    product_column = request.form.get("product_column") or None

    try:
        batch = _services()["csv"].process_upload(
            user_id=current_user.id,
            file_storage=file_storage,
            engine_mode=engine_mode,
            text_column=text_column,
            product_column=product_column,
        )
        return jsonify({"data": batch.to_dict()}), 201
    except InputValidationError as exc:
        return jsonify({"error": "validation_error", "message": exc.message, "field": exc.field}), 400


@api_bp.route("/bulk/<int:batch_id>/export", methods=["GET"])
@login_required
def export_bulk_batch(batch_id: int):
    batch = AnalysisBatch.query.filter_by(id=batch_id, user_id=current_user.id).first()
    if batch is None:
        return jsonify({"error": "not_found", "message": "Batch not found."}), 404

    csv_content = _services()["csv"].export_batch_csv(batch)
    safe_name = batch.filename.rsplit(".", 1)[0]
    return Response(
        csv_content,
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{safe_name}_results.csv"'},
    )


@api_bp.route("/bulk/<int:batch_id>/summary", methods=["GET"])
@login_required
def get_bulk_batch_summary(batch_id: int):
    summary = _services()["analytics"].get_batch_summary(current_user.id, batch_id)
    if summary is None:
        return jsonify({"error": "not_found", "message": "Batch not found."}), 404
    return jsonify({"data": summary})


@api_bp.route("/bulk/<int:batch_id>", methods=["DELETE"])
@login_required
def delete_bulk_batch(batch_id: int):
    batch = AnalysisBatch.query.filter_by(id=batch_id, user_id=current_user.id).first()
    if batch is None:
        return jsonify({"error": "not_found", "message": "Batch not found."}), 404

    deleted_reviews = Review.query.filter_by(user_id=current_user.id, batch_id=batch.id).delete(
        synchronize_session=False
    )
    db.session.delete(batch)
    db.session.commit()
    return jsonify({
        "message": "Dataset batch deleted.",
        "deleted_reviews": deleted_reviews,
    })
