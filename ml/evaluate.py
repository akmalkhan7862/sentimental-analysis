from typing import Any

import numpy as np
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    precision_recall_fscore_support,
)

CLASS_ORDER = ["negative", "neutral", "positive"]


def extract_top_features(pipeline: Any, top_n: int = 12) -> dict[str, list[dict[str, Any]]]:
    vectorizer = pipeline.named_steps["tfidf"]
    classifier = pipeline.named_steps["classifier"]
    feature_names = vectorizer.get_feature_names_out()
    classes = [str(c) for c in classifier.classes_]

    top_features: dict[str, list[dict[str, Any]]] = {}
    for class_idx, label in enumerate(classes):
        coefs = classifier.coef_[class_idx]
        top_indices = np.argsort(coefs)[::-1][:top_n]
        top_features[label] = [
            {"term": str(feature_names[i]), "weight": round(float(coefs[i]), 4)}
            for i in top_indices
        ]
    return top_features


def evaluate_classifier(
    pipeline: Any,
    x_test: list[str],
    y_test: list[str],
) -> dict[str, Any]:
    y_pred = pipeline.predict(x_test)

    acc = float(accuracy_score(y_test, y_pred))
    prec_macro, rec_macro, f1_macro, _ = precision_recall_fscore_support(
        y_test, y_pred, average="macro", zero_division=0
    )
    _, _, f1_weighted, _ = precision_recall_fscore_support(
        y_test, y_pred, average="weighted", zero_division=0
    )

    raw_report = classification_report(
        y_test,
        y_pred,
        labels=CLASS_ORDER,
        output_dict=True,
        zero_division=0,
    )
    per_class_report = {
        label: {
            "precision": round(float(raw_report[label]["precision"]), 4),
            "recall": round(float(raw_report[label]["recall"]), 4),
            "f1_score": round(float(raw_report[label]["f1-score"]), 4),
            "support": int(raw_report[label]["support"]),
        }
        for label in CLASS_ORDER
        if label in raw_report
    }

    cm = confusion_matrix(y_test, y_pred, labels=CLASS_ORDER)

    return {
        "accuracy": round(acc, 4),
        "precision_macro": round(float(prec_macro), 4),
        "recall_macro": round(float(rec_macro), 4),
        "f1_macro": round(float(f1_macro), 4),
        "f1_weighted": round(float(f1_weighted), 4),
        "classification_report": per_class_report,
        "confusion_matrix": {
            "labels": CLASS_ORDER,
            "matrix": cm.tolist(),
        },
        "top_features": extract_top_features(pipeline, top_n=12),
    }
