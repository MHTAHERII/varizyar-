# Implementation Plan: VarizYar MVP & Landing Page

**Branch**: `001-varizyar-mvp` | **Date**: 2026-12-31 | **Spec**: `specs/001-varizyar-mvp/spec.md`

## Summary

Monorepo delivering VarizYar's automatic card-to-card payment verification backend (FastAPI + SQLAlchemy 2 + PostgreSQL + Alembic), Persian RTL Landing Page & Seller Dashboard (Next.js 15 + TypeScript + Tailwind CSS), official WooCommerce payment gateway plugin (PHP 8+ with HPOS and Checkout Blocks), Playwright E2E suite, and code-evidenced interactive architecture diagram (`docs/architecture.html`).

## Technical Context

- **Backend**: Python 3.11+ / FastAPI / SQLAlchemy 2 / Alembic / PostgreSQL 16 (SQLite for fast isolated unit/E2E runs)
- **Frontend**: Next.js 15.5 (App Router, standalone output) / React / TypeScript / Tailwind CSS / Vazirmatn RTL
- **WooCommerce Plugin**: PHP 8.2+ / WooCommerce HPOS + Checkout Blocks (`woocommerce-plugin/varizyar-woocommerce/`)
- **Testing**: `pytest` + `ruff` (backend), `tsc --noEmit` + `next build` + Playwright `webapp-testing` (frontend/E2E), `php -l` + `tests/run_tests.php` (plugin), Docker Compose smoke test (Postgres + WordPress)
- **Deployment**: `docker-compose.yml` (`db`, `backend`, `frontend`, plus `demo` profile for `wp-db` + `wordpress`)

## Project Structure

```text
varizyar/
├── backend/
│   ├── alembic/versions/20261231_0001_initial_schema.py
│   ├── app/
│   │   ├── api/v1/          # auth, cards, stores, device_tokens, payments, sms, deposits, simulator
│   │   ├── core/            # config, security, validators, logging
│   │   ├── db/              # base (UTCDateTime), session
│   │   ├── models/          # seller, card, store, device_token, payment, amount_reservation, deposit, webhook_delivery
│   │   ├── schemas/         # Pydantic v2 contracts
│   │   └── services/        # payment_service, sms_parser, matching_service, webhook_service, bank_simulator
│   ├── tests/               # 84 pytest unit/integration/concurrency/contract tests
│   └── Dockerfile
├── frontend/
│   ├── src/app/             # / (landing), /dashboard, /deposits, /settings, /simulator, /login, /register
│   ├── src/components/      # DashboardShell, AuthProvider, Modal, CopyButton, landing/*
│   └── Dockerfile
├── woocommerce-plugin/varizyar-woocommerce/
│   ├── includes/            # gateway, api-client, currency, signature, webhook-processor, blocks-support
│   ├── assets/              # checkout CSS, payment polling JS, blocks JS
│   └── tests/run_tests.php
├── scripts/                 # start-demo.ps1, e2e_prepare_phase4.py, e2e_webhook_server.py, e2e_demo_playwright.py
├── docs/                    # architecture.html, LANDING_PAGE_SRS.md, screenshots/*
├── DEMO_GUIDE.md
└── docker-compose.yml
```

## Constitution Check

All five Constitution principles (Zero Custody, Deterministic Atomic Matching, Security/Encryption/Least Exposure, Idempotency/Stateless Resilience, Evidence-Based Verification & RTL Quality) apply as hard gates during `/speckit-converge`.
