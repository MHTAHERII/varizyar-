# Feature Specification: VarizYar MVP & Landing Page

**Feature Branch**: `001-varizyar-mvp`  
**Created**: 2026-12-31  
**Status**: Active (Baseline from SRS v1.1 + Landing Page SRS v1.0)  
**Input**: `varizyar-srs-v1.1.pdf` (FR-01..FR-35, NFR-01..NFR-07, §4–§6) and `docs/LANDING_PAGE_SRS.md` (LP-01..LP-08)

## User Scenarios & Testing

### User Story 1 - Automatic Card-to-Card Checkout & Confirmation (Priority: P1)
A customer selects "کارت‌به‌کارت خودکار (واریزیار)" in WooCommerce (or any store via API), receives a unique Toman/Rial amount and destination card with countdown/copy controls, transfers the exact amount, and when the bank SMS reaches `/api/v1/sms/ingest`, VarizYar confirms the order in under 5 seconds and sends an HMAC-SHA256 webhook moving the WooCommerce order to `Processing`.

**Acceptance Scenarios**:
1. **Given** a store connected to a card, **When** `POST /api/v1/payments` is called concurrently for equal base amounts, **Then** every payment receives a distinct `unique_amount = base_amount + (1..999)` protected by DB uniqueness and 24h cooldown (FR-04..FR-07).
2. **Given** an active pending payment, **When** a matching bank SMS arrives at `POST /api/v1/sms/ingest` within the payment window, **Then** the payment becomes `confirmed`, a signed HMAC-SHA256 webhook is delivered in <5s, and WooCommerce transitions the order to `Processing` once (FR-08..FR-15, FR-19, FR-29).
3. **Given** an already-expired payment where the customer paid on time, **When** the bank SMS arrives late (within 24h of expiry), **Then** VarizYar still confirms the expired payment and dispatches the signed webhook (FR-14, FR-15).

### User Story 2 - Safe Failure Handling & Manual Review Queue (Priority: P1)
When a customer transfers the wrong amount, sends a duplicate SMS, or an SMS has an unreadable timestamp or multiple matching candidates, no order is auto-confirmed; unmatched deposits appear in the seller's Manual Review Queue for explicit assignment or rejection.

**Acceptance Scenarios**:
1. **Given** a deposit with wrong amount, unreadable timestamp, or >1 candidate, **When** ingested, **Then** status is `unmatched` and zero webhooks are sent (FR-16, FR-33).
2. **Given** a duplicate SMS (same text & time, or untimed retry), **When** ingested again, **Then** `duplicate=true` is returned with zero new deposits or webhooks (FR-12, NFR-04).
3. **Given** an `unmatched` deposit, **When** the seller assigns it to a pending/expired payment or rejects it, **Then** 1:1 atomicity is enforced, assigning triggers a webhook, and rejecting sets status `rejected` (FR-17, FR-18, FR-23).

### User Story 3 - Seller Onboarding, Configuration & Demo Simulator (Priority: P2)
A seller registers/logs in, adds Luhn-validated destination cards, creates stores with API Key/Webhook Secret/expiry, manages revocable/rotatable device tokens, views today's stats and payment/webhook logs, and (on demo accounts only) tests the full pipeline via the Bank SMS Simulator.

**Acceptance Scenarios**:
1. **Given** a seller in `/settings`, **When** creating/editing cards, stores, and device tokens, **Then** Luhn validation, one-time API key display, regeneration of API key, webhook secret, and device token, and revocation work cleanly (FR-01..FR-03, FR-08, FR-24).
2. **Given** a non-demo seller, **When** calling `/api/v1/simulator/*`, **Then** HTTP 403 is returned; demo sellers hit the real `/api/v1/sms/ingest` (FR-31).

### User Story 4 - WooCommerce Plugin Security, Currency & Polling (Priority: P2)
A WordPress/WooCommerce store owner configures VarizYar gateway settings (HPOS + Blocks compatible), converts Rial stores to Toman with ceiling rounding, displays copyable Toman/Rial/card instructions, polls status server-side without leaking the API key, and handles order renewal safely even if a late SMS arrives for an earlier expired payment.

**Acceptance Scenarios**:
1. **Given** a WooCommerce store in `IRR` (Rial), **When** creating a payment, **Then** the plugin converts to Toman using `ceil(rial / 10)` (FR-35).
2. **Given** a customer on the order-pay page, **When** polling payment status, **Then** requests go to WordPress (`order_id` + `order_key` + nonce) and never expose `api_key` to the browser (FR-27, FR-28).
3. **Given** a webhook with invalid HMAC, replay/stale timestamp, or duplicate delivery, **When** received, **Then** invalid requests get 401 and duplicates return 200 with zero duplicate status/note side effects (FR-29, NFR-02, NFR-04).

### User Story 5 - Public Persian RTL Landing Page & Interactive Demo (Priority: P3)
Visitors land on `/` (public, no forced login) to understand VarizYar's value, interact with a client-side mini-demo (exact match vs wrong amount), inspect WooCommerce/REST API integration tabs, review security/legal transparency and FAQs, and jump into `/login` or `/dashboard`.

**Acceptance Scenarios**:
1. **Given** a visitor on `/` at desktop (`1280px`) and mobile (`375px`), **When** interacting with the Hero demo, WooCommerce/API tabs, FAQ accordion, and mobile nav, **Then** all sections LP-01..LP-08 render with zero horizontal overflow, accurate API headers, and zero console errors.

## Requirements

### Functional Requirements (SRS v1.1 + Landing Page SRS v1.0)

