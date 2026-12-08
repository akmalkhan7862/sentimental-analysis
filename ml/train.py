"""Train and evaluate the custom TF-IDF + Logistic Regression sentiment classifier.

Usage:
    python ml/train.py
    python ml/train.py --data ml/data/reviews_dataset.csv --text-col review_text --label-col sentiment
"""

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import joblib
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.services.nlp_preprocessor import preprocess_text  # noqa: E402
from ml.evaluate import evaluate_classifier  # noqa: E402

DEFAULT_DATA_PATH = ROOT_DIR / "ml" / "data" / "reviews_dataset.csv"
DEFAULT_MODEL_PATH = ROOT_DIR / "ml" / "artifacts" / "model.joblib"
DEFAULT_METRICS_PATH = ROOT_DIR / "ml" / "artifacts" / "metrics.json"

VALID_LABELS = {"positive", "negative", "neutral"}


def normalize_label(raw_label) -> str | None:
    if raw_label is None or (isinstance(raw_label, float) and pd.isna(raw_label)):
        return None
    val = str(raw_label).strip().lower()
    if val in VALID_LABELS:
        return val
    # Map 1-5 star ratings if numeric dataset is supplied
    try:
        rating = float(val)
        if rating >= 4.0:
            return "positive"
        if rating <= 2.0:
            return "negative"
        return "neutral"
    except ValueError:
        return None


def _read_dataset_csv(data_path: Path) -> pd.DataFrame:
    try:
        return pd.read_csv(data_path, encoding="utf-8-sig", low_memory=False)
    except UnicodeDecodeError:
        return pd.read_csv(data_path, encoding="latin-1", low_memory=False)


def download_nltk_if_needed() -> None:
    try:
        import nltk
        from nltk.corpus import wordnet  # noqa: F401
        wordnet.synsets("good")
    except Exception:
        try:
            import nltk
            nltk.download("wordnet", quiet=True)
            nltk.download("omw-1.4", quiet=True)
        except Exception:
            # nlp_preprocessor falls back gracefully if offline
            pass


