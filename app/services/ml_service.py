import json
import threading
import time
from pathlib import Path
from typing import Any

import joblib

from app.services.nlp_preprocessor import preprocess_text
from app.services.types import EnginePrediction


class CustomMLService:
    """Thread-safe inference wrapper around the trained TF-IDF + Logistic Regression pipeline."""

    def __init__(self, model_path: str, metrics_path: str | None = None):
        self.model_path = Path(model_path)
        self.metrics_path = Path(metrics_path) if metrics_path else None
        self._lock = threading.Lock()
        self._artifact: dict[str, Any] | None = None
        self._load_error: str | None = None

    def _ensure_loaded(self) -> bool:
        if self._artifact is not None:
            return True
        with self._lock:
            if self._artifact is not None:
                return True
            if not self.model_path.exists():
                self._load_error = (
                    f"Custom ML model artifact not found at '{self.model_path}'. "
                    "Run 'python ml/train.py' to train and save the model."
                )
                return False
            try:
                loaded = joblib.load(self.model_path)
                if isinstance(loaded, dict) and "pipeline" in loaded:
                    self._artifact = loaded
                else:
                    self._artifact = {
                        "pipeline": loaded,
                        "model_version": "tfidf-logreg-v1",
                    }
                self._load_error = None
                return True
            except Exception as exc:
                self._load_error = f"Failed to load Custom ML model artifact: {exc}"
                return False

    def reload(self) -> bool:
        with self._lock:
            self._artifact = None
            self._load_error = None
        return self._ensure_loaded()

    @property
    def is_available(self) -> bool:
        return self._ensure_loaded()

    @property
    def status_message(self) -> str:
        if self._ensure_loaded():
            version = self._artifact.get("model_version", "tfidf-logreg-v1") if self._artifact else "unknown"
            return f"Ready ({version})"
        return self._load_error or "Unavailable"

    def load_metrics_artifact(self) -> dict[str, Any] | None:
        if not self.metrics_path or not self.metrics_path.exists():
            return None
        try:
            with self.metrics_path.open("r", encoding="utf-8") as fh:
                return json.load(fh)
        except Exception:
            return None

    def _extract_top_terms(self, pipeline: Any, cleaned_text: str, predicted_label: str, top_k: int = 5) -> list[dict[str, Any]]:
        try:
            vectorizer = pipeline.named_steps.get("tfidf")
            classifier = pipeline.named_steps.get("classifier")
            if vectorizer is None or classifier is None:
                return []

            feature_names = vectorizer.get_feature_names_out()
            vec = vectorizer.transform([cleaned_text])
            classes = [str(c).lower() for c in classifier.classes_]
            target_label = str(predicted_label).lower()
            if target_label not in classes:
                return []
            class_idx = classes.index(target_label)
            coefs = classifier.coef_[class_idx]

            nonzero_indices = vec.nonzero()[1]
            contributions = []
            for idx in nonzero_indices:
                tfidf_val = float(vec[0, idx])
                weight = float(coefs[idx])
                score = tfidf_val * weight
                contributions.append({
                    "term": str(feature_names[idx]),
                    "contribution": round(score, 4),
                    "tfidf": round(tfidf_val, 4),
                })

            contributions.sort(key=lambda item: abs(item["contribution"]), reverse=True)
            return contributions[:top_k]
        except Exception:
            return []

    def predict(self, review_text: str) -> EnginePrediction:
        start = time.perf_counter()
        if not self._ensure_loaded() or self._artifact is None:
            return EnginePrediction(
                engine="custom_ml",
                status="failed",
                error_message=self._load_error or "Custom ML model is unavailable.",
            )

        cleaned = preprocess_text(review_text)
        if not cleaned:
            return EnginePrediction(
                engine="custom_ml",
                status="failed",
                error_message="Review text has no analyzable tokens after preprocessing.",
            )

        pipeline = self._artifact["pipeline"]
        model_version = self._artifact.get("model_version", "tfidf-logreg-v1")

        try:
            probabilities = pipeline.predict_proba([cleaned])[0]
            classes = [str(c).lower() for c in pipeline.classes_]
            score_map = {cls: round(float(prob), 4) for cls, prob in zip(classes, probabilities)}

            predicted_label = max(score_map, key=lambda k: score_map[k])
            overall_confidence = score_map[predicted_label]
            top_terms = self._extract_top_terms(pipeline, cleaned, predicted_label)
            elapsed_ms = int((time.perf_counter() - start) * 1000)

            return EnginePrediction(
                engine="custom_ml",
                status="success",
                predicted_label=predicted_label,
                confidence_positive=score_map.get("positive", 0.0),
                confidence_neutral=score_map.get("neutral", 0.0),
                confidence_negative=score_map.get("negative", 0.0),
                overall_confidence=overall_confidence,
                model_version=model_version,
                latency_ms=elapsed_ms,
                details={
                    "cleaned_preview": cleaned[:240],
                    "top_terms": top_terms,
                },
            )
        except Exception as exc:
            elapsed_ms = int((time.perf_counter() - start) * 1000)
            return EnginePrediction(
                engine="custom_ml",
                status="failed",
                model_version=model_version,
                latency_ms=elapsed_ms,
                error_message=f"Custom ML inference failed: {exc}",
            )

    def predict_batch(self, review_texts: list[str]) -> list[EnginePrediction]:
        if not review_texts:
            return []
        if not self._ensure_loaded() or self._artifact is None:
            err = self._load_error or "Custom ML model is unavailable."
            return [EnginePrediction(engine="custom_ml", status="failed", error_message=err) for _ in review_texts]

        pipeline = self._artifact["pipeline"]
        model_version = self._artifact.get("model_version", "tfidf-logreg-v1")
        classes = [str(c).lower() for c in pipeline.classes_]
        include_top_terms = len(review_texts) <= 500

        cleaned_list = [preprocess_text(t) for t in review_texts]
        valid_indices = [i for i, c in enumerate(cleaned_list) if c]
        results: list[EnginePrediction | None] = [None] * len(review_texts)

        for idx, cleaned in enumerate(cleaned_list):
            if not cleaned:
                results[idx] = EnginePrediction(
                    engine="custom_ml",
                    status="failed",
                    model_version=model_version,
                    error_message="Review text has no analyzable tokens after preprocessing.",
                )

        if valid_indices:
            valid_cleaned = [cleaned_list[i] for i in valid_indices]
            chunk_size = 5000
            for start_pos in range(0, len(valid_indices), chunk_size):
                batch_idx = valid_indices[start_pos : start_pos + chunk_size]
                batch_texts = valid_cleaned[start_pos : start_pos + chunk_size]
                t0 = time.perf_counter()
                try:
                    probs_matrix = pipeline.predict_proba(batch_texts)
                    elapsed_ms = int((time.perf_counter() - t0) * 1000)
                    per_doc_ms = max(0, elapsed_ms // max(1, len(batch_texts)))

                    for row_i, orig_idx in enumerate(batch_idx):
                        probs = probs_matrix[row_i]
                        score_map = {cls: round(float(prob), 4) for cls, prob in zip(classes, probs)}
                        predicted_label = max(score_map, key=lambda k: score_map[k])
                        top_terms = (
                            self._extract_top_terms(pipeline, cleaned_list[orig_idx], predicted_label)
                            if include_top_terms
                            else []
                        )
                        results[orig_idx] = EnginePrediction(
                            engine="custom_ml",
                            status="success",
                            predicted_label=predicted_label,
                            confidence_positive=score_map.get("positive", 0.0),
                            confidence_neutral=score_map.get("neutral", 0.0),
                            confidence_negative=score_map.get("negative", 0.0),
                            overall_confidence=score_map[predicted_label],
                            model_version=model_version,
                            latency_ms=per_doc_ms,
                            details={
                                "cleaned_preview": cleaned_list[orig_idx][:240],
                                "top_terms": top_terms,
                            },
                        )
                except Exception as exc:
                    for orig_idx in batch_idx:
                        results[orig_idx] = EnginePrediction(
                            engine="custom_ml",
                            status="failed",
                            model_version=model_version,
                            error_message=f"Custom ML batch inference failed: {exc}",
                        )

        return [r for r in results if r is not None]
