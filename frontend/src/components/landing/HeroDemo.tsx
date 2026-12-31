"use client";

import { Check, ChevronLeft, CircleDollarSign, Clock3, Inbox, MessageSquare, Play, RotateCcw, Webhook } from "lucide-react";
import { useEffect, useState } from "react";

export function HeroDemo() {
  const [mode, setMode] = useState<"exact" | "wrong">("exact");
  const [stage, setStage] = useState<"ready" | "sending" | "received" | "done">("ready");
  const isWrong = mode === "wrong";
  const isRunning = stage === "sending" || stage === "received";
  const smsReceived = stage === "received" || stage === "done";

  useEffect(() => {
    if (!isRunning) return;
    const timer = window.setTimeout(
      () => setStage(stage === "sending" ? "received" : "done"),
      stage === "sending" ? 350 : 700,
    );
    return () => window.clearTimeout(timer);
  }, [isRunning, stage]);

  function simulate(nextMode: typeof mode) {
    setMode(nextMode);
    setStage(window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "done" : "sending");
  }

  return (
    <section id="live-demo" className="landing-demo scroll-mt-24" aria-labelledby="demo-heading" tabIndex={-1}>
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-white/15 px-4 py-4 sm:px-6">
        <div className="flex items-center gap-2.5">
          <span className="grid size-9 place-items-center rounded-lg bg-emerald-300/15 text-emerald-200">
            <CircleDollarSign className="size-5" aria-hidden="true" />
          </span>
          <div>
            <h2 id="demo-heading" className="text-sm font-bold text-white">شبیه‌ساز تأیید پرداخت</h2>
            <p className="text-xs text-slate-300">از سفارش تا پیامک بانکی</p>
          </div>
        </div>
        <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-300/30 bg-emerald-300/10 px-2.5 py-1 text-[11px] font-bold text-emerald-200">
          <span className="size-1.5 rounded-full bg-emerald-300" /> دموی تعاملی
        </span>
      </div>

      <div className="space-y-3 p-4 sm:p-6">
        <div className="rounded-2xl bg-white p-3.5 text-slate-900 sm:p-4">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
            <div className="flex items-center gap-2 text-xs font-bold">
              سفارش ووکامرس <bdi dir="ltr" className="landing-ltr font-mono text-slate-600">#WC-1042</bdi>
            </div>
            <span className={`inline-flex items-center gap-1 rounded-full px-2 py-1 text-[11px] font-bold ${stage === "done" && !isWrong ? "bg-brand-50 text-brand-800" : "bg-amber-50 text-amber-900"}`}>
              {stage === "done" && !isWrong ? <><Check className="size-3" aria-hidden="true" /> تأییدشده <bdi dir="ltr" className="landing-ltr">Processing</bdi></> : <><Clock3 className="size-3" aria-hidden="true" /> در انتظار</>}
            </span>
          </div>
          <div className="mt-3 grid grid-cols-[1fr_auto_1fr] items-center gap-2 text-xs sm:gap-4">
            <div className="text-slate-600">مبلغ پایه <strong className="mt-1 block text-sm text-slate-900 sm:text-base">۵۰۰٬۰۰۰ تومان</strong></div>
            <ChevronLeft className="size-4 text-slate-500" aria-hidden="true" />
            <div className="rounded-xl bg-brand-50 px-2.5 py-2 text-brand-800">مبلغ یکتای سفارش <strong className="mt-1 block text-sm sm:text-base">۵۰۰٬۱۳۷ تومان</strong></div>
          </div>
        </div>

        <div className="grid gap-2.5 sm:grid-cols-2" aria-live="polite" aria-atomic="true">
          <div className="rounded-xl border border-white/15 bg-white/5 p-3 text-xs leading-5 text-slate-200">
            <span className="mb-1.5 flex items-center gap-2 font-bold text-white">
              <MessageSquare className="size-4 text-emerald-200" aria-hidden="true" /> پیامک بانک ملی
            </span>
            {smsReceived ? (
              <span className="demo-enter">واریز {isWrong ? "۵٬۰۰۰٬۰۰۰" : "۵٬۰۰۱٬۳۷۰"} ریال به کارت <bdi dir="ltr" className="landing-ltr">۶۰۳۷****۴۴۵۵</bdi></span>
            ) : stage === "sending" ? "در حال دریافت پیامک…" : "در انتظار پیامک واریز"}
          </div>
          <div className="rounded-xl border border-white/15 bg-white/5 p-3 text-xs leading-5 text-slate-200">
            <span className="mb-1.5 flex items-center gap-2 font-bold text-white">
              {stage === "done" && isWrong ? <Inbox className="size-4 text-amber-200" aria-hidden="true" /> : <Webhook className="size-4 text-emerald-200" aria-hidden="true" />} موتور تطبیق
            </span>
            {stage === "done" ? (
              <span className="demo-enter">
                {isWrong ? <strong className="text-amber-200">ارسال به صف بررسی دستی</strong> : <>تطبیق قطعی و ارسال وبهوک <bdi dir="ltr" className="landing-ltr">HMAC-SHA256</bdi></>}
              </span>
            ) : stage === "received" ? "در حال تطبیق مبلغ یکتا…" : "در انتظار تطبیق مبلغ یکتا"}
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2 pt-1">
          <button type="button" disabled={isRunning} onClick={() => simulate("exact")} className="btn-primary flex-1 border border-emerald-300/25">
            {stage === "done" && !isWrong ? <><RotateCcw className="size-4" aria-hidden="true" /> شبیه‌سازی مجدد</> : <><Play className="size-4 shrink-0" aria-hidden="true" /> شبیه‌سازی واریز ۵۰۰٬۱۳۷ تومان</>}
          </button>
          <button type="button" disabled={isRunning} onClick={() => simulate("wrong")} className="btn-secondary flex-1">
            تست مبلغ اشتباه (۵۰۰٬۰۰۰ تومان)
          </button>
        </div>
        <p className="text-center text-[11px] text-slate-300">مبالغ و پیامک‌ها نمونه‌اند و تراکنشی انجام نمی‌شود.</p>
      </div>
    </section>
  );
}
