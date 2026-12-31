# VarizYar Constitution

Governing engineering principles derived strictly from **VarizYar SRS v1.1** (BuildUp Challenge, Babol Noshirvani University of Technology) and **Landing Page SRS v1.0**.

## Core Principles

### I. Zero Fund Custody & Truthful Positioning (NON-NEGOTIABLE)
VarizYar MUST NEVER hold, settle, or transmit customer money, and MUST NOT claim to replace official Shaparak payment gateways (SRS §1.4, NFR-07). All UI copy, docs, and APIs MUST truthfully represent VarizYar solely as a card-to-card payment matching and confirmation service.

### II. Deterministic & Atomic Financial Correctness (NON-NEGOTIABLE)
- Unique amounts MUST be guaranteed unique per destination card (`UNIQUE(card_id, unique_amount)`) across concurrent requests and multiple stores sharing a card, with a 24-hour cooldown after expiry and confirmation (FR-05, FR-07).
- Auto-confirmation MUST occur ONLY when exactly ONE candidate matches exact unique amount, valid card/account last-4 rule, on-time deposit timestamp (`created_at <= deposit_time <= expires_at`), and SMS arrival within 24 hours after expiry (FR-14, FR-15).
- Zero or multiple candidates MUST NEVER auto-confirm; they MUST route to the Manual Review Queue (FR-16).
- Every deposit MUST link to at most one payment and every payment to at most one deposit, enforced atomically at the database layer (FR-17).

### III. Security, Encryption & Least Exposure (NON-NEGOTIABLE)
- Sensitive values at rest MUST be encrypted (`card_number`, `webhook_secret` via Fernet) or keyed-hashed (`api_key`, `device_token`), and passwords MUST use strong password hashing (`bcrypt`) (NFR-02).
- Full card PANs MUST ONLY be shown to the card owner and the customer of that order, and MUST be masked in all logs (NFR-02).
- Store API keys MUST NEVER be exposed to customer browsers (FR-28).
- Webhooks MUST be signed with HMAC-SHA256 on raw body bytes and verified in constant time (FR-19, FR-29, NFR-02).
- Production deployments MUST reject default secrets and enforce HTTPS for external callbacks (NFR-02).

### IV. End-to-End Idempotency & Stateless Resilience (NON-NEGOTIABLE)
- Duplicate `order_ref` requests while active MUST return the existing payment (or HTTP 409 on base-amount conflict) without creating duplicates (FR-32).
- Duplicate SMS messages MUST be deduplicated without creating duplicate deposits or duplicate webhooks (FR-12, NFR-04).
- Duplicate webhooks MUST have zero side effects in WooCommerce (FR-29, NFR-04).
- Failed webhooks MUST retry up to 5 times (`1, 5, 15, 30, 60` min) safely across stateless API instances (FR-20, NFR-05).

### V. Evidence-Based Verification & Persian RTL Quality
- Tests MUST NEVER be weakened or deleted to pass; no check or acceptance criterion may be claimed as verified unless actually executed on its target runtime (`verification-before-completion`).
- All user-facing interfaces MUST be Persian RTL with thousand-separated tabular numerals, proper LTR bidi isolation for card numbers/API snippets, and WCAG 2.2 AA accessibility (NFR-06).
- Bank simulator endpoints MUST remain strictly restricted to demo accounts (FR-31).

## Governance

- SRS v1.1 supersedes conflicting guidance from third-party skills or templates.
- Every convergence audit and PR MUST verify compliance against Principles I–V; any violation is CRITICAL and blocks release.

**Version**: 1.0.0 | **Ratified**: 2026-12-31 | **Last Amended**: 2026-12-31
