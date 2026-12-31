# Tasks: VarizYar MVP & Landing Page

**Input**: `specs/001-varizyar-mvp/spec.md`, `specs/001-varizyar-mvp/plan.md`

## Phase 1: Setup & Core Security/CRUD (MVP Phase 1)
- [x] T001 Scaffold monorepo, Docker Compose, PostgreSQL + Alembic initial schema in `backend/alembic/versions/20261231_0001_initial_schema.py` and `docker-compose.yml`
- [x] T002 Implement security core (bcrypt, JWT, Fernet encryption, keyed SHA-256 token hashing, PAN log masking) in `backend/app/core/security.py` and `backend/app/core/logging.py`
- [x] T003 Implement Auth, Luhn-validated Cards, Stores, and DeviceTokens CRUD APIs in `backend/app/api/v1/`

## Phase 2: Allocation, SMS Parsing & Deterministic Matching (MVP Phase 2)
- [x] T004 Implement `create_or_get_payment` with `AmountReservation` `UNIQUE(card_id, unique_amount)`, 24h cooldown, and `order_ref` idempotency in `backend/app/services/payment_service.py`
- [x] T005 Implement Persian bank SMS parser (8 banks / 10 templates, Jalali `Asia/Tehran`, OTP/debit/ad filtering) in `backend/app/services/sms_parser.py`
- [x] T006 Implement deterministic matching engine, atomic 1:1 pair confirmation, late SMS support, and manual review queue APIs in `backend/app/services/matching_service.py` and `backend/app/api/v1/deposits.py`

## Phase 3: Signed Webhooks & Demo Bank Simulator (MVP Phase 3)
- [x] T007 Implement HMAC-SHA256 webhook dispatcher with 5-step retry schedule (`1, 5, 15, 30, 60` min) and stateless retry worker in `backend/app/services/webhook_service.py` and `backend/app/main.py`
- [x] T008 Implement demo-only bank SMS simulator hitting real `/api/v1/sms/ingest` and demo seeder in `backend/app/api/v1/simulator.py` and `backend/app/scripts/seed_demo.py`

## Phase 4: Seller Dashboard & Public Landing Page (MVP Phase 4 + LP)
- [x] T009 Implement Persian RTL Seller Dashboard (`/dashboard`, `/deposits`, `/settings`, `/simulator`, `/login`, `/register`) in `frontend/src/app/`
- [x] T010 Implement Public Landing Page (`/`) with interactive Hero demo, integrations tabs, security cards, and FAQ in `frontend/src/app/page.tsx` and `frontend/src/components/landing/`

## Phase 5: WooCommerce Gateway Plugin (MVP Phase 5)
- [x] T011 Implement WooCommerce gateway plugin (`HPOS`, `Checkout Blocks`, `IRR->Toman ceil`, copy/countdown box, server-side status polling, HMAC webhook processor, `uninstall.php`, `index.php` guards) in `woocommerce-plugin/varizyar-woocommerce/`

## Phase 6: Audit Hardening, E2E & Architecture Diagram (Audit Phases 2–6)
- [x] T012 Harden FR-07 post-confirm cooldown, FR-12 untimed dedup window, FR-17 atomic 1:1 concurrency, and NFR-05 multi-worker retry in `backend/tests/test_phase2_core_hardening.py`
- [x] T013 Harden WooCommerce nonces, timestamp replay protection, escaping, and HPOS ownership checks in `woocommerce-plugin/varizyar-woocommerce/`
- [x] T014 Implement 4-scenario + mobile RTL Playwright E2E suite and capture proof screenshots in `scripts/e2e_demo_playwright.py` and `docs/screenshots/`
- [x] T015 Generate code-evidenced interactive architecture diagram with `archify` in `docs/architecture.html`

## Phase 7: Convergence

- [x] T016 Store prior `(payment_id, unique_amount)` pairs in `_varizyar_known_payments` order meta in `woocommerce-plugin/varizyar-woocommerce/includes/class-varizyar-gateway.php` and accept valid late-SMS webhooks matching any known pair in `class-varizyar-webhook-processor.php` per FR-15, FR-32, SC-05 (contradicts)
- [ ] T017 Collect real physical Iranian bank SMS samples (Melli, Mellat, Saderat, Tejarat, Sepah, Pasargad, Saman/Blu), tune regex patterns in `backend/app/services/sms_parser.py`, and add anonymized regression fixtures in `backend/tests/test_sms_parser.py` per FR-09, SC-02 (missing)
- [ ] T018 Execute `php -l` and `php tests/run_tests.php` inside a PHP 8.2 container and run the live WordPress + WooCommerce checkout-to-webhook `Processing` smoke test via `docker compose --profile demo up` per FR-26..FR-30, SC-07, Constitution V (missing)
- [ ] T019 Fix `backend/Dockerfile` package copy order, add `required: false` to `.env` in `docker-compose.yml`, set `HOSTNAME=0.0.0.0` + copy `public/` in `frontend/Dockerfile` (done), and verify `alembic upgrade head` + full stack startup against real PostgreSQL 16 (pending Docker Desktop) per SC-08, plan: deployment (partial)
- [x] T020 Add production SSRF private/loopback IP guard to `validate_webhook_url` in `backend/app/core/validators.py`, production security headers in `backend/app/main.py`, and rate limiting on `/api/v1/auth/login`, `/api/v1/auth/register`, and `/api/v1/sms/ingest` per NFR-02, Constitution III (partial)
- [x] T021 Add atomic `POST /api/v1/device-tokens/{token_id}/regenerate` endpoint in `backend/app/api/v1/device_tokens.py`, add one-click device token regeneration and editable store name + consistent `/?wc-api=varizyar` placeholder in `frontend/src/app/settings/page.tsx` per FR-24 (partial)
- [x] T022 Add configurable `enforce_bank_sender_whitelist: bool = False` in `backend/app/core/config.py` and wire `is_sender_allowed(sender)` into `backend/app/services/matching_service.py` per FR-34 (partial)
- [x] T023 Update webhook sample headers in `frontend/src/components/landing/Integrations.tsx` to include `X-VarizYar-Timestamp` and `X-VarizYar-Delivery-Id`, add `target="_blank" rel="noopener noreferrer"` to external links in `frontend/src/app/page.tsx`, and add Playwright E2E coverage for Landing Page `/` (desktop + 375px mobile + Hero interactive demo) per LP-01..LP-08, SC-08 (partial)
- [x] T024 Update `DEMO_GUIDE.md` and `README.md` to fix `/dashboard` vs `/` routes, remove premature `run_tests.php` pass claim, document Spec Kit, and add a script to build upload-ready `varizyar-woocommerce.zip` excluding `tests/` per Constitution V, SC-07 (contradicts)
- [x] T025 Expose `parser_version` from `backend/app/services/sms_parser.py` in `/health` response in `backend/app/main.py` per SRS §7 (partial)
