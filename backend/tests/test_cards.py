from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Card
from tests.conftest import register_and_get_headers

VALID_MELLI_CARD = "6037991122334455"
INVALID_LUHN_CARD = "6037991122334454"


def test_card_crud_encryption_and_isolation(client: TestClient, db_session: Session):
    headers_a, _ = register_and_get_headers(client, "09120000001")
    headers_b, _ = register_and_get_headers(client, "09120000002")

    # Invalid Luhn must fail
    bad = client.post(
        "/api/v1/cards",
        headers=headers_a,
        json={"card_number": INVALID_LUHN_CARD, "holder_name": "علی رضایی"},
    )
    assert bad.status_code == 422

    # Valid card with Persian digits & auto bank detection
    created = client.post(
        "/api/v1/cards",
        headers=headers_a,
        json={
            "card_number": "۶۰۳۷-۹۹۱۱-۲۲۳۳-۴۴۵۵",
            "holder_name": "علی رضایی",
            "account_last4": "۷۸۹۰",
        },
    )
    assert created.status_code == 201, created.text
    card_data = created.json()
    card_id = card_data["id"]
    assert card_data["bank"] == "ملی"
    assert card_data["last4"] == "4455"
    assert card_data["account_last4"] == "7890"
    assert card_data["card_number"] == VALID_MELLI_CARD
    assert card_data["masked_card_number"] == "****-****-****-4455"

    # Verify encrypted at rest in DB (NFR-02)
    db_card = db_session.get(Card, card_id)
    assert db_card is not None
    assert VALID_MELLI_CARD not in db_card.card_number_encrypted

    # List endpoint returns masked card without full PAN
    listed = client.get("/api/v1/cards", headers=headers_a)
    assert listed.status_code == 200
    assert len(listed.json()) == 1
    assert "card_number" not in listed.json()[0]
    assert listed.json()[0]["masked_card_number"] == "****-****-****-4455"

    # Seller B cannot access, modify, or delete Seller A's card (IDOR check)
    assert client.get(f"/api/v1/cards/{card_id}", headers=headers_b).status_code == 404
    assert (
        client.patch(
            f"/api/v1/cards/{card_id}",
            headers=headers_b,
            json={"holder_name": "هکر"},
        ).status_code
        == 404
    )
    assert client.delete(f"/api/v1/cards/{card_id}", headers=headers_b).status_code == 404

    # Owner can update and delete unused card
    updated = client.patch(
        f"/api/v1/cards/{card_id}",
        headers=headers_a,
        json={"holder_name": "علی رضایی‌فر", "account_last4": "1122"},
    )
    assert updated.status_code == 200
    assert updated.json()["holder_name"] == "علی رضایی‌فر"
    assert updated.json()["account_last4"] == "1122"

    deleted = client.delete(f"/api/v1/cards/{card_id}", headers=headers_a)
    assert deleted.status_code == 204
    assert client.get("/api/v1/cards", headers=headers_a).json() == []
