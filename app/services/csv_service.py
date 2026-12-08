import csv
import io
from datetime import datetime, timezone
from typing import Any

from werkzeug.datastructures import FileStorage
from werkzeug.utils import secure_filename

from app.extensions import db
from app.models.review import AnalysisBatch, Review
from app.services.ml_service import CustomMLService
from app.services.orchestrator import build_sentiment_result
from app.utils.validators import InputValidationError, sanitize_csv_cell, validate_engine_mode

TEXT_COLUMN_CANDIDATES = [
    "review_text", "reviews.text", "review_body", "reviewtext", "customer_review",
    "review", "text", "sentence", "message", "comment", "body", "content",
    "feedback", "feedback_text", "description", "summary", "opinion",
    "remarks", "notes", "tweet", "post", "response", "answer",
]
PRODUCT_COLUMN_CANDIDATES = [
    "product_name", "reviews.title", "product", "item", "asin",
    "title", "name", "brand", "subject", "topic",
]
CATEGORY_COLUMN_CANDIDATES = ["product_category", "category", "categories", "department", "type", "group"]
RATING_COLUMN_CANDIDATES = ["rating", "reviews.rating", "stars", "score"]


def _detect_column(headers: list[str], preferred: str | None, candidates: list[str]) -> str | None:
    lower_map = {h.strip().lower(): h for h in headers if h}
    if preferred:
        key = preferred.strip().lower()
        if key in lower_map:
            return lower_map[key]
        return None
    for cand in candidates:
        if cand in lower_map:
            return lower_map[cand]
    return None


def _infer_longest_text_column(headers: list[str], sample_rows: list[dict[str, Any]]) -> str | None:
    """Fallback for arbitrary CSV schemas: pick the non-numeric column with longest average text."""
    if not sample_rows:
        return None
    best_col = None
    best_avg = 0.0
    for col in headers:
        lengths = []
        alpha_hits = 0
        for row in sample_rows:
            val = (row.get(col) or "").strip()
            if val:
                lengths.append(len(val))
                if any(ch.isalpha() for ch in val):
                    alpha_hits += 1
        if lengths and alpha_hits > 0:
            avg_len = sum(lengths) / len(lengths)
            if avg_len > best_avg:
                best_avg = avg_len
                best_col = col
    return best_col


def _parse_rating(raw_val: str | None) -> int | None:
    if raw_val is None or str(raw_val).strip() == "":
        return None
    try:
        val = int(float(str(raw_val).strip()))
        return val if 1 <= val <= 5 else None
    except ValueError:
        return None


