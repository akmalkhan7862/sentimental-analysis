import io


def test_bulk_csv_upload_and_safe_export(auth_client):
    client, _ = auth_client

    csv_body = (
        "product_name,product_category,rating,review_text\n"
        "\"=CMD()Headphones\",\"Audio\",5,\"Crystal clear sound and amazing battery life.\"\n"
        "\"Desk Chair\",\"Furniture\",1,\"Gas cylinder sank and lumbar support broke immediately.\"\n"
        "\"Bad Row\",\"Misc\",3,\"ok\"\n"
    ).encode("utf-8")

    resp = client.post(
        "/api/v1/bulk",
        data={
            "engine": "custom_ml",
            "file": (io.BytesIO(csv_body), "reviews.csv"),
        },
        content_type="multipart/form-data",
    )
    assert resp.status_code == 201
    batch = resp.get_json()["data"]
    assert batch["total_rows"] == 3
    assert batch["processed_rows"] == 2
    assert batch["failed_rows"] == 1
    assert batch["status"] == "completed_with_errors"

    export_resp = client.get(f"/api/v1/bulk/{batch['id']}/export")
    assert export_resp.status_code == 200
    csv_out = export_resp.data.decode("utf-8")
    # Formula injection prefix escaped
    assert "'=CMD()Headphones" in csv_out
    assert "sentiment,confidence,created_at" in csv_out

    summary_resp = client.get(f"/api/v1/bulk/{batch['id']}/summary")
    assert summary_resp.status_code == 200
    summary = summary_resp.get_json()["data"]
    assert summary["kpis"]["analyzed_count"] == 2
    assert len(summary["sample_reviews"]) == 2
    assert set(summary["distribution"].keys()) == {"positive", "neutral", "negative"}


def test_bulk_csv_validation_errors(auth_client):
    client, _ = auth_client

    bad_ext = client.post(
        "/api/v1/bulk",
        data={"engine": "custom_ml", "file": (io.BytesIO(b"hello"), "notes.txt")},
        content_type="multipart/form-data",
    )
    assert bad_ext.status_code == 400

    missing_col = client.post(
        "/api/v1/bulk",
        data={"engine": "custom_ml", "file": (io.BytesIO(b"id,stars\n1,5\n"), "bad.csv")},
        content_type="multipart/form-data",
    )
    assert missing_col.status_code == 400


def test_bulk_csv_arbitrary_schema_and_delete_dataset(auth_client):
    client, _ = auth_client

    # Arbitrary header name ('customer_verbatim') not in standard candidate list
    csv_body = (
        "record_id,customer_verbatim,brand\n"
        "101,\"Crystal clear sound and great battery life!\",\"AcmeAudio\"\n"
        "102,\"Broke after two days and leaked everywhere.\",\"AcmeAudio\"\n"
    ).encode("utf-8")

    resp = client.post(
        "/api/v1/bulk",
        data={"file": (io.BytesIO(csv_body), "survey.csv")},
        content_type="multipart/form-data",
    )
    assert resp.status_code == 201
    batch = resp.get_json()["data"]
    assert batch["processed_rows"] == 2

    del_resp = client.delete(f"/api/v1/bulk/{batch['id']}")
    assert del_resp.status_code == 200
    assert del_resp.get_json()["deleted_reviews"] == 2

    # Confirm summary and history are clean after dataset removal
    assert client.get(f"/api/v1/bulk/{batch['id']}/summary").status_code == 404
    assert client.get("/api/v1/history").get_json()["meta"]["total"] == 0
