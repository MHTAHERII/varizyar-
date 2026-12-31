# واریزیار (VarizYar)

سرویس تأیید خودکار پرداخت کارت‌به‌کارت برای فروشگاه‌های آنلاین و ووکامرس — رویداد **BuildUp Challenge** (دانشگاه صنعتی نوشیروانی بابل).

## معماری پروژه (Monorepo)

```text
varizyar/
├── backend/             # هسته API (FastAPI + SQLAlchemy 2 + PostgreSQL + Alembic)
├── frontend/            # لندینگ پیج عمومی (/)، داشبورد فروشنده (/dashboard) و شبیه‌ساز بانک (Next.js 15 RTL)
├── woocommerce-plugin/  # پلاگین رسمی ووکامرس (PHP 8+، HPOS، Checkout Blocks، HMAC + Replay Guard)
├── specs/ & .specify/   # ساختار Spec-Driven Development (GitHub Spec Kit) و لیست تسک‌های Convergence
├── docs/                # دیاگرام معماری تعاملی (architecture.html)، SRS لندینگ و اسکرین‌شات‌های E2E
├── scripts/             # start-demo.ps1، تست Playwright E2E و بسته‌بندی ZIP پلاگین ووکامرس
├── DEMO_GUIDE.md        # راهنمای ۳ دقیقه‌ای ارائه و چک‌لیست واقعی معیارهای پذیرش MVP
└── docker-compose.yml   # PostgreSQL + Backend + Frontend + WordPress/WooCommerce دمو
```

## قابلیت‌های کلیدی پیاده‌سازی‌شده

- **بک‌اند و هسته تطبیق:** ثبت‌نام/ورود فروشنده، اعتبارسنجی Luhn کارت، رمزنگاری Fernet و هش کلیدها، تخصیص مبلغ یکتا با قید دیتابیس `UNIQUE(card_id, unique_amount)` و خنک‌سازی ۲۴ ساعته، پارسر ۸ بانک ایرانی + تقویم شمسی، تطبیق اتمی ۱به‌۱ و پیامک دیررسیده، صف بررسی دستی، وب‌هوک `HMAC-SHA256` با ۵ تلاش مجدد خودکار، گارد SSRF تولید و Rate Limit.
- **فرانت‌اند فارسی راست‌چین:** لندینگ‌پیج عمومی (`/`) با لوگوی سه‌بعدی و ویجت شبیه‌ساز تعاملی Hero، داشبورد پرداخت‌ها و آمار امروز (`/dashboard`)، صف بررسی دستی (`/deposits`)، مدیریت کارت/فروشگاه/بازتولید توکن دستگاه (`/settings`) و شبیه‌ساز بانک دمو (`/simulator`).
- **پلاگین ووکامرس (`varizyar-woocommerce`):** سازگار با HPOS و Checkout Blocks، تبدیل ریال به تومان (`ceil`)، باکس پرداخت با کپی و شمارش معکوس، استعلام امن سمت سرور با Nonce بدون ارسال API Key به مرورگر، وب‌هوک Idempotent با محافظت Replay و پشتیبانی از پیامک دیررسیده پس از تمدید سفارش.

## راه‌اندازی سریع

برای اجرای یک‌کلیک محلی روی ویندوز:
```powershell
.\scripts\start-demo.ps1
```

یا با Docker Compose (شامل PostgreSQL، بک‌اند، فرانت‌اند و وردپرس + ووکامرس):
```bash
cp .env.example .env
docker compose --profile demo up -d --build
```

ساخت بسته ZIP آماده نصب پلاگین ووکامرس (بدون فایل‌های تست):
```powershell
.\scripts\package-woocommerce-plugin.ps1
```

جزئیات کامل سناریوی ارائه در [DEMO_GUIDE.md](./DEMO_GUIDE.md) قرار دارد.