class BulkCSVService:
    """Validates, parses, analyzes, and exports bulk CSV product review batches."""

    def __init__(
        self,
        ml_service: CustomMLService,
        max_rows: int | None = 0,
        max_chars: int = 5000,
    ):
        self.ml_service = ml_service
        self.max_rows = max_rows or 0
        self.max_chars = max_chars

    def _read_csv_rows(
        self,
        file_storage: FileStorage | None,
        text_column: str | None = None,
        product_column: str | None = None,
    ) -> tuple[str, list[dict[str, Any]]]:
        if file_storage is None or not file_storage.filename:
            raise InputValidationError("Please choose a CSV file to upload.", field="file")

        filename = secure_filename(file_storage.filename)
        if not filename.lower().endswith(".csv"):
            raise InputValidationError("Only .csv files are supported.", field="file")

        raw_bytes = file_storage.read()
        if not raw_bytes:
            raise InputValidationError("The uploaded CSV file is empty.", field="file")

        try:
            decoded = raw_bytes.decode("utf-8-sig")
        except UnicodeDecodeError:
            try:
                decoded = raw_bytes.decode("latin-1")
            except UnicodeDecodeError as exc:
                raise InputValidationError("Unable to decode CSV file. Please save as UTF-8.", field="file") from exc

        reader = csv.DictReader(io.StringIO(decoded))
        if not reader.fieldnames:
            raise InputValidationError("CSV file is missing a header row.", field="file")

        headers = [h for h in reader.fieldnames if h is not None]
        all_rows = list(reader)
        if not all_rows:
            raise InputValidationError("CSV file contains headers but no data rows.", field="file")

        if text_column:
            resolved_text_col = _detect_column(headers, text_column, TEXT_COLUMN_CANDIDATES)
            if not resolved_text_col:
                raise InputValidationError(
                    f"Specified text column '{text_column}' was not found in CSV headers: {', '.join(headers)}.",
                    field="text_column",
                )
        else:
            resolved_text_col = _detect_column(headers, None, TEXT_COLUMN_CANDIDATES)
            if not resolved_text_col:
                resolved_text_col = _infer_longest_text_column(headers, all_rows[:50])
            if not resolved_text_col:
                raise InputValidationError(
                    "Could not detect a text column in this CSV. Specify the column name in 'Review Column Override'.",
                    field="text_column",
                )

        resolved_product_col = _detect_column(headers, product_column, PRODUCT_COLUMN_CANDIDATES)
        resolved_category_col = _detect_column(headers, None, CATEGORY_COLUMN_CANDIDATES)
        resolved_rating_col = _detect_column(headers, None, RATING_COLUMN_CANDIDATES)

        parsed_rows: list[dict[str, Any]] = []
        for idx, row in enumerate(all_rows, start=1):
            if self.max_rows > 0 and idx > self.max_rows:
                raise InputValidationError(
                    f"CSV exceeds the maximum limit of {self.max_rows} rows per batch.",
                    field="file",
                )
            text = (row.get(resolved_text_col) or "").strip()
            if not text or len(text) < 3:
                parsed_rows.append({"row_num": idx, "valid": False, "error": "Empty or too short review text."})
                continue

            if len(text) > self.max_chars:
                text = text[: self.max_chars]

            product = (row.get(resolved_product_col) or "").strip()[:150] if resolved_product_col else None
            category = (row.get(resolved_category_col) or "").strip()[:100] if resolved_category_col else None
            rating = _parse_rating(row.get(resolved_rating_col)) if resolved_rating_col else None

            parsed_rows.append({
                "row_num": idx,
                "valid": True,
                "review_text": text,
                "product_name": product or None,
                "product_category": category or None,
                "original_rating": rating,
            })

        if not parsed_rows:
            raise InputValidationError("CSV file contains headers but no data rows.", field="file")

        return filename, parsed_rows

    def process_upload(
        self,
        *,
        user_id: int,
        file_storage: FileStorage | None,
        engine_mode: str = "custom_ml",
        text_column: str | None = None,
        product_column: str | None = None,
    ) -> AnalysisBatch:
        mode = validate_engine_mode(engine_mode)
        filename, rows = self._read_csv_rows(file_storage, text_column=text_column, product_column=product_column)

        if not self.ml_service.is_available:
            raise InputValidationError(self.ml_service.status_message, field="engine")

        batch = AnalysisBatch(
            user_id=user_id,
            filename=filename,
            analysis_mode=mode,
            total_rows=len(rows),
            processed_rows=0,
            failed_rows=0,
            status="processing",
        )
        db.session.add(batch)
        db.session.flush()

        valid_rows = [r for r in rows if r["valid"]]
        invalid_count = len(rows) - len(valid_rows)
        texts = [r["review_text"] for r in valid_rows]

        ml_preds = self.ml_service.predict_batch(texts) if texts else []

        processed = 0
        failed_engine_rows = 0

        review_objs: list[Review] = []
        preds_per_row: list[Any] = []

        for idx, row_data in enumerate(valid_rows):
            review = Review(
                user_id=user_id,
                batch_id=batch.id,
                product_name=row_data["product_name"],
                product_category=row_data["product_category"],
                review_text=row_data["review_text"],
                source="csv",
                original_rating=row_data["original_rating"],
            )
            review_objs.append(review)
            preds_per_row.append(ml_preds[idx])

        if review_objs:
            db_chunk = 1000
            for start in range(0, len(review_objs), db_chunk):
                rev_slice = review_objs[start : start + db_chunk]
                pred_slice = preds_per_row[start : start + db_chunk]
                db.session.add_all(rev_slice)
                db.session.flush()

                result_objs = []
                for review, pred in zip(rev_slice, pred_slice):
                    result_objs.append(build_sentiment_result(review.id, pred))
                    if pred.status == "success":
                        processed += 1
                    else:
                        failed_engine_rows += 1
                if result_objs:
                    db.session.add_all(result_objs)

        batch.processed_rows = processed
        batch.failed_rows = invalid_count + failed_engine_rows
        batch.completed_at = datetime.now(timezone.utc)

        if processed == 0:
            batch.status = "failed"
            batch.error_summary = "No rows could be analyzed successfully."
        elif batch.failed_rows > 0:
            batch.status = "completed_with_errors"
            batch.error_summary = f"{batch.failed_rows} row(s) were skipped or failed analysis."
        else:
            batch.status = "completed"

        db.session.commit()
        return batch

    @staticmethod
    def export_batch_csv(batch: AnalysisBatch) -> str:
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow([
            "review_id",
            "product_name",
            "product_category",
            "original_rating",
            "review_text",
            "sentiment",
            "confidence",
            "created_at",
        ])

        reviews = batch.reviews.order_by(Review.id.asc()).all()
        for rev in reviews:
            results = rev.result_by_engine()
            ml = results.get("custom_ml")

            ml_label = ml.predicted_label if ml and ml.status == "success" else (f"ERROR: {ml.error_message}" if ml else "")
            ml_conf = f"{ml.overall_confidence:.4f}" if ml and ml.overall_confidence is not None else ""

            writer.writerow([
                rev.id,
                sanitize_csv_cell(rev.product_name),
                sanitize_csv_cell(rev.product_category),
                rev.original_rating if rev.original_rating is not None else "",
                sanitize_csv_cell(rev.review_text),
                sanitize_csv_cell(ml_label),
                ml_conf,
                rev.created_at.isoformat() if rev.created_at else "",
            ])

        return output.getvalue()