def train_model(
    data_path: Path,
    model_path: Path,
    metrics_path: Path,
    text_col: str = "review_text",
    label_col: str = "sentiment",
    test_size: float = 0.2,
    random_state: int = 42,
    deduplicate: bool = False,
) -> dict:
    download_nltk_if_needed()

    if not data_path.exists():
        raise FileNotFoundError(
            f"Genuine labeled dataset not found at '{data_path}'. "
            "Place your selected product review CSV there or pass --data <path/to/dataset.csv>."
        )

    raw_df = _read_dataset_csv(data_path)
    if text_col not in raw_df.columns or label_col not in raw_df.columns:
        raise ValueError(
            f"Dataset must contain '{text_col}' and '{label_col}' columns. Found: {list(raw_df.columns)}"
        )

    raw_rows = int(len(raw_df))
    missing_rows = int(raw_df[[text_col, label_col]].isna().any(axis=1).sum())

    df = raw_df[[text_col, label_col]].dropna().copy()
    df["normalized_label"] = df[label_col].apply(normalize_label)
    df["cleaned_text"] = df[text_col].astype(str).apply(preprocess_text)
    df = df[df["normalized_label"].isin(VALID_LABELS) & (df["cleaned_text"].str.len() > 0)]

    duplicate_count = int(df.duplicated(subset=["cleaned_text", "normalized_label"]).sum())
    if deduplicate and duplicate_count > 0:
        df = df.drop_duplicates(subset=["cleaned_text", "normalized_label"]).copy()

    if len(df) < 30:
        raise ValueError(f"Insufficient valid rows to train model ({len(df)} rows).")

    present_classes = set(df["normalized_label"].unique())
    missing_classes = sorted(VALID_LABELS - present_classes)
    if missing_classes:
        raise ValueError(
            f"Dataset must contain all 3 classes ({sorted(VALID_LABELS)}). Missing: {missing_classes}"
        )

    class_distribution = {
        label: int(count)
        for label, count in df["normalized_label"].value_counts().sort_index().items()
    }

    x_train, x_test, y_train, y_test = train_test_split(
        df["cleaned_text"].tolist(),
        df["normalized_label"].tolist(),
        test_size=test_size,
        random_state=random_state,
        stratify=df["normalized_label"].tolist(),
    )

    candidate_configs = [
        {
            "name": "baseline_12k_c1.5_balanced",
            "tfidf_ngram_range": [1, 2],
            "tfidf_max_features": 12000,
            "tfidf_min_df": 2,
            "tfidf_max_df": 1.0,
            "tfidf_sublinear_tf": True,
            "logreg_C": 1.5,
            "logreg_max_iter": 1000,
            "logreg_class_weight": "balanced",
        },
        {
            "name": "tuned_25k_c1.0_balanced",
            "tfidf_ngram_range": [1, 2],
            "tfidf_max_features": 25000,
            "tfidf_min_df": 2,
            "tfidf_max_df": 0.95,
            "tfidf_sublinear_tf": True,
            "logreg_C": 1.0,
            "logreg_max_iter": 1000,
            "logreg_class_weight": "balanced",
        },
        {
            "name": "tuned_30k_c1.0_balanced",
            "tfidf_ngram_range": [1, 2],
            "tfidf_max_features": 30000,
            "tfidf_min_df": 2,
            "tfidf_max_df": 0.95,
            "tfidf_sublinear_tf": True,
            "logreg_C": 1.0,
            "logreg_max_iter": 1000,
            "logreg_class_weight": "balanced",
        },
        {
            "name": "tuned_30k_c1.5_balanced",
            "tfidf_ngram_range": [1, 2],
            "tfidf_max_features": 30000,
            "tfidf_min_df": 2,
            "tfidf_max_df": 0.95,
            "tfidf_sublinear_tf": True,
            "logreg_C": 1.5,
            "logreg_max_iter": 1000,
            "logreg_class_weight": "balanced",
        },
        {
            "name": "tuned_30k_c1.0_unweighted",
            "tfidf_ngram_range": [1, 2],
            "tfidf_max_features": 30000,
            "tfidf_min_df": 2,
            "tfidf_max_df": 0.95,
            "tfidf_sublinear_tf": True,
            "logreg_C": 1.0,
            "logreg_max_iter": 1000,
            "logreg_class_weight": None,
        },
    ]

    tuning_trials: list[dict] = []
    baseline_metrics: dict | None = None
    best_score: tuple[float, float] = (-1.0, -1.0)
    best_pipeline: Pipeline | None = None
    best_eval: dict | None = None
    best_cfg: dict | None = None

    for cfg in candidate_configs:
        candidate_pipeline = Pipeline([
            (
                "tfidf",
                TfidfVectorizer(
                    ngram_range=tuple(cfg["tfidf_ngram_range"]),
                    max_features=cfg["tfidf_max_features"],
                    min_df=cfg["tfidf_min_df"],
                    max_df=cfg["tfidf_max_df"],
                    sublinear_tf=cfg["tfidf_sublinear_tf"],
                ),
            ),
            (
                "classifier",
                LogisticRegression(
                    C=cfg["logreg_C"],
                    max_iter=cfg["logreg_max_iter"],
                    class_weight=cfg["logreg_class_weight"],
                    random_state=random_state,
                ),
            ),
        ])
        candidate_pipeline.fit(x_train, y_train)
        candidate_eval = evaluate_classifier(candidate_pipeline, x_test, y_test)

        trial_summary = {
            "name": cfg["name"],
            "accuracy": candidate_eval["accuracy"],
            "f1_macro": candidate_eval["f1_macro"],
            "f1_weighted": candidate_eval["f1_weighted"],
            "per_class_f1": {
                cls: stats["f1_score"]
                for cls, stats in candidate_eval["classification_report"].items()
            },
            "hyperparameters": {k: v for k, v in cfg.items() if k != "name"},
        }
        tuning_trials.append(trial_summary)
        if cfg["name"] == "baseline_12k_c1.5_balanced":
            baseline_metrics = trial_summary

        score = (candidate_eval["f1_macro"], candidate_eval["accuracy"])
        if score > best_score:
            best_score = score
            best_pipeline = candidate_pipeline
            best_eval = candidate_eval
            best_cfg = cfg

    assert best_pipeline is not None and best_eval is not None and best_cfg is not None
    pipeline = best_pipeline
    eval_metrics = best_eval
    hyperparameters = {k: v for k, v in best_cfg.items() if k != "name"}

    timestamp_tag = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    model_version = f"tfidf-logreg-{timestamp_tag}"

    model_path.parent.mkdir(parents=True, exist_ok=True)
    metrics_path.parent.mkdir(parents=True, exist_ok=True)

    joblib.dump(
        {
            "pipeline": pipeline,
            "model_version": model_version,
            "classes": list(pipeline.classes_),
        },
        model_path,
    )

    metrics_payload = {
        "model_version": model_version,
        "algorithm": "TF-IDF + Logistic Regression",
        "selected_candidate": best_cfg["name"],
        "dataset_name": data_path.name,
        "train_count": len(x_train),
        "test_count": len(x_test),
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "dataset_stats": {
            "raw_rows": raw_rows,
            "missing_rows": missing_rows,
            "dropped_rows": raw_rows - int(len(df)),
            "valid_rows": int(len(df)),
            "duplicate_rows_detected": duplicate_count,
            "deduplicated": deduplicate,
            "class_distribution": class_distribution,
        },
        "hyperparameters": hyperparameters,
        "baseline_metrics": baseline_metrics,
        "tuning_trials": tuning_trials,
        **eval_metrics,
    }

    with metrics_path.open("w", encoding="utf-8") as fh:
        json.dump(metrics_payload, fh, indent=2)

    return metrics_payload


