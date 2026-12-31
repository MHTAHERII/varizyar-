"""Phase 4 Playwright E2E verification script (webapp-testing skill).

Verifies all 4 required demo scenarios + mobile RTL layout and saves proof screenshots:
1. Happy Path (unique amount -> confirmed < 5s + HMAC webhook)
2. Wrong Amount (-> Manual Review Queue -> Manual Assign + HMAC webhook)
3. Duplicate SMS (Idempotency -> zero duplicate deposit or webhook)
4. Late-Arriving SMS (deposit on time, SMS arrives after expiry -> confirms expired payment!)
5. Mobile RTL viewport (375x812, zero horizontal overflow)
"""

import json
from pathlib import Path
import re
import time
import urllib.request

from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parents[1]
RUNTIME_DIR = REPO_ROOT / ".tmp_e2e"
META_FILE = RUNTIME_DIR / "demo_meta.json"
WEBHOOK_LOG = RUNTIME_DIR / "webhooks.jsonl"
SHOTS_DIR = REPO_ROOT / "docs" / "screenshots"
SHOTS_DIR.mkdir(parents=True, exist_ok=True)

BASE_URL = "http://localhost:3010"
API_URL = "http://127.0.0.1:8010"


def _read_webhooks() -> list[dict]:
    if not WEBHOOK_LOG.exists():
        return []
    lines = [ln.strip() for ln in WEBHOOK_LOG.read_text(encoding="utf-8").splitlines() if ln.strip()]
    return [json.loads(ln) for ln in lines]


def _wait_for_webhooks(expected_count: int, timeout: float = 5.0) -> list[dict]:
    deadline = time.time() + timeout
    while time.time() < deadline:
        hooks = _read_webhooks()
        if len(hooks) >= expected_count:
            return hooks
        time.sleep(0.2)
    return _read_webhooks()


def _api_get(api_ctx, path: str, token: str) -> dict | list:
    resp = api_ctx.get(
        f"{API_URL}{path}",
        headers={"Authorization": f"Bearer {token}"},
        timeout=20000,
    )
    assert resp.ok, f"GET {path} failed: {resp.status} {resp.text()}"
    return resp.json()


def _api_post(api_ctx, path: str, token: str, payload: dict) -> dict:
    resp = api_ctx.post(
        f"{API_URL}{path}",
        data=json.dumps(payload),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {token}",
        },
        timeout=20000,
    )
    assert resp.ok, f"POST {path} failed: {resp.status} {resp.text()}"
    return resp.json()


