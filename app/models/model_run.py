from datetime import datetime, timezone
from app.extensions import db


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class ModelRun(db.Model):
    __tablename__ = "model_runs"

    id = db.Column(db.Integer, primary_key=True)
    model_version = db.Column(db.String(64), unique=True, nullable=False)
    algorithm = db.Column(db.String(100), nullable=False)
    dataset_name = db.Column(db.String(150), nullable=False)
    train_count = db.Column(db.Integer, nullable=False)
    test_count = db.Column(db.Integer, nullable=False)
    accuracy = db.Column(db.Float, nullable=False)
    precision_macro = db.Column(db.Float, nullable=False)
    recall_macro = db.Column(db.Float, nullable=False)
    f1_macro = db.Column(db.Float, nullable=False)
    classification_report_json = db.Column(db.JSON, nullable=False)
    confusion_matrix_json = db.Column(db.JSON, nullable=False)
    top_features_json = db.Column(db.JSON, nullable=False)
    hyperparameters_json = db.Column(db.JSON, nullable=False)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    trained_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "model_version": self.model_version,
            "algorithm": self.algorithm,
            "dataset_name": self.dataset_name,
            "train_count": self.train_count,
            "test_count": self.test_count,
            "accuracy": self.accuracy,
            "precision_macro": self.precision_macro,
            "recall_macro": self.recall_macro,
            "f1_macro": self.f1_macro,
            "classification_report": self.classification_report_json,
            "confusion_matrix": self.confusion_matrix_json,
            "top_features": self.top_features_json,
            "hyperparameters": self.hyperparameters_json,
            "is_active": self.is_active,
            "trained_at": self.trained_at.isoformat() if self.trained_at else None,
        }
