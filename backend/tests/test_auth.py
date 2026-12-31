from fastapi.testclient import TestClient


def test_health_endpoint(client: TestClient):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_register_login_and_me_flow(client: TestClient):
    reg = client.post(
        "/api/v1/auth/register",
        json={"mobile": "۰۹۱۲۳۴۵۶۷۸۹", "password": "Password123!"},
    )
    assert reg.status_code == 201
    reg_data = reg.json()
    assert reg_data["seller"]["mobile"] == "09123456789"
    assert reg_data["seller"]["is_demo"] is False
    token = reg_data["access_token"]

    # Duplicate mobile in another format must fail with 409
    dup = client.post(
        "/api/v1/auth/register",
        json={"mobile": "+989123456789", "password": "OtherPassword1!"},
    )
    assert dup.status_code == 409

    # Login with valid credentials
    login = client.post(
        "/api/v1/auth/login",
        json={"mobile": "09123456789", "password": "Password123!"},
    )
    assert login.status_code == 200
    assert login.json()["access_token"]

    # Login with wrong password fails with 401
    bad_login = client.post(
        "/api/v1/auth/login",
        json={"mobile": "09123456789", "password": "WrongPassword!"},
    )
    assert bad_login.status_code == 401

    # /me with valid token
    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["mobile"] == "09123456789"

    # /me without token fails with 401
    assert client.get("/api/v1/auth/me").status_code == 401
    assert (
        client.get(
            "/api/v1/auth/me", headers={"Authorization": "Bearer invalid.jwt.token"}
        ).status_code
        == 401
    )
