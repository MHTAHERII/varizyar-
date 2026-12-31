import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.api.deps import get_store_by_api_key
from app.models import Store
from tests.conftest import register_and_get_headers

VALID_MELLI_CARD = "6037991122334455"


def test_store_lifecycle_secrets_and_regeneration(client: TestClient, db_session: Session):
    headers_a, _ = register_and_get_headers(client, "09121111111")
    headers_b, _ = register_and_get_headers(client, "09122222222")

    card_resp = client.post(
        "/api/v1/cards",
        headers=headers_a,
        json={"card_number": VALID_MELLI_CARD, "holder_name": "فروشنده الف"},
    )
    card_id = card_resp.json()["id"]

    # Seller B cannot attach Seller A's card to Seller B's store
    idor_store = client.post(
        "/api/v1/stores",
        headers=headers_b,
        json={"name": "فروشگاه جعلی", "card_id": card_id},
    )
    assert idor_store.status_code == 404

    # Seller A creates store -> api_key and webhook_secret returned once (FR-03)
    created = client.post(
        "/api/v1/stores",
        headers=headers_a,
        json={
            "name": "فروشگاه نمونه",
            "card_id": card_id,
            "webhook_url": "http://localhost:8080/wc-api/varizyar",
            "expiry_minutes": 45,
        },
    )
    assert created.status_code == 201, created.text
    store_data = created.json()
    store_id = store_data["id"]
    raw_api_key = store_data["api_key"]
    raw_webhook_secret = store_data["webhook_secret"]
    assert raw_api_key.startswith("vy_live_")
    assert raw_webhook_secret.startswith("whsec_")
    assert store_data["expiry_minutes"] == 45

    # DB stores hash for API key and ciphertext for webhook secret
    db_store = db_session.get(Store, store_id)
    assert db_store is not None
    assert db_store.api_key_hash != raw_api_key
    assert raw_webhook_secret not in db_store.webhook_secret_encrypted

    # GET store never exposes raw api_key or raw webhook_secret
    fetched = client.get(f"/api/v1/stores/{store_id}", headers=headers_a)
    assert fetched.status_code == 200
    assert "api_key" not in fetched.json()
    assert "webhook_secret" not in fetched.json()
    assert fetched.json()["api_key_prefix"].startswith("vy_live_")

    # Store API key dependency authenticates raw key
    resolved_store = get_store_by_api_key(x_api_key=raw_api_key, db=db_session)
    assert resolved_store.id == store_id

    # Linked card cannot be deleted (409)
    assert client.delete(f"/api/v1/cards/{card_id}", headers=headers_a).status_code == 409

    # Regenerate API key invalidates old key immediately
    regen_key = client.post(f"/api/v1/stores/{store_id}/regenerate-api-key", headers=headers_a)
    assert regen_key.status_code == 200
    new_api_key = regen_key.json()["api_key"]
    assert new_api_key != raw_api_key

    with pytest.raises(HTTPException) as exc_info:
        get_store_by_api_key(x_api_key=raw_api_key, db=db_session)
    assert exc_info.value.status_code == 401
    assert get_store_by_api_key(x_api_key=new_api_key, db=db_session).id == store_id

    # Regenerate webhook secret
    regen_secret = client.post(
        f"/api/v1/stores/{store_id}/regenerate-webhook-secret", headers=headers_a
    )
    assert regen_secret.status_code == 200
    assert regen_secret.json()["webhook_secret"] != raw_webhook_secret


def test_delete_store_allows_empty_and_blocks_store_with_payments(client: TestClient):
    headers_a, _ = register_and_get_headers(client, "09123331111")
    headers_b, _ = register_and_get_headers(client, "09123332222")

    card_id = client.post(
        "/api/v1/cards",
        headers=headers_a,
        json={"card_number": VALID_MELLI_CARD, "holder_name": "فروشنده الف"},
    ).json()["id"]

    empty_store = client.post(
        "/api/v1/stores",
        headers=headers_a,
        json={"name": "فروشگاه آزمایشی", "card_id": card_id},
    ).json()

    # Seller B cannot delete Seller A's store (IDOR protection)
    empty_id = empty_store["id"]
    assert client.delete(f"/api/v1/stores/{empty_id}", headers=headers_b).status_code == 404

    # Empty store deletes cleanly (204)
    assert client.delete(f"/api/v1/stores/{empty_id}", headers=headers_a).status_code == 204
    assert client.get(f"/api/v1/stores/{empty_id}", headers=headers_a).status_code == 404

    # Store with an existing payment cannot be deleted (409) to preserve audit history
    active_store = client.post(
        "/api/v1/stores",
        headers=headers_a,
        json={"name": "فروشگاه فعال", "card_id": card_id},
    ).json()
    pay_resp = client.post(
        "/api/v1/payments",
        headers={"X-API-Key": active_store["api_key"]},
        json={"amount": 100_000, "order_ref": "STORE-DEL-1"},
    )
    assert pay_resp.status_code == 201

    del_active = client.delete(f"/api/v1/stores/{active_store['id']}", headers=headers_a)
    assert del_active.status_code == 409
    assert client.get(f"/api/v1/stores/{active_store['id']}", headers=headers_a).status_code == 200
