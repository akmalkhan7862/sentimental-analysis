from typing import Any

from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models.model_run import ModelRun
from app.models.review import Review, SentimentResult
from app.services.ml_service import CustomMLService
from app.services.types import EnginePrediction


class ServiceUnavailableError(RuntimeError):
    """Raised when the Custom ML engine is unable to produce a prediction."""


def build_sentiment_result(review_id: int, pred: EnginePrediction) -> SentimentResult:
    return SentimentResult(
        review_id=review_id,
        engine=pred.engine,
        status=pred.status,
        predicted_label=pred.predicted_label,
        confidence_positive=pred.confidence_positive,
        confidence_neutral=pred.confidence_neutral,
        confidence_negative=pred.confidence_negative,
        overall_confidence=pred.overall_confidence,
        model_version=pred.model_version,
        latency_ms=pred.latency_ms,
        details_json=pred.details or None,
        error_message=pred.error_message,
    )


class AnalysisOrchestrator:
    """Coordinates Custom ML sentiment prediction and SQLite persistence."""

    def __init__(self, ml_service: CustomMLService):
        self.ml_service = ml_service

    def engine_status(self) -> dict[str, dict[str, Any]]:
        return {
            "custom_ml": {
                "available": self.ml_service.is_available,
                "message": self.ml_service.status_message,
            },
        }

    def analyze_single(
        self,
        *,
        user_id: int,
        review_text: str,
        engine_mode: str = "custom_ml",
        product_name: str | None = None,
        product_category: str | None = None,
    ) -> dict[str, Any]:
        prediction = self.ml_service.predict(review_text)

        if prediction.status != "success":
            raise ServiceUnavailableError(prediction.error_message or "Custom ML engine failed")

        review = Review(
            user_id=user_id,
            product_name=product_name,
            product_category=product_category,
            review_text=review_text,
            source="single",
        )
        db.session.add(review)
        db.session.flush()

        db.session.add(build_sentiment_result(review.id, prediction))
        db.session.commit()
        db.session.refresh(review)

        return review.to_dict()

    def sync_model_run_from_artifact(self) -> ModelRun | None:
        metrics = self.ml_service.load_metrics_artifact()
        if not metrics:
            return None

        version = metrics.get("model_version")
        if not version:
            return None

        existing = ModelRun.query.filter_by(model_version=version).first()
        if existing:
            return existing

        try:
            ModelRun.query.update({"is_active": False})
            run = ModelRun(
                model_version=version,
                algorithm=metrics.get("algorithm", "TF-IDF + LogisticRegression"),
                dataset_name=metrics.get("dataset_name", "reviews_dataset.csv"),
                train_count=int(metrics.get("train_count", 0)),
                test_count=int(metrics.get("test_count", 0)),
                accuracy=float(metrics.get("accuracy", 0.0)),
                precision_macro=float(metrics.get("precision_macro", 0.0)),
                recall_macro=float(metrics.get("recall_macro", 0.0)),
                f1_macro=float(metrics.get("f1_macro", 0.0)),
                classification_report_json=metrics.get("classification_report", {}),
                confusion_matrix_json=metrics.get("confusion_matrix", {}),
                top_features_json=metrics.get("top_features", {}),
                hyperparameters_json=metrics.get("hyperparameters", {}),
                is_active=True,
            )
            db.session.add(run)
            db.session.commit()
            return run
        except IntegrityError:
            db.session.rollback()
            return ModelRun.query.filter_by(model_version=version).first()
