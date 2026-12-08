import csv
import sys
from pathlib import Path

import pytest

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app import create_app  # noqa: E402
from app.extensions import db  # noqa: E402
from app.models.user import User  # noqa: E402
from app.services.csv_service import BulkCSVService  # noqa: E402
from app.services.ml_service import CustomMLService  # noqa: E402
from app.services.orchestrator import AnalysisOrchestrator  # noqa: E402
from ml.train import train_model  # noqa: E402


@pytest.fixture(scope="session")
def trained_artifacts(tmp_path_factory):
    """Train a temporary pipeline in pytest's tmp dir without modifying ml/data/."""
    out_dir = tmp_path_factory.mktemp("ml_artifacts")
    test_csv = out_dir / "test_fixture_reviews.csv"

    base_rows = [
        ("Crystal clear sound, sturdy aluminum build, and great battery life.", "positive"),
        ("Fast delivery, comfortable fit, and crisp display quality.", "positive"),
        ("Reliable wireless connection and super responsive tactile switches.", "positive"),
        ("Broke after two days, terrible build quality, leaked everywhere.", "negative"),
        ("Overheated and disconnected constantly, completely unusable product.", "negative"),
        ("Refused refund after motor died immediately out of the box.", "negative"),
        ("Works fine for daily use, though battery life is fairly average.", "neutral"),
        ("Decent quality for the price, nothing extraordinary about the sound.", "neutral"),
        ("Arrived on time and functions normally, with slightly stiff buttons.", "neutral"),
    ]
    with test_csv.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(["review_text", "sentiment"])
        for _ in range(5):
            writer.writerows(base_rows)

    model_path = out_dir / "model.joblib"
    metrics_path = out_dir / "metrics.json"
    metrics = train_model(
        data_path=test_csv,
        model_path=model_path,
        metrics_path=metrics_path,
    )
    return {
        "model_path": str(model_path),
        "metrics_path": str(metrics_path),
        "metrics": metrics,
    }


@pytest.fixture()
def app(trained_artifacts):
    application = create_app("testing")
    application.config["ML_MODEL_PATH"] = trained_artifacts["model_path"]
    application.config["ML_METRICS_PATH"] = trained_artifacts["metrics_path"]

    ml_svc = CustomMLService(
        model_path=trained_artifacts["model_path"],
        metrics_path=trained_artifacts["metrics_path"],
    )
    orch = AnalysisOrchestrator(ml_service=ml_svc)
    csv_svc = BulkCSVService(ml_service=ml_svc, max_rows=50, max_chars=5000)

    application.extensions["services"]["ml"] = ml_svc
    application.extensions["services"]["orchestrator"] = orch
    application.extensions["services"]["csv"] = csv_svc

    with application.app_context():
        db.create_all()
        yield application
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def user_factory(app):
    def _create(email: str = "alice@example.com", full_name: str = "Alice Tester", password: str = "SecurePass1"):
        user = User(email=email, full_name=full_name)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        return user

    return _create


@pytest.fixture()
def auth_client(client, user_factory):
    user = user_factory()
    client.post(
        "/login",
        data={"email": user.email, "password": "SecurePass1"},
        follow_redirects=False,
    )
    return client, user
