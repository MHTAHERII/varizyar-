# واریزیار (VarizYar)

سرویس تأیید خودکار پرداخت کارت‌به‌کارت برای فروشگاه‌های آنلاین و ووکامرس — رویداد **BuildUp Challenge** (دانشگاه صنعتی نوشیروانی بابل).

## معماری پروژه (Monorepo)

```text
varizyar/
├── backend/             # هسته API (FastAPI + SQLAlchemy 2 + PostgreSQL + Alembic)
├── frontend/            # داشبورد فروشنده و پنل شبیه‌ساز بانک (Next.js 15 RTL + Tailwind)
├── woocommerce-plugin/  # پلاگین رسمی ووکامرس (PHP 8+، HPOS، Checkout Blocks، HMAC)
├── docs/                # دیاگرام معماری تعاملی برای داوران (architecture.html)
├── scripts/             # اسکریپت اجرای یک‌کلیک دمو (start-demo.ps1)
├── DEMO_GUIDE.md        # راهنمای ۳ دقیقه‌ای ارائه و چک‌لیست معیارهای پذیرش MVP
└── docker-compose.yml   # PostgreSQL + Backend + Frontend + WordPress/WooCommerce دمو
```

## وضعیت فازهای توسعه

- [x] **فاز ۱:** معماری، مدل‌های دیتابیس (SRS §4.2)، امنیت/رمزنگاری/ماسک لاگ، احراز هویت و CRUD فروشنده، کارت (Luhn)، فروشگاه و توکن دستگاه
- [x] **فاز ۲:** موتور مبلغ یکتا (`AmountReservation`)، پارسر پیامک فارسی (۸ بانک / ۱۰ قالب + تاریخ شمسی) و موتور تطبیق + صف بررسی دستی
- [x] **فاز ۳:** وبهوک با امضای `HMAC-SHA256`، صف تلاش مجدد ۵ مرحله‌ای (`1/5/15/30/60` دقیقه)، API شبیه‌ساز بانک دمو و اسکریپت Seed
- [x] **فاز ۴:** داشبورد فارسی راست‌چین فروشنده و پنل شبیه‌ساز بانک (Next.js + TypeScript + Tailwind)
- [x] **فاز ۵:** پلاگین ووکامرس `varizyar-woocommerce` (HPOS + Checkout Blocks + تبدیل ریال به تومان `ceil` + Polling امن + وبهوک HMAC)
- [x] **فاز ۶:** تست سرتاسری زنده در مرورگر، دیاگرام معماری تعاملی و راهنمای ارائه روز رویداد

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

جزئیات کامل سناریوی ارائه در [DEMO_GUIDE.md](./DEMO_GUIDE.md) قرار دارد.
