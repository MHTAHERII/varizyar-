"use client";

import { BankLogo } from "@/components/BankLogo";
import { ButtonSpinner } from "@/components/Loading";
import { Banknote, Check, Coins, ReceiptText, Sparkle, Clock3, Inbox, Play, RotateCcw, Webhook } from "lucide-react";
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
            <Banknote className="size-5" aria-hidden="true" />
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
        <div className="payment-ticket">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-1.5 text-xs font-bold">
              <ReceiptText className="size-4" aria-hidden="true" />
              سفارش ووکامرس <bdi dir="ltr" className="landing-ltr font-mono">#WC-1042</bdi>
            </div>
            <span className={`inline-flex items-center gap-1 rounded-full px-2 py-1 text-[11px] font-bold ${stage === "done" && !isWrong ? "bg-brand-800 text-white" : "bg-amber-100 text-amber-950"}`}>
              {stage === "done" && !isWrong ? (
                <><Check className="size-3" aria-hidden="true" /> تأییدشده <bdi dir="ltr" className="landing-ltr">Processing</bdi></>
              ) : (
                <><Clock3 className="size-3" aria-hidden="true" /> در انتظار</>
              )}
            </span>
          </div>
          <div className="my-4 flex items-center justify-between gap-2">
            <div>
              <p className="text-xs font-medium text-brand-800">مبلغ یکتای سفارش</p>
              <p className="mt-1 flex items-baseline gap-2 font-bold">
                <strong className="text-3xl font-extrabold sm:text-4xl">۵۰۰٬۱۳۷</strong>
                <span className="text-sm">تومان</span>
              </p>
            </div>
            <div className="ticket-coins" aria-hidden="true">
              <span className="ticket-coin"><Coins /></span>
              <Sparkle className="absolute -right-1 top-1 size-4 fill-current text-brand-700" />
              <Sparkle className="absolute -left-1 bottom-2 size-3 fill-current text-brand-700" />
            </div>
          </div>
          <div className="ticket-stub flex flex-wrap items-center justify-between gap-1 text-xs">
            <span>مبلغ پایه <strong>۵۰۰٬۰۰۰ تومان</strong></span>
            <span className="flex items-center gap-1 font-bold text-brand-800">
              <bdi className="inline-block" dir="ltr">+۱۳۷</bdi> تومان برای تطبیق
            </span>
          </div>
        </div>

        <div className="grid gap-2.5 sm:grid-cols-2" aria-live="polite" aria-atomic="true">
          <div className="rounded-xl border border-white/15 bg-white/5 p-3 text-xs leading-5 text-slate-200">
            <span className="mb-1.5 flex items-center gap-2 font-bold text-white">
              <span className="rounded-md bg-white p-0.5"><BankLogo bank="ملی" size={18} /></span> پیامک بانک ملی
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
          <button
            type="button"
            disabled={isRunning}
            aria-busy={isRunning && !isWrong}
            onClick={() => simulate("exact")}
            className="btn-primary flex-1 border border-emerald-300/25"
          >
            {isRunning && !isWrong ? (
              <><ButtonSpinner /> در حال شبیه‌سازی…</>
            ) : stage === "done" && !isWrong ? (
              <><RotateCcw className="size-4" aria-hidden="true" /> شبیه‌سازی مجدد</>
            ) : (
              <><Play className="size-4 shrink-0" aria-hidden="true" /> شبیه‌سازی واریز ۵۰۰٬۱۳۷ تومان</>
            )}
          </button>
          <button
            type="button"
            disabled={isRunning}
            aria-busy={isRunning && isWrong}
            onClick={() => simulate("wrong")}
            className="btn-secondary flex-1"
          >
            {isRunning && isWrong ? (
              <><ButtonSpinner /> در حال بررسی…</>
            ) : (
              "تست مبلغ اشتباه (۵۰۰٬۰۰۰ تومان)"
            )}
          </button>
        </div>
        <p className="text-center text-[11px] text-slate-300">مبالغ و پیامک‌ها نمونه‌اند و تراکنشی انجام نمی‌شود.</p>
      </div>
    </section>
  );
}
