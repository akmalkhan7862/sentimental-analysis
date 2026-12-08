import importlib.util
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models.model_run import ModelRun
from app.models.review import AnalysisBatch, Review, SentimentResult
from app.models.user import User


def test_sqlite_foreign_keys_pragma_enabled(app):
    pragma_val = db.session.execute(text("PRAGMA foreign_keys")).scalar()
    assert pragma_val == 1


def test_delete_batch_preserves_reviews_and_sets_null(app, user_factory):
    user = user_factory()
    batch = AnalysisBatch(
        user_id=user.id,
        filename="sample.csv",
        analysis_mode="custom_ml",
        total_rows=1,
        processed_rows=1,
        status="completed",
    )
    db.session.add(batch)
    db.session.flush()

    review = Review(
        user_id=user.id,
        batch_id=batch.id,
        product_name="Wireless Mouse",
        review_text="Smooth tracking and comfortable grip.",
        source="csv",
    )
    db.session.add(review)
    db.session.flush()

    result = SentimentResult(
        review_id=review.id,
        engine="custom_ml",
        status="success",
        predicted_label="positive",
        overall_confidence=0.91,
    )
    db.session.add(result)
    db.session.commit()

    review_id = review.id
    db.session.delete(batch)
    db.session.commit()

    preserved = db.session.get(Review, review_id)
    assert preserved is not None
    assert preserved.batch_id is None
    assert SentimentResult.query.filter_by(review_id=review_id).count() == 1


def test_delete_user_cascades_cleanly_without_duplicate_errors(app, user_factory):
    user = user_factory()
    batch = AnalysisBatch(
        user_id=user.id,
        filename="batch.csv",
        analysis_mode="custom_ml",
        total_rows=1,
        processed_rows=1,
        status="completed",
    )
    db.session.add(batch)
    db.session.flush()

    csv_review = Review(
        user_id=user.id,
        batch_id=batch.id,
        review_text="Solid build quality.",
        source="csv",
    )
    single_review = Review(
        user_id=user.id,
        review_text="Battery drained quickly.",
        source="single",
    )
    db.session.add_all([csv_review, single_review])
    db.session.flush()

    db.session.add_all([
        SentimentResult(review_id=csv_review.id, engine="custom_ml", status="success", predicted_label="positive"),
        SentimentResult(review_id=single_review.id, engine="custom_ml", status="success", predicted_label="negative"),
    ])
    db.session.commit()

    db.session.delete(user)
    db.session.commit()

    assert User.query.count() == 0
    assert AnalysisBatch.query.count() == 0
    assert Review.query.count() == 0
    assert SentimentResult.query.count() == 0


def test_health_endpoint_checks_database(app, client, monkeypatch):
    ok_resp = client.get("/api/v1/health")
    assert ok_resp.status_code == 200
    ok_data = ok_resp.get_json()
    assert ok_data["status"] == "ok"
    assert ok_data["database"]["ok"] is True

    def _broken_execute(*args, **kwargs):
        raise RuntimeError("Simulated DB outage")

    monkeypatch.setattr(db.session, "execute", _broken_execute)
    fail_resp = client.get("/api/v1/health")
    assert fail_resp.status_code == 503
    fail_data = fail_resp.get_json()
    assert fail_data["status"] == "unhealthy"
    assert fail_data["database"]["ok"] is False


def test_integrity_error_rollback_in_model_sync_and_register(app, client, monkeypatch):
    orch = app.extensions["services"]["orchestrator"]
    metrics = orch.ml_service.load_metrics_artifact()
    assert metrics is not None

    # First sync inserts normally
    run = orch.sync_model_run_from_artifact()
    assert run is not None
    assert ModelRun.query.count() == 1

    # Simulate IntegrityError race on commit during registration
    original_commit = db.session.commit

    def _raise_integrity():
        raise IntegrityError("INSERT", {}, Exception("UNIQUE constraint failed"))

    monkeypatch.setattr(db.session, "commit", _raise_integrity)
    resp = client.post(
        "/register",
        data={
            "full_name": "Race Tester",
            "email": "race@example.com",
            "password": "Password123",
            "confirm_password": "Password123",
        },
    )
    assert resp.status_code == 409
    monkeypatch.setattr(db.session, "commit", original_commit)
    # Session must still be usable after rollback
    assert User.query.filter_by(email="race@example.com").first() is None

    # Simulate IntegrityError during ModelRun synchronization
    monkeypatch.setattr(
        orch.ml_service,
        "load_metrics_artifact",
        lambda: {**metrics, "model_version": "race-version-v1"},
    )
    monkeypatch.setattr(db.session, "commit", _raise_integrity)
    synced = orch.sync_model_run_from_artifact()
    assert synced is None
    monkeypatch.setattr(db.session, "commit", original_commit)
    # Verify session remains clean after rollback
    assert ModelRun.query.count() == 1


def test_shared_history_filter_consistency(auth_client):
    client, _ = auth_client

    client.post(
        "/api/v1/analyze",
        json={
            "product_name": "Alpha Speaker",
            "review_text": "Crystal clear soundstage and rich bass.",
            "engine": "custom_ml",
        },
    )
    client.post(
        "/api/v1/analyze",
        json={
            "product_name": "Beta Cable",
            "review_text": "Frayed and stopped working after one week.",
            "engine": "custom_ml",
        },
    )

    api_filtered = client.get("/api/v1/history?q=Alpha&sentiment=positive&source=single")
    assert api_filtered.status_code == 200
    items = api_filtered.get_json()["data"]
    assert len(items) == 1
    assert items[0]["product_name"] == "Alpha Speaker"

    html_filtered = client.get("/history?q=Beta&source=single")
    assert html_filtered.status_code == 200
    assert b"Beta Cable" in html_filtered.data
    assert b"Alpha Speaker" not in html_filtered.data


def test_initial_migration_file_loads_cleanly():
    mig_path = Path(__file__).resolve().parent.parent / "migrations" / "versions" / "0001_initial_schema.py"
    assert mig_path.exists()
    spec = importlib.util.spec_from_file_location("mig_0001", mig_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.revision == "0001_initial"
    assert callable(module.upgrade)
    assert callable(module.downgrade)
