# واریزیار (VarizYar)

سرویس تأیید خودکار پرداخت کارت‌به‌کارت برای فروشگاه‌های آنلاین و ووکامرس — رویداد **BuildUp Challenge** (دانشگاه صنعتی نوشیروانی بابل).

## معماری پروژه (Monorepo)

```text
varizyar/
├── backend/             # هسته API (FastAPI + SQLAlchemy 2 + PostgreSQL + Alembic)
├── frontend/            # داشبورد فروشنده و پنل شبیه‌ساز بانک (Next.js RTL) — فاز ۴
├── woocommerce-plugin/  # پلاگین رسمی ووکامرس (PHP) — فاز ۵
└── docker-compose.yml   # PostgreSQL + Backend + WordPress/WooCommerce دمو
```

## وضعیت فازهای توسعه

- [x] **فاز ۱:** معماری، مدل‌های دیتابیس (SRS §4.2)، امنیت/رمزنگاری/ماسک لاگ، احراز هویت و CRUD فروشنده، کارت (Luhn)، فروشگاه و توکن دستگاه
- [ ] **فاز ۲:** موتور مبلغ یکتا (`AmountReservation`)، پارسر پیامک فارسی و موتور تطبیق + صف بررسی دستی
- [ ] **فاز ۳:** وبهوک با امضای `HMAC-SHA256`، صف تلاش مجدد (Retry) و API شبیه‌ساز بانک
- [ ] **فاز ۴:** داشبورد فروشنده و پنل شبیه‌ساز بانک (فارسی RTL)
- [ ] **فاز ۵:** پلاگین ووکامرس
- [ ] **فاز ۶:** تست سرتاسری (E2E) سناریوی دمو و آماده‌سازی ارائه

## راه‌اندازی سریع

```bash
cp .env.example .env
docker compose up -d db
```

برای اجرای محیط دمو همراه با وردپرس و ووکامرس:
```bash
docker compose --profile demo up -d
```
