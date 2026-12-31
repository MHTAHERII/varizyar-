"""Idempotent demo data seeder for BuildUp Challenge showcase.

Run with:
    python -m app.scripts.seed_demo
"""

from sqlalchemy import select

from app.core.security import (
    encrypt_secret,
    generate_api_key,
    generate_device_token,
    generate_webhook_secret,
    hash_password,
)
from app.db.session import SessionLocal
from app.models import Card, DeviceToken, Seller, Store

DEMO_MOBILE = "09120000000"
DEMO_PASSWORD = "Demo1234!"
DEMO_CARD_NUMBER = "6037991122334455"
DEMO_ACCOUNT_LAST4 = "7890"
DEMO_STORE_NAME = "فروشگاه دمو واریزیار"
DEMO_WEBHOOK_URL = "http://wordpress/?wc-api=varizyar"


def seed_demo_data() -> dict[str, str]:
    db = SessionLocal()
    try:
        seller = db.scalar(select(Seller).where(Seller.mobile == DEMO_MOBILE))
        created_items: dict[str, str] = {"mobile": DEMO_MOBILE, "password": DEMO_PASSWORD}

        if seller is None:
            seller = Seller(
                mobile=DEMO_MOBILE,
                password_hash=hash_password(DEMO_PASSWORD),
                is_demo=True,
            )
            db.add(seller)
            db.flush()
            created_items["seller_status"] = "created"
        else:
            if not seller.is_demo:
                seller.is_demo = True
            created_items["seller_status"] = "existing"

        card = db.scalar(select(Card).where(Card.seller_id == seller.id).limit(1))
        if card is None:
            card = Card(
                seller_id=seller.id,
                card_number_encrypted=encrypt_secret(DEMO_CARD_NUMBER),
                holder_name="فروشنده دمو واریزیار",
                bank="ملی",
                last4=DEMO_CARD_NUMBER[-4:],
                account_last4=DEMO_ACCOUNT_LAST4,
            )
            db.add(card)
            db.flush()

        store = db.scalar(select(Store).where(Store.seller_id == seller.id).limit(1))
        if store is None:
            raw_api_key, api_key_hash, api_key_prefix = generate_api_key()
            raw_webhook_secret = generate_webhook_secret()
            store = Store(
                seller_id=seller.id,
                card_id=card.id,
                name=DEMO_STORE_NAME,
                api_key_hash=api_key_hash,
                api_key_prefix=api_key_prefix,
                webhook_url=DEMO_WEBHOOK_URL,
                webhook_secret_encrypted=encrypt_secret(raw_webhook_secret),
                expiry_minutes=30,
            )
            db.add(store)
            db.flush()
            created_items["api_key"] = raw_api_key
            created_items["webhook_secret"] = raw_webhook_secret

        device_token = db.scalar(
            select(DeviceToken)
            .where(DeviceToken.seller_id == seller.id, DeviceToken.revoked_at.is_(None))
            .limit(1)
        )
        if device_token is None:
            raw_dev, dev_hash, dev_prefix = generate_device_token()
            device_token = DeviceToken(
                seller_id=seller.id,
                name="شبیه‌ساز دمو",
                token_hash=dev_hash,
                token_prefix=dev_prefix,
            )
            db.add(device_token)
            created_items["device_token"] = raw_dev

        db.commit()
        created_items["seller_id"] = seller.id
        created_items["card_id"] = card.id
        created_items["store_id"] = store.id
        return created_items
    finally:
        db.close()


if __name__ == "__main__":
    result = seed_demo_data()
    print("=== VarizYar Demo Seed ===")
    for k, v in result.items():
        print(f"  {k}: {v}")