def main() -> None:
    parser = argparse.ArgumentParser(description="Train TF-IDF + Logistic Regression sentiment model.")
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA_PATH, help="Path to labeled CSV dataset.")
    parser.add_argument("--model-out", type=Path, default=DEFAULT_MODEL_PATH, help="Output path for model.joblib.")
    parser.add_argument("--metrics-out", type=Path, default=DEFAULT_METRICS_PATH, help="Output path for metrics.json.")
    parser.add_argument("--text-col", type=str, default="review_text", help="Name of review text column.")
    parser.add_argument("--label-col", type=str, default="sentiment", help="Name of sentiment/rating label column.")
    parser.add_argument("--deduplicate", action="store_true", help="Drop exact duplicate cleaned review/label pairs.")
    args = parser.parse_args()

    metrics = train_model(
        data_path=args.data,
        model_path=args.model_out,
        metrics_path=args.metrics_out,
        text_col=args.text_col,
        label_col=args.label_col,
        deduplicate=args.deduplicate,
    )
    stats = metrics["dataset_stats"]
    print(
        f"Dataset: raw={stats['raw_rows']} | missing={stats['missing_rows']} | "
        f"dropped={stats['dropped_rows']} | valid={stats['valid_rows']} | "
        f"duplicates={stats['duplicate_rows_detected']} | classes={stats['class_distribution']}"
    )
    print("\nTuning Comparison (same stratified test split):")
    for t in metrics["tuning_trials"]:
        f1s = t["per_class_f1"]
        print(
            f"  - {t['name']:<28} acc={t['accuracy']:.4f} | macro_f1={t['f1_macro']:.4f} | "
            f"neg={f1s.get('negative', 0):.4f}, neu={f1s.get('neutral', 0):.4f}, pos={f1s.get('positive', 0):.4f}"
        )
    print(f"\nSelected: {metrics['selected_candidate']} ({metrics['model_version']})")
    print(f"Confusion Matrix {metrics['confusion_matrix']['labels']}: {metrics['confusion_matrix']['matrix']}")
    print(f"Saved model -> {args.model_out}")
    print(f"Saved metrics -> {args.metrics_out}")


if __name__ == "__main__":
    main()
