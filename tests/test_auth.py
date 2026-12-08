def test_unauthenticated_redirects_and_api_401(client):
    resp_html = client.get("/", follow_redirects=False)
    assert resp_html.status_code == 302
    assert "/login" in resp_html.headers["Location"]

    resp_api = client.get("/api/v1/history")
    assert resp_api.status_code == 401
    assert resp_api.get_json()["error"] == "unauthorized"


def test_register_login_and_logout(client):
    bad_reg = client.post(
        "/register",
        data={
            "full_name": "Alex",
            "email": "alex@example.com",
            "password": "short",
            "confirm_password": "short",
        },
    )
    assert bad_reg.status_code == 400

    ok_reg = client.post(
        "/register",
        data={
            "full_name": "Alex Morgan",
            "email": "alex@example.com",
            "password": "Password123",
            "confirm_password": "Password123",
        },
        follow_redirects=False,
    )
    assert ok_reg.status_code == 302

    # Duplicate registration fails with 409 after logout
    client.post("/logout")
    dup_reg = client.post(
        "/register",
        data={
            "full_name": "Alex Morgan",
            "email": "alex@example.com",
            "password": "Password123",
            "confirm_password": "Password123",
        },
    )
    assert dup_reg.status_code == 409

    # Valid login
    login_resp = client.post(
        "/login",
        data={"email": "alex@example.com", "password": "Password123"},
        follow_redirects=False,
    )
    assert login_resp.status_code == 302

    dash_resp = client.get("/")
    assert dash_resp.status_code == 200
