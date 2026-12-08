import csv

import pytest

from app.services.ml_service import CustomMLService
from app.services.nlp_preprocessor import preprocess_text
from ml.train import train_model


def test_preprocessor_preserves_negation_qualifiers_and_strips_noise():
    raw = "<p>Check https://example.com! The speaker is NOT good, won't charge, and feels too cheap.</p>"
    cleaned = preprocess_text(raw)
    assert "http" not in cleaned
    assert "<p>" not in cleaned
    assert "not" in cleaned
    assert "good" in cleaned
    assert "too" in cleaned
    assert "will not" in cleaned

    qualifiers = preprocess_text("Very nice, more durable, most reliable, never broke down or fell off or wore out again.")
    for word in ("very", "more", "most", "down", "off", "out", "again", "never"):
        assert word in qualifiers


def test_extract_top_terms_handles_mixed_case_classes():
    import numpy as np
    from types import SimpleNamespace

    svc = CustomMLService(model_path="unused.joblib")
    mock_vec = SimpleNamespace(
        get_feature_names_out=lambda: np.array(["great", "bad"]),
        transform=lambda texts: np.array([[0.8, 0.2]]),
    )
    # Use a minimal sparse-like wrapper for nonzero() and indexing
    from scipy.sparse import csr_matrix

    sparse_mat = csr_matrix([[0.8, 0.2]])
    mock_vec.transform = lambda texts: sparse_mat
    mock_clf = SimpleNamespace(
        classes_=np.array(["NEGATIVE", "NEUTRAL", "POSITIVE"]),
        coef_=np.array([[-1.0, 1.5], [0.1, 0.1], [2.5, -1.2]]),
    )
    mock_pipe = SimpleNamespace(named_steps={"tfidf": mock_vec, "classifier": mock_clf})
    terms = svc._extract_top_terms(mock_pipe, "great", "positive", top_k=2)
    assert len(terms) == 2
    assert terms[0]["term"] == "great"


def test_custom_ml_prediction_and_missing_artifact(trained_artifacts, tmp_path):
    assert "dataset_stats" in trained_artifacts["metrics"]
    assert "f1_weighted" in trained_artifacts["metrics"]

    svc = CustomMLService(
        model_path=trained_artifacts["model_path"],
        metrics_path=trained_artifacts["metrics_path"],
    )
    assert svc.is_available is True

    pos = svc.predict("Crystal clear soundstage, sturdy aluminum build, and amazing battery life.")
    assert pos.status == "success"
    assert pos.predicted_label == "positive"
    total_prob = (pos.confidence_positive or 0) + (pos.confidence_neutral or 0) + (pos.confidence_negative or 0)
    assert 0.98 <= total_prob <= 1.02
    assert isinstance(pos.details.get("top_terms"), list)

    neg = svc.predict("Broke after two days, terrible build quality, leaked everywhere and refused refund.")
    assert neg.status == "success"
    assert neg.predicted_label == "negative"

    empty_res = svc.predict("!!!")
    assert empty_res.status == "failed"

    missing_svc = CustomMLService(model_path=str(tmp_path / "does_not_exist.joblib"))
    assert missing_svc.is_available is False
    missing_pred = missing_svc.predict("Great product")
    assert missing_pred.status == "failed"
    assert "not found" in (missing_pred.error_message or "").lower()


def test_train_model_requires_all_three_classes(tmp_path):
    two_class_csv = tmp_path / "two_class.csv"
    with two_class_csv.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["review_text", "sentiment"])
        for _ in range(20):
            writer.writerow(["Great build quality and crisp sound.", "positive"])
            writer.writerow(["Terrible battery and broke immediately.", "negative"])

    with pytest.raises(ValueError, match="all 3 classes"):
        train_model(
            data_path=two_class_csv,
            model_path=tmp_path / "m.joblib",
            metrics_path=tmp_path / "m.json",
        )
