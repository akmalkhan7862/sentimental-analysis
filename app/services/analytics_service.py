from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy.orm import selectinload

from app.extensions import db
from app.models.model_run import ModelRun
from app.models.review import AnalysisBatch, Review, SentimentResult


class AnalyticsService:
    """Computes real-time dashboard KPIs, sentiment trends, and model metrics from SQLite."""

    def get_dashboard_summary(self, user_id: int, days: int = 30) -> dict[str, Any]:
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)

        rows = (
            db.session.query(
                Review.id,
                Review.product_name,
                Review.created_at,
                SentimentResult.status,
                SentimentResult.predicted_label,
                SentimentResult.overall_confidence,
            )
            .outerjoin(
                SentimentResult,
                (SentimentResult.review_id == Review.id) & (SentimentResult.engine == "custom_ml"),
            )
            .filter(Review.user_id == user_id)
            .all()
        )

        total_reviews = 0
        sentiment_counts: Counter[str] = Counter()
        daily_counts: dict[str, Counter[str]] = defaultdict(Counter)
        product_counts: dict[str, Counter[str]] = defaultdict(Counter)
        confidences: list[float] = []

        for _rev_id, product_name, created_at, status, predicted_label, overall_conf in rows:
            total_reviews += 1
            if status == "success" and predicted_label:
                sentiment_counts[predicted_label] += 1
                if overall_conf is not None:
                    confidences.append(float(overall_conf))

                if created_at:
                    created = created_at
                    if created.tzinfo is None:
                        created = created.replace(tzinfo=timezone.utc)
                    if created >= cutoff:
                        day_key = created.strftime("%Y-%m-%d")
                        daily_counts[day_key][predicted_label] += 1

                product = product_name or "Unspecified"
                product_counts[product][predicted_label] += 1

        sorted_days = sorted(daily_counts.keys())
        trend = {
            "labels": sorted_days,
            "positive": [daily_counts[d]["positive"] for d in sorted_days],
            "neutral": [daily_counts[d]["neutral"] for d in sorted_days],
            "negative": [daily_counts[d]["negative"] for d in sorted_days],
        }

        top_products = sorted(
            product_counts.items(),
            key=lambda item: sum(item[1].values()),
            reverse=True,
        )[:6]
        product_breakdown = {
            "labels": [name for name, _ in top_products],
            "positive": [cnt["positive"] for _, cnt in top_products],
            "neutral": [cnt["neutral"] for _, cnt in top_products],
            "negative": [cnt["negative"] for _, cnt in top_products],
        }

        pos_count = sentiment_counts["positive"]
        neg_count = sentiment_counts["negative"]
        neu_count = sentiment_counts["neutral"]

        positive_share = round((pos_count / total_reviews) * 100, 1) if total_reviews > 0 else 0.0
        neutral_share = round((neu_count / total_reviews) * 100, 1) if total_reviews > 0 else 0.0
        negative_share = round((neg_count / total_reviews) * 100, 1) if total_reviews > 0 else 0.0
        avg_confidence = round((sum(confidences) / len(confidences)) * 100, 1) if confidences else None

        recent_rows = (
            Review.query.options(selectinload(Review.results))
            .filter(Review.user_id == user_id)
            .order_by(Review.created_at.desc(), Review.id.desc())
            .limit(8)
            .all()
        )
        recent_reviews = [rev.to_dict() for rev in recent_rows]
        batch_count = AnalysisBatch.query.filter_by(user_id=user_id).count()

        return {
            "kpis": {
                "total_reviews": total_reviews,
                "positive_count": pos_count,
                "neutral_count": neu_count,
                "negative_count": neg_count,
                "positive_share": positive_share,
                "neutral_share": neutral_share,
                "negative_share": negative_share,
                "avg_confidence": avg_confidence,
                "batch_count": batch_count,
            },
            "distribution": {
                "positive": pos_count,
                "neutral": neu_count,
                "negative": neg_count,
            },
            "trend": trend,
            "product_breakdown": product_breakdown,
            "recent_reviews": recent_reviews,
        }

    @staticmethod
    def get_active_model_metrics() -> dict[str, Any] | None:
        run = ModelRun.query.filter_by(is_active=True).order_by(ModelRun.trained_at.desc()).first()
        if run:
            return run.to_dict()
        return None

    def get_batch_summary(self, user_id: int, batch_id: int) -> dict[str, Any] | None:
        batch = AnalysisBatch.query.filter_by(id=batch_id, user_id=user_id).first()
        if batch is None:
            return None

        rows = (
            db.session.query(
                Review.id,
                Review.product_name,
                SentimentResult.status,
                SentimentResult.predicted_label,
                SentimentResult.overall_confidence,
            )
            .outerjoin(
                SentimentResult,
                (SentimentResult.review_id == Review.id) & (SentimentResult.engine == "custom_ml"),
            )
            .filter(Review.user_id == user_id, Review.batch_id == batch.id)
            .all()
        )

        analyzed = 0
        sentiment_counts: Counter[str] = Counter()
        product_counts: dict[str, Counter[str]] = defaultdict(Counter)
        confidences: list[float] = []

        for _rev_id, product_name, status, predicted_label, overall_conf in rows:
            if status == "success" and predicted_label:
                analyzed += 1
                sentiment_counts[predicted_label] += 1
                if overall_conf is not None:
                    confidences.append(float(overall_conf))
                if product_name:
                    product_counts[product_name][predicted_label] += 1

        pos_count = sentiment_counts["positive"]
        neu_count = sentiment_counts["neutral"]
        neg_count = sentiment_counts["negative"]

        top_products = sorted(
            product_counts.items(),
            key=lambda item: sum(item[1].values()),
            reverse=True,
        )[:6]

        sample_rows = (
            Review.query.options(selectinload(Review.results))
            .filter_by(user_id=user_id, batch_id=batch.id)
            .order_by(Review.id.asc())
            .limit(12)
            .all()
        )

        return {
            "batch": batch.to_dict(),
            "kpis": {
                "analyzed_count": analyzed,
                "positive_count": pos_count,
                "neutral_count": neu_count,
                "negative_count": neg_count,
                "positive_share": round((pos_count / analyzed) * 100, 1) if analyzed > 0 else 0.0,
                "neutral_share": round((neu_count / analyzed) * 100, 1) if analyzed > 0 else 0.0,
                "negative_share": round((neg_count / analyzed) * 100, 1) if analyzed > 0 else 0.0,
                "avg_confidence": round((sum(confidences) / len(confidences)) * 100, 1) if confidences else None,
            },
            "distribution": {
                "positive": pos_count,
                "neutral": neu_count,
                "negative": neg_count,
            },
            "product_breakdown": {
                "labels": [name for name, _ in top_products],
                "positive": [cnt["positive"] for _, cnt in top_products],
                "neutral": [cnt["neutral"] for _, cnt in top_products],
                "negative": [cnt["negative"] for _, cnt in top_products],
            },
            "sample_reviews": [rev.to_dict() for rev in sample_rows],
        }
