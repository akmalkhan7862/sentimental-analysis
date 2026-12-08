from datetime import datetime, timezone
from app.extensions import db


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class AnalysisBatch(db.Model):
    __tablename__ = "analysis_batches"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    filename = db.Column(db.Unicode(255), nullable=False)
    analysis_mode = db.Column(db.String(20), nullable=False)  # custom_ml | azure_ai | both
    total_rows = db.Column(db.Integer, nullable=False, default=0)
    processed_rows = db.Column(db.Integer, nullable=False, default=0)
    failed_rows = db.Column(db.Integer, nullable=False, default=0)
    status = db.Column(db.String(30), nullable=False, default="pending")
    error_summary = db.Column(db.UnicodeText, nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)
    completed_at = db.Column(db.DateTime(timezone=True), nullable=True)

    user = db.relationship("User", back_populates="batches")
    reviews = db.relationship("Review", back_populates="batch", lazy="dynamic", passive_deletes=True)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "filename": self.filename,
            "analysis_mode": self.analysis_mode,
            "total_rows": self.total_rows,
            "processed_rows": self.processed_rows,
            "failed_rows": self.failed_rows,
            "status": self.status,
            "error_summary": self.error_summary,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
        }


class Review(db.Model):
    __tablename__ = "reviews"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="NO ACTION"), nullable=False, index=True)
    batch_id = db.Column(db.Integer, db.ForeignKey("analysis_batches.id", ondelete="SET NULL"), nullable=True, index=True)
    product_name = db.Column(db.Unicode(150), nullable=True, index=True)
    product_category = db.Column(db.Unicode(100), nullable=True, index=True)
    review_text = db.Column(db.UnicodeText, nullable=False)
    source = db.Column(db.String(20), nullable=False, default="single")  # single | csv
    original_rating = db.Column(db.Integer, nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow, index=True)

    user = db.relationship("User", back_populates="reviews")
    batch = db.relationship("AnalysisBatch", back_populates="reviews")
    results = db.relationship(
        "SentimentResult",
        back_populates="review",
        lazy="selectin",
        cascade="all, delete-orphan",
    )

    def result_by_engine(self) -> dict[str, "SentimentResult"]:
        return {res.engine: res for res in self.results}

    def to_dict(self) -> dict:
        engines = {res.engine: res.to_dict() for res in self.results}
        return {
            "id": self.id,
            "batch_id": self.batch_id,
            "product_name": self.product_name,
            "product_category": self.product_category,
            "review_text": self.review_text,
            "source": self.source,
            "original_rating": self.original_rating,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "results": engines,
        }


class SentimentResult(db.Model):
    __tablename__ = "sentiment_results"
    __table_args__ = (
        db.UniqueConstraint("review_id", "engine", name="uq_review_engine"),
    )

    id = db.Column(db.Integer, primary_key=True)
    review_id = db.Column(db.Integer, db.ForeignKey("reviews.id", ondelete="CASCADE"), nullable=False, index=True)
    engine = db.Column(db.String(20), nullable=False)  # custom_ml | azure_ai
    status = db.Column(db.String(20), nullable=False, default="success")  # success | failed
    predicted_label = db.Column(db.String(20), nullable=True, index=True)  # positive | negative | neutral | mixed
    confidence_positive = db.Column(db.Float, nullable=True)
    confidence_neutral = db.Column(db.Float, nullable=True)
    confidence_negative = db.Column(db.Float, nullable=True)
    overall_confidence = db.Column(db.Float, nullable=True)
    model_version = db.Column(db.String(64), nullable=True)
    latency_ms = db.Column(db.Integer, nullable=True)
    details_json = db.Column(db.JSON, nullable=True)
    error_message = db.Column(db.UnicodeText, nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    review = db.relationship("Review", back_populates="results")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "engine": self.engine,
            "status": self.status,
            "predicted_label": self.predicted_label,
            "confidence_scores": {
                "positive": self.confidence_positive,
                "neutral": self.confidence_neutral,
                "negative": self.confidence_negative,
            },
            "overall_confidence": self.overall_confidence,
            "model_version": self.model_version,
            "latency_ms": self.latency_ms,
            "details": self.details_json,
            "error_message": self.error_message,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
