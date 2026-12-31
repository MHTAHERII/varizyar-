"use client";

import { Check, Clock3, Code2, CreditCard, ShoppingBag } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { CardArt } from "@/components/CardArt";
import { CopyButton } from "@/components/CopyButton";
import { formatNumberFa } from "@/lib/format";

const createPayment = `POST /api/v1/payments
X-API-Key: <store_api_key>
Content-Type: application/json

{"order_ref":"WC-1042","amount":500000}

HTTP/1.1 201 Created
{
  "id": "6f3a5e8a-b760-4d4e-9f22-f4c43d349d1d",
  "store_id": "4baa8f5e-82d0-4b13-9598-b33d58635505",
  "order_ref": "WC-1042",
  "base_amount": 500000,
  "unique_amount": 500137,
  "unique_amount_rial": 5001370,
  "card_number": "6037991122334455",
  "holder_name": "فروشنده نمونه",
  "bank": "ملی",
  "status": "pending",
  "created_at": "2026-12-31T12:00:00Z",
  "expires_at": "2026-12-31T12:30:00Z",
  "confirmed_at": null
}`;

const integrationTabs = [
  { Icon: ShoppingBag, label: "پلاگین ووکامرس" },
  { Icon: Code2, label: "REST API" },
];

const webhook = `Content-Type: application/json; charset=utf-8
X-VarizYar-Event: payment.confirmed
X-VarizYar-Delivery-Id: <delivery_uuid>
X-VarizYar-Timestamp: <unix_seconds>
X-VarizYar-Signature: <hex_hmac_sha256>

{
  "event": "payment.confirmed",
  "payment_id": "6f3a5e8a-b760-4d4e-9f22-f4c43d349d1d",
  "order_ref": "WC-1042",
  "base_amount": 500000,
  "amount": 500137,
  "confirmed_at": "2026-12-31T12:04:30Z"
}`;

function CheckoutPreview() {
  const [seconds, setSeconds] = useState(1800);
  useEffect(() => {
    const expiresAt = Date.now() + 1800_000;
    const timer = window.setInterval(() => {
      const remaining = Math.max(0, Math.ceil((expiresAt - Date.now()) / 1000));
      setSeconds(remaining);
      if (remaining === 0) window.clearInterval(timer);
    }, 1000);
    return () => window.clearInterval(timer);
  }, []);
  const countdown = [Math.floor(seconds / 60), seconds % 60]
    .map((part) => formatNumberFa(part).padStart(2, "۰")).join(":");

  return (
    <div className="min-w-0 rounded-2xl border border-brand-100 bg-white p-4 shadow-elevated sm:p-5">
      <div className="flex items-center gap-2 border-b border-slate-100 pb-3 text-sm font-bold">
        <CreditCard className="size-5 shrink-0 text-brand-700" aria-hidden="true" />
        کارت‌به‌کارت خودکار (واریزیار)
      </div>
      <p className="my-3 text-sm text-slate-600">مبلغ دقیق زیر را به کارت نمونه واریز کنید.</p>
      <div className="divide-y divide-brand-100 rounded-xl bg-brand-50 px-3 text-brand-900">
        {[
          ["مبلغ به تومان", "۵۰۰٬۱۳۷", "500137"],
          ["مبلغ به ریال", "۵٬۰۰۱٬۳۷۰", "5001370"],
          ["کارت مقصد نمونه", "****۴۴۵۵", "6037991122334455"],
        ].map(([label, amount, value]) => (
          <div key={label} className="flex min-h-14 flex-wrap items-center justify-between gap-x-2 py-1.5">
            <span className="text-xs">{label}</span>
            <bdi dir="ltr" className="landing-ltr text-sm font-extrabold">{amount}</bdi>
            <CopyButton label={`کپی ${label}`} value={value} compact />
          </div>
        ))}
      </div>
      <div className="mt-3 flex items-center gap-2 text-xs font-bold text-slate-600">
        <Clock3 className="size-4" aria-hidden="true" /> مهلت پرداخت نمونه
        <span dir="ltr" role="timer" className="landing-ltr text-brand-800">{countdown}</span>
      </div>
    </div>
  );
}