def main() -> None:
    meta = json.loads(META_FILE.read_text(encoding="utf-8"))
    console_errors: list[str] = []
    page_errors: list[str] = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, channel="msedge")
        context = browser.new_context(viewport={"width": 1280, "height": 860}, locale="fa-IR")

        def _proxy_api(route):
            target = route.request.url.replace("http://localhost:8000", API_URL)
            resp = route.fetch(url=target)
            route.fulfill(response=resp)

        context.route("http://localhost:8000/**", _proxy_api)
        page = context.new_page()

        page.on(
            "console",
            lambda msg: console_errors.append(msg.text) if msg.type == "error" else None,
        )
        page.on("pageerror", lambda err: page_errors.append(str(err)))

        # ------------------------------------------------------------------
        # SCENARIO 0: Public Landing Page (/) LP-01..LP-08 + 3D Logo + Mobile
        # ------------------------------------------------------------------
        page.goto(f"{BASE_URL}/", wait_until="networkidle")
        page.wait_for_selector("text=پرداخت کارت‌به‌کارت را", timeout=10000)

        # Verify 3D brand logo images loaded properly
        logo_ok = page.eval_on_selector_all(
            "img[src='/logo-3d.png']",
            "els => els.length >= 2 && els.every(e => e.complete && e.naturalWidth > 0)",
        )
        assert logo_ok, "Expected 3D logo (/logo-3d.png) to load in landing navbar and footer"

        # Test Hero interactive demo: exact amount -> confirmed, then wrong amount -> manual review
        page.get_by_role("button", name="شبیه‌سازی واریز ۵۰۰٬۱۳۷ تومان").click()
        page.wait_for_selector("text=تطبیق قطعی و ارسال وبهوک", timeout=5000)
        page.screenshot(path=str(SHOTS_DIR / "00_landing_page_desktop.png"), full_page=False)

        page.get_by_role("button", name="تست مبلغ اشتباه (۵۰۰٬۰۰۰ تومان)").click()
        page.wait_for_selector("text=ارسال به صف بررسی دستی", timeout=5000)

        # Test REST API tab includes X-VarizYar-Timestamp and X-VarizYar-Delivery-Id
        page.get_by_role("tab", name="REST API").click()
        page.wait_for_selector("text=X-VarizYar-Timestamp", timeout=5000)
        page.wait_for_selector("text=X-VarizYar-Delivery-Id", timeout=5000)

        # Test FAQ accordion
        faq_btn = page.locator("#faq-button-0")
        faq_btn.click()
        assert faq_btn.get_attribute("aria-expanded") == "true"

        # Mobile 375x812 RTL check on Landing Page
        page.set_viewport_size({"width": 375, "height": 812})
        page.wait_for_timeout(300)
        landing_overflow = page.evaluate(
            "() => document.documentElement.scrollWidth > window.innerWidth"
        )
        assert not landing_overflow, "Detected horizontal overflow on 375px Landing Page!"
        page.set_viewport_size({"width": 1280, "height": 860})
        print("[PASS] Scenario 0: Public Landing Page (/) + 3D logo + Hero demo + REST tab + mobile RTL")

        # Login with Demo Quick-Fill
        page.goto(f"{BASE_URL}/login", wait_until="networkidle")
        page.get_by_role("button", name="پر کردن سریع اطلاعات حساب دمو").click()
        page.get_by_role("button", name="ورود به داشبورد").click()
        try:
            page.wait_for_url(re.compile(r"^http://localhost:3010/(dashboard)?$"), timeout=15000)
        except Exception:
            alert_text = page.locator("[role='alert']").all_inner_texts()
            print(f"[DEBUG] url={page.url} alerts={alert_text} console={console_errors} page_err={page_errors}")
            raise
        page.wait_for_load_state("networkidle")
        try:
            page.wait_for_selector("text=DEMO-HAPPY", timeout=10000)
        except Exception:
            body_preview = page.locator("body").inner_text()[:300].replace("\n", " | ")
            print(f"[DEBUG88] url={page.url} console={console_errors} page_err={page_errors} body={body_preview}")
            raise

        access_token = page.evaluate("() => window.localStorage.getItem('varizyar_access_token')")
        assert access_token, "Expected JWT access_token in localStorage"

        # ------------------------------------------------------------------
        # SCENARIO 1: Happy Path (via Simulator UI)
        # ------------------------------------------------------------------
        page.get_by_role("link", name="شبیه‌ساز بانک").click()
        page.wait_for_url(f"{BASE_URL}/simulator", timeout=10000)
        page.wait_for_selector("text=#DEMO-HAPPY", timeout=10000)

        happy_card = page.locator("section div.rounded-xl", has_text="#DEMO-HAPPY").first
        happy_card.get_by_role("button", name="مبلغ دقیق (تأیید)").click()
        page.wait_for_timeout(400)  # Let preview debounce settle
        happy_sms_text = page.locator("div.whitespace-pre-wrap").first.inner_text()

        page.get_by_role("button", name="ارسال پیامک بانکی به سیستم").click()
        page.wait_for_selector("text=تطبیق قطعی انجام شد", timeout=10000)
        page.screenshot(path=str(SHOTS_DIR / "01_happy_path_simulator.png"), full_page=True)

        hooks = _wait_for_webhooks(1)
        assert len(hooks) == 1 and hooks[0]["valid_hmac"] is True
        assert hooks[0]["payload"]["order_ref"] == "DEMO-HAPPY"
        print("[PASS] Scenario 1: Happy path confirmed + HMAC webhook verified")

        # ------------------------------------------------------------------
        # SCENARIO 2: Wrong Amount -> Manual Review Queue -> Manual Assign
        # ------------------------------------------------------------------
        wrong_card = page.locator("section div.rounded-xl", has_text="#DEMO-WRONG").first
        wrong_card.get_by_role("button", name="مبلغ اشتباه (دستی)").click()
        page.wait_for_timeout(400)
        page.get_by_role("button", name="ارسال پیامک بانکی به سیستم").click()
        page.wait_for_selector(
            "text=سفارشی خودکار تأیید نشد — ارسال به صف بررسی دستی", timeout=10000
        )

        # Still only 1 webhook!
        assert len(_read_webhooks()) == 1

        # Navigate to Manual Review Queue and capture screenshot before assigning
        page.get_by_role("link", name="صف بررسی دستی").first.click()
        page.wait_for_url(f"{BASE_URL}/deposits", timeout=10000)
        page.wait_for_selector("text=تخصیص به سفارش", timeout=10000)
        page.screenshot(path=str(SHOTS_DIR / "02_wrong_amount_manual_review.png"), full_page=True)

        # Assign manually to DEMO-WRONG
        page.get_by_role("button", name="تخصیص به سفارش").first.click()
        try:
            page.wait_for_selector("text=DEMO-WRONG", timeout=10000)
        except Exception:
            print(f"[DEBUG] modal_text={page.locator('[role=dialog]').all_inner_texts()} alerts={page.locator('[role=alert]').all_inner_texts()}")
            raise
        page.locator("label", has_text="DEMO-WRONG").click()
        page.get_by_role("button", name="تأیید تخصیص و ارسال وبهوک").click()
        page.wait_for_selector("text=صف بررسی دستی خالی است", timeout=10000)

        hooks = _wait_for_webhooks(2)
        assert len(hooks) == 2 and hooks[1]["valid_hmac"] is True
        assert hooks[1]["payload"]["order_ref"] == "DEMO-WRONG"
        print("[PASS] Scenario 2: Wrong amount -> Manual Review -> Manual Assign + HMAC verified")

        # ------------------------------------------------------------------
        # SCENARIO 3: Duplicate SMS Idempotency (replay exact ingested SMS)
        # ------------------------------------------------------------------
        matched_deposits = _api_get(context.request, "/api/v1/deposits?status=matched", access_token)
        happy_deposit = next(
            d for d in matched_deposits if d["amount"] == meta["happy"]["unique_amount"]
        )
        dup_resp = _api_post(
            context.request,
            "/api/v1/simulator/send",
            access_token,
            {
                "bank_code": "melli",
                "amount": meta["happy"]["unique_amount"],
                "card_id": meta["card_id"],
                "custom_text": happy_deposit["raw_text"],
            },
        )
        assert dup_resp["ingest_result"]["duplicate"] is True, f"Expected duplicate=True, got {dup_resp}"
        time.sleep(0.5)
        assert len(_read_webhooks()) == 2, "Duplicate SMS must NOT trigger a 3rd webhook!"

        # Inspect matched tab in UI showing exact count (2 matched deposits, ZERO duplicate)
        page.get_by_role("button", name="تطبیق‌یافته").click()
        page.wait_for_timeout(500)
        matched_articles = page.locator("article").count()
        assert matched_articles == 2, f"Expected 2 matched deposits, found {matched_articles}"
        page.screenshot(path=str(SHOTS_DIR / "03_duplicate_sms_idempotent.png"), full_page=True)
        print("[PASS] Scenario 3: Duplicate SMS idempotent (duplicate=True, 0 extra deposits/webhooks)")

        # ------------------------------------------------------------------
        # SCENARIO 4: Late-Arriving SMS Confirming EXPIRED Payment
        # ------------------------------------------------------------------
        late_resp = _api_post(
            context.request,
            "/api/v1/simulator/send",
            access_token,
            {
                "bank_code": "mellat",
                "amount": meta["late"]["unique_amount"],
                "card_id": meta["card_id"],
                "sms_time": meta["late"]["deposit_time_iso"],
            },
        )
        assert late_resp["ingest_result"]["matched_payment_id"] == meta["late"]["id"], late_resp
        assert late_resp["ingest_result"]["deposit"]["status"] == "matched"

        hooks = _wait_for_webhooks(3)
        assert len(hooks) == 3 and hooks[2]["valid_hmac"] is True
        assert hooks[2]["payload"]["order_ref"] == "DEMO-LATE"

        # Return to Dashboard and verify all 3 orders are confirmed (including expired DEMO-LATE!)
        page.get_by_role("link", name="پرداخت‌ها و آمار").click()
        page.wait_for_url(re.compile(r"^http://localhost:3010/(dashboard)?$"), timeout=10000)
        page.wait_for_selector("text=۳ سفارش", timeout=10000)
        page.wait_for_selector("text=#DEMO-LATE", timeout=10000)
        page.screenshot(
            path=str(SHOTS_DIR / "04_late_sms_all_confirmed_dashboard.png"), full_page=True
        )
        print("[PASS] Scenario 4: Late SMS confirmed expired DEMO-LATE + 3rd HMAC webhook verified")

        # ------------------------------------------------------------------
        # SCENARIO 5: Mobile RTL Check (375x812, zero horizontal overflow)
        # ------------------------------------------------------------------
        page.set_viewport_size({"width": 375, "height": 812})
        page.wait_for_timeout(400)
        overflow = page.evaluate(
            "() => document.documentElement.scrollWidth > window.innerWidth"
        )
        assert not overflow, "Detected horizontal overflow on 375px mobile viewport!"
        page.screenshot(path=str(SHOTS_DIR / "05_mobile_rtl_dashboard.png"), full_page=False)
        print("[PASS] Scenario 5: Mobile RTL 375px viewport zero overflow")

        assert not console_errors, f"Browser console errors: {console_errors}"
        assert not page_errors, f"Uncaught page errors: {page_errors}"

        browser.close()
        print("\n=== ALL 4 DEMO SCENARIOS + MOBILE RTL PASSED WITH 0 CONSOLE ERRORS ===")


if __name__ == "__main__":
    main()