- **FR-01**: Seller registration & login with Iranian mobile and password.
- **FR-02**: Destination card registration (Luhn-validated 16-digit PAN, holder name, bank, optional `account_last4`).
- **FR-03**: Store creation attached to a card, generating one-time-visible `api_key` and `webhook_secret`, both regenerable.
- **FR-04**: `POST /api/v1/payments` accepting integer Toman `amount` and `order_ref` via `X-API-Key`.
- **FR-05**: Unique amount allocation `base_amount + random(1..999)` per card with DB unique constraint; error if exhausted.
- **FR-06**: Payment response includes `unique_amount`, `card_number`, `holder_name`, `expires_at` (default 30 min).
- **FR-07**: Overdue pending payments expire; `unique_amount` remains reserved for 24h after expiry AND after confirmation.
- **FR-08**: `POST /api/v1/sms/ingest` authenticated via revocable `X-Device-Token` separate from store API keys.
- **FR-09**: Regex parser supporting major Iranian banks (Melli, Mellat, Saderat, Tejarat, Sepah, Pasargad, Saman/Blu, etc.), validated against real bank SMS samples, extracting amount, last4, time, optional balance, and tracking number.
- **FR-10**: Persian/Arabic numeral & separator normalization and Rial-to-Toman conversion.
- **FR-11**: Ignore withdrawal/debit, OTP, and promotional SMS.
- **FR-12**: Duplicate SMS idempotency (same text & time, plus untimed retry protection).
- **FR-13**: Match deposits against `pending` and `expired` payments of eligible card(s).
- **FR-14**: Deterministic match rules (exact unique amount, deposit time within `[created_at, expires_at]`, SMS received within 24h of expiry, last4 match or single-card fallback).
- **FR-15**: Auto-confirm matched payment (including expired) and dispatch signed webhook.
- **FR-16**: Zero or >1 candidates stay in `unmatched` manual review queue; never auto-confirm.
- **FR-17**: Strict 1:1 deposit-to-payment binding enforced atomically.
- **FR-18**: Manual assign (pending/expired -> confirmed + webhook) and manual reject (`rejected`).
- **FR-19**: Webhook payload (`payment_id`, `order_ref`, `amount`, `confirmed_at`) signed with HMAC-SHA256.
- **FR-20**: Failed webhook retries up to 5 times at `1, 5, 15, 30, 60` minutes.
- **FR-21**: `GET /api/v1/payments/{id}` status lookup via `X-API-Key`.
- **FR-22**: Seller dashboard payments list with status, amount, order, time, and webhook status.
- **FR-23**: Seller dashboard unmatched deposits queue with assign/reject actions.
- **FR-24**: Seller settings for destination card, expiry duration, webhook URL, and regeneration of API key, webhook secret, and device token.
- **FR-25**: Today's confirmed count and total amount (Asia/Tehran boundary).
- **FR-26**: WooCommerce gateway "کارت‌به‌کارت خودکار (واریزیار)".
- **FR-27**: Checkout payment box with Toman/Rial unique amount, card number, holder name, copy buttons, and countdown.
- **FR-28**: Server-side status polling via WooCommerce (`order_key`), never exposing API key to browser.
- **FR-29**: Verified HMAC webhook transitions order to `Processing` with note, idempotently.
- **FR-30**: WooCommerce settings: API URL, API key, webhook secret, enable/disable, title, description.
- **FR-31**: Demo-only bank SMS simulator hitting real `/api/v1/sms/ingest`.
- **FR-32**: Duplicate `order_ref` idempotency (same amount returns active payment; different amount returns 409; expired creates new payment).
- **FR-33**: Jalali calendar + `Asia/Tehran`, omitted year inference, minute precision when seconds omitted, received time fallback when absent, unreadable timestamp -> manual review.
- **FR-34**: Bank SMS sender shortcode whitelist check (configurable / ready for Android phase).
- **FR-35**: WooCommerce Rial (`IRR`) to Toman ceiling conversion.
- **LP-01..LP-08**: Public Persian RTL landing page at `/` with sticky nav, interactive Hero demo, problem/solution, 4 steps, Bento features, WooCommerce/REST API tabs matching live API headers, security cards, FAQ accordion, and footer.

### Non-Functional Requirements

- **NFR-01**: SMS ingest to webhook dispatch < 5 seconds.
- **NFR-02**: HTTPS enforcement in production, encrypted card/webhook secret, hashed API/device tokens, masked PANs in logs, SSRF/rate-limit defenses, constant-time HMAC verification.
- **NFR-03**: Raw SMS kept strictly for matching/disputes; seller can disconnect/revoke anytime.
- **NFR-04**: Idempotent SMS & webhook processing; transient store outage never loses confirmation.
- **NFR-05**: Stateless API supporting multiple horizontal instances.
- **NFR-06**: Persian RTL UI, thousand-separated tabular numerals, WCAG 2.2 AA accessibility.
- **NFR-07**: Zero money custody; matching tool only.

## Success Criteria (MVP Acceptance — SRS §6)

- **SC-01**: Concurrent unique amount allocation produces zero duplicates per card across stores.
- **SC-02**: Parser accurately parses >=5 major Iranian bank templates (including real physical SMS samples).
- **SC-03**: Deterministic match & signed webhook dispatch complete in < 5 seconds.
- **SC-04**: Wrong-amount and duplicate SMS confirm zero orders.
- **SC-05**: Late-arriving SMS for an on-time deposit confirms the expired order (including WooCommerce renewal edge cases).
- **SC-06**: Duplicate `order_ref` never creates a second active payment.
- **SC-07**: WooCommerce plugin passes PHP lint + unit tests (`run_tests.php`) and live WordPress checkout -> `Processing` verification.
- **SC-08**: PostgreSQL + Alembic migration, Docker Compose startup, Seller Dashboard, Manual Queue, and Landing Page (`/`) are verified end-to-end.