export function Integrations() {
  const [tab, setTab] = useState(0);
  const tabs = useRef<(HTMLButtonElement | null)[]>([]);

  return (
    <div className="integration-card feature-banks rounded-3xl border border-brand-200 p-3 shadow-card sm:p-6">
      <div role="tablist" aria-label="روش اتصال فروشگاه" className="inline-grid w-full grid-cols-2 gap-1 rounded-xl border border-slate-200 bg-white p-1 sm:w-auto">
        {integrationTabs.map(({ Icon, label }, index) => (
            <button
              key={index}
              id={`integration-tab-${index}`}
              ref={(element) => { tabs.current[index] = element; }}
              type="button"
              role="tab"
              aria-selected={tab === index}
              aria-controls={`integration-panel-${index}`}
              tabIndex={tab === index ? 0 : -1}
              onClick={() => setTab(index)}
              onKeyDown={(event) => {
                if (!["ArrowLeft", "ArrowRight", "Home", "End"].includes(event.key)) return;
                event.preventDefault();
                const next = event.key === "Home" ? 0 : event.key === "End" ? 1 : 1 - index;
                setTab(next);
                tabs.current[next]?.focus();
              }}
              className={`flex min-h-11 items-center justify-center gap-1.5 rounded-lg px-2 text-xs font-bold sm:px-4 sm:text-sm ${tab === index ? "bg-brand-700 text-white" : "text-slate-700 hover:bg-brand-50"}`}
            >
              <Icon className="size-4 shrink-0" aria-hidden="true" />
              {index === 0 ? label : <bdi dir="ltr" className="landing-ltr">{label}</bdi>}
            </button>
        ))}
      </div>
      <div id="integration-panel-0" role="tabpanel" aria-labelledby="integration-tab-0" hidden={tab !== 0}>
        <div className="mt-5 grid items-center gap-6 md:grid-cols-2 lg:gap-12">
          <div className="px-1 sm:p-2">
            <CardArt icon={ShoppingBag} badge={Check} />
            <h3 className="text-xl font-extrabold sm:text-2xl">پلاگین رسمی ووکامرس</h3>
            <ul className="mt-4 space-y-3 text-sm leading-7 text-slate-700">
              <li className="flex items-start gap-2"><Check className="mt-1 size-4 shrink-0 text-brand-700" aria-hidden="true" /><span>سازگار با <bdi dir="ltr" className="landing-ltr">HPOS</bdi> و <bdi dir="ltr" className="landing-ltr">Checkout Blocks</bdi></span></li>
              <li className="flex items-start gap-2"><Check className="mt-1 size-4 shrink-0 text-brand-700" aria-hidden="true" />تبدیل خودکار ریال به تومان، با گرد کردن رو به بالا</li>
              <li className="flex items-start gap-2"><Check className="mt-1 size-4 shrink-0 text-brand-700" aria-hidden="true" />استعلام وضعیت پرداخت از سرور فروشگاه</li>
              <li className="flex items-start gap-2"><Check className="mt-1 size-4 shrink-0 text-brand-700" aria-hidden="true" />وبهوک تکرارپذیر با اعمال تأیید فقط یک‌بار</li>
            </ul>
          </div>
          {tab === 0 && <CheckoutPreview />}
        </div>
      </div>
      <div id="integration-panel-1" role="tabpanel" aria-labelledby="integration-tab-1" hidden={tab !== 1}>
        <h3 className="mt-5 text-xl font-extrabold"><bdi dir="ltr" className="landing-ltr">REST API</bdi> برای هر فروشگاه</h3>
        <p className="mb-4 mt-2 text-sm leading-7 text-slate-600">درخواست ساخت پرداخت را از سرور فروشگاه بفرستید و نتیجه را با وبهوک امضاشده دریافت کنید. مقادیر نمونه‌اند.</p>
        <div className="grid gap-3 md:grid-cols-2">
          {[[ "POST /api/v1/payments", createPayment, "کپی نمونه درخواست" ], [ "payment.confirmed", webhook, "کپی نمونه وبهوک" ]].map(([title, code, label]) => (
            <div key={title} className="min-w-0 rounded-2xl bg-slate-900 p-3 text-white shadow-elevated sm:p-4">
              <div className="mb-3 flex flex-wrap items-center justify-between gap-2 border-b border-slate-700 pb-2">
                <div className="flex flex-wrap items-center gap-2">
                  <Code2 aria-hidden="true" className="size-8 rounded-lg bg-emerald-200 p-1.5 text-brand-900" />
                  <code dir="ltr" className="landing-ltr text-xs text-emerald-200">{title}</code>
                </div>
                <CopyButton label={label} value={code} compact />
              </div>
              <pre dir="ltr" className="whitespace-pre-wrap break-words text-left"><code dir="ltr" className="landing-ltr font-mono text-xs leading-6 text-slate-100">{code}</code></pre>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
