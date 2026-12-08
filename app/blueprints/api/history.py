import csv
import io

from flask import Response, current_app, jsonify, request
from flask_login import current_user, login_required

from app.blueprints.api.analyze import api_bp
from app.extensions import db
from app.models.review import Review
from app.services.review_queries import build_filtered_reviews_query
from app.utils.validators import sanitize_csv_cell


def _filtered_reviews_query(user_id: int):
    return build_filtered_reviews_query(
        user_id,
        q=request.args.get("q") or "",
        sentiment=request.args.get("sentiment") or "",
        source=request.args.get("source") or "",
    )


@api_bp.route("/history", methods=["GET"])
@login_required
def list_history():
    page = max(1, request.args.get("page", 1, type=int))
    per_page = min(100, max(1, request.args.get("per_page", current_app.config.get("HISTORY_PAGE_SIZE", 20), type=int)))

    pagination = _filtered_reviews_query(current_user.id).paginate(page=page, per_page=per_page, error_out=False)
    items = [rev.to_dict() for rev in pagination.items]

    return jsonify({
        "data": items,
        "meta": {
            "page": pagination.page,
            "per_page": pagination.per_page,
            "total": pagination.total,
            "pages": pagination.pages,
        },
    })


@api_bp.route("/history/export", methods=["GET"])
@login_required
def export_history_csv():
    reviews = _filtered_reviews_query(current_user.id).limit(2000).all()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "review_id",
        "product_name",
        "product_category",
        "source",
        "review_text",
        "sentiment",
        "confidence",
        "created_at",
    ])
    for rev in reviews:
        res = rev.result_by_engine()
        ml = res.get("custom_ml")
        writer.writerow([
            rev.id,
            sanitize_csv_cell(rev.product_name),
            sanitize_csv_cell(rev.product_category),
            rev.source,
            sanitize_csv_cell(rev.review_text),
            ml.predicted_label if ml and ml.status == "success" else "",
            f"{ml.overall_confidence:.4f}" if ml and ml.overall_confidence is not None else "",
            rev.created_at.isoformat() if rev.created_at else "",
        ])

    return Response(
        output.getvalue(),
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="review_history_export.csv"'},
    )


@api_bp.route("/reviews/<int:review_id>", methods=["GET"])
@login_required
def get_review(review_id: int):
    review = Review.query.filter_by(id=review_id, user_id=current_user.id).first()
    if review is None:
        return jsonify({"error": "not_found", "message": "Review not found."}), 404
    return jsonify({"data": review.to_dict()})


@api_bp.route("/reviews/<int:review_id>", methods=["DELETE"])
@login_required
def delete_review(review_id: int):
    review = Review.query.filter_by(id=review_id, user_id=current_user.id).first()
    if review is None:
        return jsonify({"error": "not_found", "message": "Review not found."}), 404
    db.session.delete(review)
    db.session.commit()
    return jsonify({"message": "Review deleted."})
