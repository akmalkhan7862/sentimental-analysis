from app.models.review import Review, SentimentResult


def test_analyze_endpoint_validation_and_persistence(auth_client):
    client, _ = auth_client

    bad = client.post("/api/v1/analyze", json={"review_text": "  ", "engine": "custom_ml"})
    assert bad.status_code == 400

    bad_engine = client.post(
        "/api/v1/analyze",
        json={"review_text": "Crystal clear sound quality.", "engine": "unknown_engine"},
    )
    assert bad_engine.status_code == 400

    res = client.post(
        "/api/v1/analyze",
        json={
            "product_name": "Mechanical Keyboard Pro",
            "product_category": "Peripherals",
            "review_text": "Tactile switches feel crisp and sturdy aluminum frame has zero flex.",
            "engine": "custom_ml",
        },
    )
    assert res.status_code == 201
    body = res.get_json()["data"]
    assert body["results"]["custom_ml"]["status"] == "success"
    assert body["results"]["custom_ml"]["predicted_label"] in {"positive", "negative", "neutral"}
    assert Review.query.count() == 1
    assert SentimentResult.query.count() == 1


def test_analyze_returns_503_when_model_unavailable(app, auth_client, tmp_path):
    client, _ = auth_client
    ml = app.extensions["services"]["ml"]
    ml.model_path = tmp_path / "missing.joblib"
    ml.reload()

    res = client.post(
        "/api/v1/analyze",
        json={"review_text": "Crystal clear sound quality."},
    )
    assert res.status_code == 503
    assert res.get_json()["error"] == "engine_unavailable"


def test_user_data_isolation(client, user_factory):
    u1 = user_factory("u1@example.com", "User One", "Password123")
    u2 = user_factory("u2@example.com", "User Two", "Password123")

    client.post("/login", data={"email": u1.email, "password": "Password123"})
    create_resp = client.post(
        "/api/v1/analyze",
        json={"review_text": "Great build quality and fast shipping.", "engine": "custom_ml"},
    )
    review_id = create_resp.get_json()["data"]["id"]
    client.post("/logout")

    client.post("/login", data={"email": u2.email, "password": "Password123"})
    get_resp = client.get(f"/api/v1/reviews/{review_id}")
    assert get_resp.status_code == 404
    del_resp = client.delete(f"/api/v1/reviews/{review_id}")
    assert del_resp.status_code == 404
