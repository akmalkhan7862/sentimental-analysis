def test_analytics_and_model_metrics_endpoints(auth_client):
    client, _ = auth_client

    client.post(
        "/api/v1/analyze",
        json={
            "product_name": "Headphones",
            "review_text": "Crystal clear sound and comfortable fit all day.",
        },
    )
    client.post(
        "/api/v1/analyze",
        json={
            "product_name": "USB Hub",
            "review_text": "Overheated and disconnected constantly, terrible product.",
        },
    )

    analytics_resp = client.get("/api/v1/analytics")
    assert analytics_resp.status_code == 200
    summary = analytics_resp.get_json()["data"]
    assert summary["kpis"]["total_reviews"] == 2
    assert summary["kpis"]["avg_confidence"] is not None
    assert set(summary["distribution"].keys()) == {"positive", "neutral", "negative"}

    metrics_resp = client.get("/api/v1/model-metrics")
    assert metrics_resp.status_code == 200
    metrics_data = metrics_resp.get_json()["data"]
    assert metrics_data["model_run"]["accuracy"] > 0.0
    assert list(metrics_data["engines"].keys()) == ["custom_ml"]
