"use client";

import { ButtonSpinner, PanelSkeleton } from "@/components/Loading";
import { BankLogo } from "@/components/BankLogo";
import { CardSelect } from "@/components/CardSelect";
import {
  AlertCircle,
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  FlaskConical,
  Send,
  ShieldAlert,
  Smartphone,
  Play,
  MessageSquare,
} from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { useAuth } from "@/components/AuthProvider";
import { BankSmsText } from "@/components/BankSmsText";
import { CardArt } from "@/components/CardArt";
import { DashboardShell } from "@/components/DashboardShell";
import { StatusBadge } from "@/components/StatusBadge";
import { useToast } from "@/components/ToastProvider";
import { api } from "@/lib/api";
import { formatNumberFa, formatRial, formatToman, toAsciiDigits } from "@/lib/format";
import type {
  CardSummary,
  SellerPayment,
  SimulatedBank,
  SimulationScenario,
  SimulatorSendResult,
} from "@/lib/types";

export default function SimulatorPage() {
  const { seller } = useAuth();
  const toast = useToast();
  const [banks, setBanks] = useState<SimulatedBank[]>([]);
  const [cards, setCards] = useState<CardSummary[]>([]);
  const [openPayments, setOpenPayments] = useState<SellerPayment[]>([]);

  const [bankCode, setBankCode] = useState("melli");
  const [scenario, setScenario] = useState<SimulationScenario>("deposit");
  const [amountInput, setAmountInput] = useState("500137");
  const [cardId, setCardId] = useState<string>("");
  const [omitYear, setOmitYear] = useState(false);
  const [omitSeconds, setOmitSeconds] = useState(false);
  const [includeLast4, setIncludeLast4] = useState(true);

  const [previewText, setPreviewText] = useState("");
  const [previewSender, setPreviewSender] = useState("BMI");
  const [customTextEnabled, setCustomTextEnabled] = useState(false);
  const [customText, setCustomText] = useState("");

  const [initializing, setInitializing] = useState(true);
  const [sending, setSending] = useState(false);
  const [lastResult, setLastResult] = useState<{
    result: SimulatorSendResult;
    latencyMs: number;
  } | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadBootstrap = useCallback(async () => {
    if (!seller?.is_demo) return;
    setError(null);
    try {
      const [bankList, cardList, pending, expired] = await Promise.all([
        api.listSimulatedBanks(),
        api.listCards(),
        api.listPayments({ status: "pending" }),
        api.listPayments({ status: "expired" }),
      ]);
      setBanks(bankList);
      setCards(cardList);
      setOpenPayments([...pending, ...expired].filter((p) => !p.deposit_id).slice(0, 6));
      setCardId((current) => current || cardList[0]?.id || "");
    } catch (err) {
      setError(toast.showError(err, "خطا در بارگذاری پنل شبیه‌ساز"));
    } finally {
      setInitializing(false);
    }
  }, [seller?.is_demo, toast]);

  useEffect(() => {
    if (seller?.is_demo) void loadBootstrap();
  }, [loadBootstrap, seller?.is_demo]);

  const parsedAmount = Number(toAsciiDigits(amountInput).replace(/[^\d]/g, "")) || 0;

  useEffect(() => {
    if (!seller?.is_demo || parsedAmount < 1) return;
    let cancelled = false;
    const timer = window.setTimeout(async () => {
      try {
        const preview = await api.previewSimulatedSms({
          bank_code: bankCode,
          amount: parsedAmount,
          card_id: cardId || null,
          scenario,
          omit_year: omitYear,
          omit_seconds: omitSeconds,
          include_last4: includeLast4,
        });
        if (!cancelled) {
          setPreviewText(preview.raw_text);
          setPreviewSender(preview.sender);
          if (!customTextEnabled) {
            setCustomText(preview.raw_text);
          }
        }
      } catch {
        // Ignore transient preview errors while typing
      }
    }, 180);

    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [
    seller?.is_demo,
    bankCode,
    parsedAmount,
    cardId,
    scenario,
    omitYear,
    omitSeconds,
    includeLast4,
    customTextEnabled,
  ]);

  function fillFromPayment(payment: SellerPayment, useWrongAmount: boolean) {
    setScenario("deposit");
    setCardId(payment.card_id);
    setCustomTextEnabled(false);
    setIncludeLast4(true);
    setAmountInput(String(useWrongAmount ? payment.base_amount : payment.unique_amount));
    setError(null);
  }

  async function handleSend() {
    if (parsedAmount < 1) {
      setError(toast.showError("مبلغ باید عددی مثبت (به تومان) باشد"));
      return;
    }
    setSending(true);
    setError(null);
    const t0 = performance.now();
    try {
      const result = await api.sendSimulatedSms({
        bank_code: bankCode,
        amount: parsedAmount,
        card_id: cardId || null,
        scenario,
        omit_year: omitYear,
        omit_seconds: omitSeconds,
        include_last4: includeLast4,
        custom_text: customTextEnabled ? customText : null,
      });
      const latencyMs = Math.round(performance.now() - t0);
      setLastResult({ result, latencyMs });
      if (result.ingest_result.matched_payment_id) {
        toast.showSuccess("پیامک بانکی تطبیق داده شد و پرداخت تأیید گردید.");
      } else if (result.ingest_result.deposit.status === "unmatched") {
        toast.showWarning("سفارشی خودکار تأیید نشد — پیامک به صف بررسی دستی رفت.");
      }
      await loadBootstrap();
    } catch (err) {
      setError(toast.showError(err, "ارسال پیامک شبیه‌سازی‌شده ناموفق بود"));
    } finally {
      setSending(false);
    }
  }

  if (seller && !seller.is_demo) {
    return (
      <DashboardShell>
        <div className="card-surface mx-auto max-w-xl p-8 text-center">
          <ShieldAlert className="mx-auto h-11 w-11 text-amber-600" aria-hidden="true" />
          <h1 className="mt-4 text-xl font-extrabold text-slate-900">
            شبیه‌ساز بانک فقط برای حساب دمو فعال است
          </h1>
          <p className="mt-2 text-sm text-slate-600">
            مطابق سند نیازمندی‌ها (FR-31)، پنل شبیه‌ساز پیامک بانکی برای حفظ امنیت در حساب‌های
            عادی غیرفعال است. برای تست دمو، با حساب دمو وارد شوید.
          </p>
        </div>
      </DashboardShell>
    );
  }

  if (initializing) {
    return <DashboardShell><PanelSkeleton section="simulator" /></DashboardShell>;
  }

  const scenarios: { key: SimulationScenario; label: string }[] = [
    { key: "deposit", label: "واریز بانکی" },
    { key: "withdrawal", label: "برداشت (نادیده)" },
    { key: "otp", label: "رمز پویا (نادیده)" },
    { key: "promotional", label: "تبلیغاتی (نادیده)" },
  ];

  return (
    <DashboardShell>
      <div className="mb-6 flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-2xl font-extrabold text-slate-900">شبیه‌ساز پیامک بانکی</h1>
            <span className="rounded-lg bg-brand-100 px-2.5 py-0.5 text-xs font-bold text-brand-800">
              حساب دمو
            </span>
          </div>
          <p className="mt-1 text-sm text-slate-500">
            تولید پیامک واقع‌نمای بانک‌های ایرانی و ارسال مستقیم به اندپوینت واقعی{" "}
            <code className="inline-block rounded bg-slate-200/70 px-1.5 py-0.5 text-xs text-slate-700" dir="ltr">
              POST /api/v1/sms/ingest
            </code>
          </p>
        </div>
      </div>

      {error && (
        <div
          role="alert"
          className="mb-5 flex items-center gap-2 rounded-2xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800"
        >
          <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{error}</span>
        </div>
      )}

      {/* Quick-fill strip from live open payments for 1-click competition demos */}
      {openPayments.length > 0 && (
        <section className="dashboard-panel feature-demo mb-6 p-4">
          <div className="mb-3 flex items-center gap-2 text-sm font-bold text-brand-900">
            <CardArt icon={FlaskConical} badge={Play} />
            <span>پر کردن سریع از پرداخت‌های باز (برای دمو)</span>
          </div>
          <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
            {openPayments.map((p) => (
              <div
                key={p.id}
                className="rounded-xl border border-brand-200/80 bg-white p-3 shadow-sm"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="inline-block break-all text-xs font-bold text-slate-900" dir="ltr">
                    #{p.order_ref}
                  </span>
                  <StatusBadge status={p.status} />
                </div>
                <div className="tabular-fa mt-1.5 text-sm font-extrabold text-brand-800">
                  {formatToman(p.unique_amount)}
                </div>
                <div className="mt-2.5 flex gap-1.5">
                  <button
                    type="button"
                    onClick={() => fillFromPayment(p, false)}
                    className="flex-1 rounded-lg bg-brand-700 px-2 py-1.5 text-[11px] font-semibold text-white hover:bg-brand-800"
                  >
                    مبلغ دقیق (تأیید)
                  </button>
                  <button
                    type="button"
                    onClick={() => fillFromPayment(p, true)}
                    className="flex-1 rounded-lg border border-orange-200 bg-orange-50 px-2 py-1.5 text-[11px] font-semibold text-orange-800 hover:bg-orange-100"
                  >
                    مبلغ اشتباه (دستی)
                  </button>
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Controls panel */}
        <section className="dashboard-panel feature-retry p-4 sm:p-6 lg:col-span-7">
          <div className="space-y-5">
            {/* Bank selector */}
            <div>
              <label className="mb-2 block text-sm font-semibold text-slate-700">
                انتخاب قالب بانک
              </label>
              <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
                {banks.map((b) => {
                  const selected = bankCode === b.code;
                  return (
                    <button
                      key={b.code}
                      type="button"
                      onClick={() => setBankCode(b.code)}
                      className={`rounded-xl border px-3 py-2.5 text-xs font-semibold transition-colors ${
                        selected
                          ? "border-brand-700 bg-brand-50 text-brand-900"
                          : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
                      }`}
                    >
                      <span className="flex items-center justify-center gap-1.5">
                        <BankLogo bank={b.name} size={24} />
                        {b.name.replace(/^بانک /, "")}
                      </span>
                    </button>
                  );
                })}
              </div>
            </div>

            {/* Scenario selector */}
            <div>
              <label className="mb-2 block text-sm font-semibold text-slate-700">نوع پیامک</label>
              <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
                {scenarios.map((s) => (
                  <button
                    key={s.key}
                    type="button"
                    onClick={() => setScenario(s.key)}
                    className={`rounded-xl border px-3 py-2 text-xs font-semibold transition-colors ${
                      scenario === s.key
                        ? "border-slate-900 bg-slate-900 text-white"
                        : "border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
                    }`}
                  >
                    {s.label}
                  </button>
                ))}
              </div>
            </div>

            {/* Amount & Card */}
            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label
                  htmlFor="sim-amount"
                  className="mb-1.5 block text-sm font-semibold text-slate-700"
                >
                  مبلغ واریز (تومان)
                </label>
                <input
                  id="sim-amount"
                  type="text"
                  dir="ltr"
                  value={amountInput}
                  onChange={(e) => setAmountInput(e.target.value)}
                  className="input-field font-mono text-left text-base font-bold"
                />
                {parsedAmount > 0 && (
                  <p className="tabular-fa mt-1.5 text-xs text-slate-500">
                    {formatToman(parsedAmount)} ({formatRial(parsedAmount)})
                  </p>
                )}
              </div>

              <div>
                <label
                  htmlFor="sim-card"
                  className="mb-1.5 block text-sm font-semibold text-slate-700"
                >
                  کارت مقصد (برای ۴ رقم پیامک)
                </label>
                <CardSelect
                  id="sim-card"
                  value={cardId}
                  onChange={(e) => setCardId(e.target.value)}
                  cards={cards}
                  showAccount
                />
              </div>
            </div>

            {/* Edge case switches */}
            <div className="flex flex-wrap gap-x-5 gap-y-2 rounded-xl bg-slate-50 px-4 py-3 text-xs text-slate-700">
              <label className="flex cursor-pointer items-center gap-2">
                <input
                  type="checkbox"
                  checked={includeLast4}
                  onChange={(e) => setIncludeLast4(e.target.checked)}
                  className="h-4 w-4 accent-brand-700"
                />
                <span>شامل ۴ رقم آخر کارت/حساب</span>
              </label>
              <label className="flex cursor-pointer items-center gap-2">
                <input
                  type="checkbox"
                  checked={omitSeconds}
                  onChange={(e) => setOmitSeconds(e.target.checked)}
                  className="h-4 w-4 accent-brand-700"
                />
                <span>بدون ثانیه (تست دقت دقیقه)</span>
              </label>
              <label className="flex cursor-pointer items-center gap-2">
                <input
                  type="checkbox"
                  checked={omitYear}
                  onChange={(e) => setOmitYear(e.target.checked)}
                  className="h-4 w-4 accent-brand-700"
                />
                <span>بدون سال شمسی</span>
              </label>
            </div>

            <button
              type="button"
              disabled={sending || parsedAmount < 1}
              aria-busy={sending}
              onClick={() => void handleSend()}
              className="btn-primary w-full py-3 text-base"
            >
              {sending ? <ButtonSpinner /> : <Send className="h-4 w-4" aria-hidden="true" />}
              <span>{sending ? "در حال ارسال پیامک..." : "ارسال پیامک بانکی به سیستم"}</span>
            </button>
          </div>
        </section>

        {/* Phone SMS Preview + Live Result Trace */}
        <section className="space-y-5 lg:col-span-5">
          <div className="dashboard-panel feature-sms overflow-hidden">
            <div className="flex items-center justify-between border-b border-slate-100 bg-slate-900 px-4 py-3 text-white">
              <div className="flex items-center gap-2 text-xs font-semibold">
                <Smartphone className="h-4 w-4 text-emerald-400" aria-hidden="true" />
                <span>پیش‌نمایش پیامک دریافتی گوشی فروشنده</span>
              </div>
              <span className="inline-block rounded-md bg-white/10 px-2 py-0.5 font-mono text-[11px]" dir="ltr">
                {previewSender}
              </span>
            </div>

            <div className="p-4">
              <div className="mb-3 flex items-center justify-between">
                <span className="text-xs text-slate-500">متن پیامک ارسالی:</span>
                <label className="flex cursor-pointer items-center gap-1.5 text-xs font-medium text-brand-700">
                  <input
                    type="checkbox"
                    checked={customTextEnabled}
                    onChange={(e) => {
                      setCustomTextEnabled(e.target.checked);
                      if (e.target.checked) setCustomText(previewText);
                    }}
                    className="h-3.5 w-3.5 accent-brand-700"
                  />
                  <span>ویرایش دستی متن</span>
                </label>
              </div>

              {customTextEnabled ? (
                <textarea
                  rows={7}
                  value={customText}
                  onChange={(e) => setCustomText(e.target.value)}
                  aria-label="متن پیامک شبیه‌سازی‌شده"
                  className="input-field text-xs leading-6"
                />
              ) : (
                <div className="rounded-2xl rounded-tr-sm border border-slate-200 bg-slate-50 p-4 text-xs leading-6 text-slate-800 whitespace-pre-wrap break-words">
                  {previewText ? <BankSmsText text={previewText} /> : "در حال ساخت پیش‌نمایش پیامک..."}
                </div>
              )}
            </div>
          </div>

          {/* Live Pipeline Trace Card */}
          {lastResult && (
            <div className="dashboard-panel feature-sms p-5">
              <div className="flex items-center justify-between gap-2 border-b border-slate-100 pb-3">
                <div className="flex items-center gap-2 text-sm font-bold text-slate-900">
                  <CardArt icon={MessageSquare} badge={Send} />
                  <span>نتیجه پردازش زنده</span>
                </div>
                <span className="tabular-fa rounded-lg bg-slate-100 px-2 py-0.5 text-xs font-semibold text-slate-700">
                  {formatNumberFa(lastResult.latencyMs)} میلی‌ثانیه
                </span>
              </div>

              <div className="mt-4 space-y-3 text-sm">
                <div className="flex items-center justify-between">
                  <span className="text-slate-500">وضعیت واریز:</span>
                  <StatusBadge status={lastResult.result.ingest_result.deposit.status} />
                </div>

                {lastResult.result.ingest_result.matched_payment_id ? (
                  <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-3.5 text-xs text-emerald-900">
                    <div className="flex items-center gap-2 font-bold">
                      <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" />
                      <span>تطبیق قطعی انجام شد و پرداخت تأیید شد.</span>
                    </div>
                    <p className="mt-1.5 inline-block break-all font-mono text-[11px]" dir="ltr">
                      payment_id: {lastResult.result.ingest_result.matched_payment_id}
                    </p>
                    <Link
                      href="/dashboard"
                      className="mt-2.5 inline-flex items-center gap-1 font-bold text-emerald-800 underline"
                    >
                      <span>مشاهده در جدول پرداخت‌ها</span>
                      <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
                    </Link>
                  </div>
                ) : lastResult.result.ingest_result.deposit.status === "unmatched" ? (
                  <div className="rounded-xl border border-orange-200 bg-orange-50 p-3.5 text-xs text-orange-900">
                    <div className="flex items-center gap-2 font-bold">
                      <AlertTriangle className="h-4 w-4 shrink-0" aria-hidden="true" />
                      <span>سفارشی خودکار تأیید نشد — ارسال به صف بررسی دستی</span>
                    </div>
                    <Link
                      href="/deposits"
                      className="mt-2.5 inline-flex items-center gap-1 font-bold text-orange-800 underline"
                    >
                      <span>باز کردن صف بررسی دستی</span>
                      <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
                    </Link>
                  </div>
                ) : (
                  <div className="rounded-xl border border-slate-200 bg-slate-50 p-3.5 text-xs text-slate-700">
                    پیامک غیرمرتبط تشخیص داده شد و نادیده گرفته شد (علت:{" "}
                    <strong>{lastResult.result.ingest_result.ignore_reason || "ignored"}</strong>).
                  </div>
                )}
              </div>
            </div>
          )}
        </section>
      </div>
    </DashboardShell>
  );
}
