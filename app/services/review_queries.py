from sqlalchemy import or_
from sqlalchemy.orm import selectinload

from app.models.review import Review, SentimentResult
from app.utils.validators import VALID_SENTIMENTS


def build_filtered_reviews_query(
    user_id: int,
    *,
    q: str = "",
    sentiment: str = "",
    source: str = "",
):
    """Build a user-scoped SQLAlchemy query for filtered review history."""
    clean_q = (q or "").strip()
    clean_sentiment = (sentiment or "").strip().lower()
    clean_source = (source or "").strip().lower()

    query = Review.query.options(selectinload(Review.results)).filter(Review.user_id == user_id)

    if clean_q:
        like_term = f"%{clean_q}%"
        query = query.filter(
            or_(
                Review.review_text.ilike(like_term),
                Review.product_name.ilike(like_term),
                Review.product_category.ilike(like_term),
            )
        )

    if clean_source in {"single", "csv"}:
        query = query.filter(Review.source == clean_source)

    if clean_sentiment in VALID_SENTIMENTS:
        sub = SentimentResult.query.filter(
            SentimentResult.review_id == Review.id,
            SentimentResult.engine == "custom_ml",
            SentimentResult.predicted_label == clean_sentiment,
        )
        query = query.filter(sub.exists())

    return query.order_by(Review.created_at.desc(), Review.id.desc())
