"use client";

import { Plus } from "lucide-react";
import { useState } from "react";

const questions = [
  ["آیا واریزیار جایگزین درگاه پرداخت رسمی شاپرک است؟", "خیر. واریزیار ابزار تطبیق پرداخت کارت‌به‌کارت است. خریدار مستقیم به کارت فروشنده واریز می‌کند و واریزیار نتیجه تطبیق را به فروشگاه اطلاع می‌دهد."],
  ["اگر گوشی فروشنده خاموش باشد یا پیامک دیر برسد چه می‌شود؟", "اگر واریز در مهلت سفارش انجام شده و زمان آن قابل تشخیص باشد، پیامک تا ۲۴ ساعت پس از انقضا قابل تطبیق است."],
  ["اگر مشتری مبلغ را بدون رقم یکتا واریز کند چه اتفاقی می‌افتد؟", "واریز به صف بررسی دستی می‌رود. فروشنده پس از بررسی می‌تواند آن را به یک سفارش تخصیص دهد یا رد کند."],
  ["آیا فروشگاه ووکامرسی با واحد پول ریال پشتیبانی می‌شود؟", "بله. پلاگین مبلغ ریالی سفارش را به تومان تبدیل می‌کند و در صورت نیاز عدد را رو به بالا گرد می‌کند. مبلغ دقیق پرداخت در هر دو واحد نمایش داده می‌شود."],
  ["اگر دو مشتری همزمان محصول هم‌قیمت بخرند، تداخل پیش نمی‌آید؟", "برای هر کارت مقصد، قید دیتابیس مانع تخصیص مبلغ یکتای یکسان به دو سفارش همزمان می‌شود. مبلغ پس از انقضا هم تا ۲۴ ساعت رزرو می‌ماند."],
  ["آیا می‌توانم چند فروشگاه را به یک شماره کارت وصل کنم؟", "بله. چند فروشگاه می‌توانند به یک کارت مقصد متصل باشند. یکتایی مبلغ در سطح همان کارت و در میان تمام فروشگاه‌های متصل رعایت می‌شود."],
];

export function Faq() {
  const [open, setOpen] = useState<number | null>(null);
  return (
    <div className="grid gap-3">
      {questions.map(([question, answer], index) => (
        <div key={question} className={`rounded-2xl border px-3 shadow-card sm:px-5 ${open === index ? "border-brand-200 bg-brand-50" : "border-slate-200 bg-white"}`}>
          <h3>
            <button
              type="button"
              id={`faq-button-${index}`}
              aria-expanded={open === index}
              aria-controls={`faq-answer-${index}`}
              onClick={() => setOpen(open === index ? null : index)}
              className="flex min-h-14 w-full items-center justify-between gap-3 rounded-lg py-3 text-start text-sm font-bold leading-7 hover:text-brand-800"
            >
              {question}
              <Plus className={`size-8 shrink-0 rounded-xl border border-brand-200 bg-brand-50 p-1.5 text-brand-800 shadow-sm transition-transform ${open === index ? "rotate-45" : ""}`} aria-hidden="true" />
            </button>
          </h3>
          <div id={`faq-answer-${index}`} role="region" aria-labelledby={`faq-button-${index}`} hidden={open !== index} className="pb-4 text-sm leading-8 text-slate-600">{answer}</div>
        </div>
      ))}
    </div>
  );
}
