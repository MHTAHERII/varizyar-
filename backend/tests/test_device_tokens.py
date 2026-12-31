import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.api.deps import get_seller_by_device_token
from app.models import DeviceToken
from tests.conftest import register_and_get_headers


def test_device_token_creation_auth_and_revocation(client: TestClient, db_session: Session):
    headers_a, seller_a = register_and_get_headers(client, "09123333331")
    headers_b, _ = register_and_get_headers(client, "09123333332")

    created = client.post(
        "/api/v1/device-tokens",
        headers=headers_a,
        json={"name": "گوشی سامسونگ فروشگاه"},
    )
    assert created.status_code == 201, created.text
    data = created.json()
    token_id = data["id"]
    raw_token = data["token"]
    assert raw_token.startswith("vy_dev_")
    assert data["is_active"] is True

    # Token is hashed in DB
    db_token = db_session.get(DeviceToken, token_id)
    assert db_token is not None
    assert db_token.token_hash != raw_token

    # List never returns raw token
    listed = client.get("/api/v1/device-tokens", headers=headers_a)
    assert listed.status_code == 200
    assert len(listed.json()) == 1
    assert "token" not in listed.json()[0]

    # Active token authenticates SMS ingest dependency
    resolved_seller = get_seller_by_device_token(x_device_token=raw_token, db=db_session)
    assert resolved_seller.id == seller_a["id"]

    # Seller B cannot revoke Seller A's token
    assert (
        client.post(f"/api/v1/device-tokens/{token_id}/revoke", headers=headers_b).status_code
        == 404
    )

    # Seller A revokes token -> immediately rejected
    revoked = client.post(f"/api/v1/device-tokens/{token_id}/revoke", headers=headers_a)
    assert revoked.status_code == 200
    assert revoked.json()["is_active"] is False
    assert revoked.json()["revoked_at"] is not None

    with pytest.raises(HTTPException) as exc_info:
        get_seller_by_device_token(x_device_token=raw_token, db=db_session)
    assert exc_info.value.status_code == 401
