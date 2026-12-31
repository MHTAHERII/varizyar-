"""Prepare isolated SQLite DB for Phase 4 webapp-testing Playwright 4-scenario demo."""

from datetime import UTC, datetime, timedelta
import json
import os
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"
RUNTIME_DIR = REPO_ROOT / ".tmp_e2e"
RUNTIME_DIR.mkdir(exist_ok=True)

DB_FILE = RUNTIME_DIR / "phase4_demo.db"
SECRET_FILE = RUNTIME_DIR / "webhook_secret.txt"
WEBHOOK_LOG = RUNTIME_DIR / "webhooks.jsonl"
META_FILE = RUNTIME_DIR / "demo_meta.json"

for path in (DB_FILE, WEBHOOK_LOG):
    if path.exists():
        path.unlink()

os.environ["DATABASE_URL"] = f"sqlite:///{DB_FILE.as_posix()}"
os.environ["APP_ENV"] = "development"

sys.path.insert(0, str(BACKEND_DIR))

from app.core.security import decrypt_secret  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.db.session import SessionLocal, engine  # noqa: E402
import app.models  # noqa: E402, F401
from app.models import PaymentStatus, Store  # noqa: E402
from app.scripts.seed_demo import seed_demo_data  # noqa: E402
from app.services.payment_service import create_or_get_payment  # noqa: E402

Base.metadata.create_all(bind=engine)
info = seed_demo_data()

db = SessionLocal()
try:
    store = db.get(Store, info["store_id"])
    assert store is not None
    store.webhook_url = "http://127.0.0.1:8099/?wc-api=varizyar"
    db.commit()

    raw_secret = decrypt_secret(store.webhook_secret_encrypted)
    SECRET_FILE.write_text(raw_secret, encoding="utf-8")

    now = datetime.now(UTC)
    p_happy = create_or_get_payment(
        db, store=store, base_amount=500_000, order_ref="DEMO-HAPPY", now=now
    ).payment
    p_wrong = create_or_get_payment(
        db, store=store, base_amount=350_000, order_ref="DEMO-WRONG", now=now
    ).payment

    # Late-SMS order: created 2 hours ago, expired 1.5 hours ago!
    t_late_created = now - timedelta(hours=2)
    p_late = create_or_get_payment(
        db, store=store, base_amount=420_000, order_ref="DEMO-LATE", now=t_late_created
    ).payment
    p_late.status = PaymentStatus.EXPIRED.value
    db.commit()

    meta = {
        "card_id": info["card_id"],
        "store_id": info["store_id"],
        "happy": {"id": p_happy.id, "unique_amount": p_happy.unique_amount},
        "wrong": {"id": p_wrong.id, "unique_amount": p_wrong.unique_amount},
        "late": {
            "id": p_late.id,
            "unique_amount": p_late.unique_amount,
            "deposit_time_iso": (t_late_created + timedelta(minutes=15)).isoformat(),
        },
    }
    META_FILE.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(f"PHASE4_DB_READY happy={p_happy.unique_amount} wrong={p_wrong.unique_amount} late={p_late.unique_amount}")
finally:
    db.close()
