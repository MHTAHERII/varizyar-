"use client";

import { ButtonSpinner, PanelSkeleton } from "@/components/Loading";
import {
  AlertCircle,
  ArrowLeft,
  Coins,
  CreditCard,
  ListFilter,
  TimerOff,
  type LucideIcon,
  Inbox,
  MessageSquare,
  ReceiptText,
  Banknote,
  CheckCircle2,
  Clock,
  RefreshCw,
  Search,
  Send,
  Webhook,
} from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";

import { useAuth } from "@/components/AuthProvider";
import { CardArt } from "@/components/CardArt";
import { DashboardShell } from "@/components/DashboardShell";
import { Modal } from "@/components/Modal";
import { StatusBadge } from "@/components/StatusBadge";
import { useToast } from "@/components/ToastProvider";
import { api } from "@/lib/api";
import {
  formatJalaliDateTime,
  formatJalaliShort,
  formatNumberFa,
  formatToman,
  toAsciiDigits,
} from "@/lib/format";
import type { PaymentStatus, SellerPayment, TodayStats, WebhookDelivery } from "@/lib/types";

type FilterStatus = "all" | PaymentStatus;

export default function DashboardPage() {
  const { seller } = useAuth();
  const toast = useToast();
  const [payments, setPayments] = useState<SellerPayment[]>([]);
  const [stats, setStats] = useState<TodayStats | null>(null);
  const [statusFilter, setStatusFilter] = useState<FilterStatus>("all");
  const [searchQuery, setSearchQuery] = useState("");
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [autoRefresh, setAutoRefresh] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Webhook inspection modal state
  const [selectedPayment, setSelectedPayment] = useState<SellerPayment | null>(null);
  const [webhooks, setWebhooks] = useState<WebhookDelivery[]>([]);
  const [webhooksLoading, setWebhooksLoading] = useState(false);
  const [retryingWebhook, setRetryingWebhook] = useState(false);
  const [webhookMessage, setWebhookMessage] = useState<string | null>(null);
  const [webhookError, setWebhookError] = useState<string | null>(null);

  const loadData = useCallback(
    async (silent = false) => {
      if (!silent) setRefreshing(true);
      setError(null);
      try {
        const [statsData, paymentsData] = await Promise.all([
          api.getTodayStats(),
          api.listPayments(statusFilter === "all" ? undefined : { status: statusFilter }),
        ]);
        setStats(statsData);
        setPayments(paymentsData);
      } catch (err) {
        const msg = silent
          ? (err instanceof Error ? err.message : "خطا در دریافت اطلاعات داشبورد")
          : toast.showError(err, "خطا در دریافت اطلاعات داشبورد");
        setError(msg);
      } finally {
        setLoading(false);
        setRefreshing(false);
      }
    },
    [statusFilter, toast]
  );

  useEffect(() => {
    if (seller) void loadData(false);
  }, [loadData, seller]);

  useEffect(() => {
    if (!seller || !autoRefresh) return;
    const id = window.setInterval(() => {
      void loadData(true);
    }, 5000);
    return () => window.clearInterval(id);
  }, [autoRefresh, loadData, seller]);

  const filteredPayments = useMemo(() => {
    const q = toAsciiDigits(searchQuery.trim().toLowerCase());
    const amount = q.replace(/[,٬\s]/g, "");
    if (!q) return payments;
    return payments.filter(
      (p) =>
        toAsciiDigits(p.order_ref.toLowerCase()).includes(q) ||
        toAsciiDigits(p.store_name.toLowerCase()).includes(q) ||
        (amount !== "" && [p.base_amount, p.unique_amount].some((value) => String(value).includes(amount)))
    );
  }, [payments, searchQuery]);

  async function openWebhooks(payment: SellerPayment) {
    setSelectedPayment(payment);
    setWebhooks([]);
    setWebhookMessage(null);
    setWebhookError(null);
    setWebhooksLoading(true);
    try {
      const list = await api.listPaymentWebhooks(payment.id);
      setWebhooks(list);
    } catch (err) {
      setWebhookError(toast.showError(err, "خطا در دریافت وضعیت وبهوک"));
    } finally {
      setWebhooksLoading(false);
    }
  }

  async function handleRetryWebhook() {
    if (!selectedPayment) return;
    setRetryingWebhook(true);
    setWebhookMessage(null);
    setWebhookError(null);
    try {
      const result = await api.retryPaymentWebhook(selectedPayment.id);
      const updated = await api.listPaymentWebhooks(selectedPayment.id);
      setWebhooks(updated);
      if (result.status === "delivered") {
        const msg = "وبهوک با موفقیت ارسال و تأیید شد.";
        setWebhookMessage(msg);
        toast.showSuccess(msg);
      } else {
        const msg = `ارسال وبهوک ناموفق بود (${result.response_code ?? "خطای شبکه"}).`;
        setWebhookError(msg);
        toast.showError(msg);
      }
    } catch (err) {
      setWebhookError(toast.showError(err, "خطا در ارسال مجدد وبهوک"));
    } finally {
      setRetryingWebhook(false);
    }
  }

  const filterTabs: { key: FilterStatus; label: string; icon: LucideIcon }[] = [
    { key: "all", label: "همه پرداخت‌ها", icon: ListFilter },
    { key: "pending", label: "در انتظار", icon: Clock },
    { key: "confirmed", label: "تأییدشده", icon: CheckCircle2 },
    { key: "expired", label: "منقضی‌شده", icon: TimerOff },
  ];

  if (loading) {
    return <DashboardShell><PanelSkeleton section="dashboard" /></DashboardShell>;
  }

  return (
    <DashboardShell unmatchedCount={stats?.unmatched_deposits_count ?? 0}>
      {/* Page header */}
      <div className="mb-6 flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-extrabold text-slate-900">پرداخت‌ها و وضعیت امروز</h1>
          <p className="mt-1 text-sm text-slate-500">
            پایش لحظه‌ای سفارش‌های کارت‌به‌کارت، مبلغ یکتا و ارسال وبهوک به فروشگاه
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <button
            type="button"
            onClick={() => setAutoRefresh((v) => !v)}
            className={`inline-flex items-center gap-2 rounded-xl border px-3.5 py-2 text-xs font-semibold ${
              autoRefresh
                ? "border-emerald-200 bg-emerald-50 text-emerald-800"
                : "border-slate-200 bg-white text-slate-600"
            }`}
          >
            <span
              className={`h-2 w-2 rounded-full ${
                autoRefresh ? "bg-emerald-500 animate-pulse" : "bg-slate-400"
              }`}
            />
            <span>{autoRefresh ? "بروزرسانی خودکار فعال (۵ ثانیه)" : "بروزرسانی خودکار متوقف"}</span>
          </button>
          <button
            type="button"
            onClick={() => void loadData(false)}
            disabled={refreshing}
            aria-busy={refreshing}
            className="btn-secondary"
          >
            <RefreshCw
              className={`h-4 w-4 ${refreshing ? "motion-safe:animate-spin" : ""}`}
              aria-hidden="true"
            />
            <span>{refreshing ? "در حال بروزرسانی..." : "بروزرسانی"}</span>
          </button>
        </div>
      </div>

      {error && (
        <div
          role="alert"
          className="mb-6 flex items-center justify-between gap-3 rounded-2xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800"
        >
          <span className="flex items-center gap-2">
            <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{error}</span>
          </span>
          <button
            type="button"
            onClick={() => void loadData(false)}
            className="font-semibold underline hover:text-rose-950"
          >
            تلاش مجدد
          </button>
        </div>
      )}

      {/* KPI Cards (FR-25) */}
      <section aria-label="آمار کلیدی امروز" className="mb-6 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <div className="feature-card metric-card feature-retry">
          <CardArt icon={ReceiptText} badge={CheckCircle2} />
          <span>تأییدهای امروز</span>
          <strong>{stats ? `${formatNumberFa(stats.confirmed_count_today)} سفارش` : "—"}</strong>
          <p>از ساعت ۰۰:۰۰ به وقت تهران</p>
        </div>

        <div className="feature-card metric-card feature-unique">
          <CardArt icon={Banknote} badge={Coins} />
          <span>مجموع تأییدهای امروز</span>
          <strong>{stats ? formatToman(stats.confirmed_amount_today) : "—"}</strong>
          <p>جمع مبالغ یکتای تأییدشده</p>
        </div>

        <div className="feature-card metric-card feature-sms">
          <CardArt icon={MessageSquare} badge={Clock} />
          <span>پرداخت‌های در انتظار</span>
          <strong>{stats ? `${formatNumberFa(stats.pending_count)} مورد` : "—"}</strong>
          <p>منتظر رسیدن پیامک واریز</p>
        </div>

        <Link href="/deposits" className="feature-card metric-card feature-review hover:border-amber-500">
          <CardArt icon={Inbox} badge={Search} />
          <span>صف بررسی دستی</span>
          <strong>{stats ? `${formatNumberFa(stats.unmatched_deposits_count)} واریز` : "—"}</strong>
          <p className="flex items-center gap-1 font-bold">
            مشاهده و تخصیص دستی <ArrowLeft size={15} aria-hidden="true" />
          </p>
        </Link>
      </section>

      <section className="payment-ledger" aria-label="فهرست پرداخت‌ها">
        <div className="payment-toolbar">
          <div className="payment-filters" role="group" aria-label="فیلتر وضعیت">
            {filterTabs.map(({ key, label, icon: Icon }) => (
              <button
                key={key}
                type="button"
                aria-pressed={statusFilter === key}
                onClick={() => setStatusFilter(key)}
              >
                <Icon size={16} aria-hidden="true" />
                {label}
              </button>
            ))}
          </div>
          <div className="relative min-w-0">
            <Search className="pointer-events-none absolute right-3 top-1/2 size-4 -translate-y-1/2 text-brand-700" aria-hidden="true" />
            <input
              type="search"
              value={searchQuery}
              onChange={(event) => setSearchQuery(event.target.value)}
              placeholder="سفارش، فروشگاه یا مبلغ"
              aria-label="جستجوی پرداخت‌ها"
              className="input-field min-h-11 pr-9"
            />
          </div>
        </div>

        {filteredPayments.length === 0 ? (
          <div role="status" className="feature-sms p-6 text-center">
            <CardArt icon={ReceiptText} badge={Search} />
            <p className="mt-2 font-bold">پرداختی پیدا نشد</p>
            {searchQuery.trim() || statusFilter !== "all" ? (
              <button
                type="button"
                className="btn-secondary mt-4"
                onClick={() => {
                  setSearchQuery("");
                  setStatusFilter("all");
                }}
              >
                پاک کردن جست‌وجو و فیلتر
              </button>
            ) : (
              <p className="mt-2 text-sm leading-7 text-slate-600">
                با ثبت سفارش در ووکامرس یا ارسال درخواست به{" "}
                <code className="inline-block text-xs" dir="ltr">POST /api/v1/payments</code>
                {" "}پرداخت‌ها اینجا نمایش داده می‌شوند.
              </p>
            )}
          </div>
        ) : (
          <table className="payments-table" role="table" aria-label="پرداخت‌های فروشگاه">
            <thead role="rowgroup">
              <tr role="row">
                <th scope="col" role="columnheader">سفارش و کارت مقصد</th>
                <th scope="col" role="columnheader">مبلغ یکتا و پایه</th>
                <th scope="col" role="columnheader">وضعیت پرداخت</th>
                <th scope="col" role="columnheader">زمان سفارش</th>
                <th scope="col" role="columnheader">وبهوک</th>
              </tr>
            </thead>
            <tbody role="rowgroup">
              {filteredPayments.map((payment) => (
                <tr role="row" key={payment.id}>
                  <td role="cell" className="payment-order">
                    <span className="payment-receipt" aria-hidden="true"><ReceiptText size={20} /></span>
                    <div className="min-w-0">
                      <bdi dir="ltr" className="inline-block font-bold">#{payment.order_ref}</bdi>
                      <p className="text-xs leading-5 text-slate-600">{payment.store_name}</p>
                      <span className="flex items-center gap-1 text-xs text-slate-600">
                        <CreditCard size={14} aria-hidden="true" />
                        <span className="sr-only">کارت مقصد</span>
                        <bdi dir="ltr" className="inline-block font-mono">****{payment.card_last4}</bdi>
                      </span>
                    </div>
                  </td>
                  <td role="cell" className="payment-price">
                    <span className="payment-price-label">مبلغ یکتا</span>
                    <div className="flex flex-wrap items-center gap-1.5">
                      <strong className="text-brand-900">{formatToman(payment.unique_amount)}</strong>
                      <bdi dir="ltr" className="inline-block rounded-md bg-brand-100 px-1.5 py-0.5 text-xs font-bold text-brand-900">
                        +{formatNumberFa(payment.unique_amount - payment.base_amount)}
                      </bdi>
                    </div>
                    <p className="mt-1 text-xs text-slate-600">پایه {formatToman(payment.base_amount)}</p>
                  </td>
                  <td role="cell" className="payment-status">
                    <StatusBadge status={payment.status} />
                    {payment.confirmed_at && (
                      <p className="mt-1 text-xs text-brand-800">تأیید {formatJalaliShort(payment.confirmed_at)}</p>
                    )}
                  </td>
                  <td role="cell" className="payment-times">
                    <div>ایجاد <span>{formatJalaliShort(payment.created_at)}</span></div>
                    <div>انقضا <span>{formatJalaliShort(payment.expires_at)}</span></div>
                  </td>
                  <td role="cell" className="payment-action">
                    <button
                      type="button"
                      onClick={() => void openWebhooks(payment)}
                      className="inline-flex min-h-11 items-center justify-center gap-1.5 rounded-xl border border-brand-200 bg-brand-50 px-2 text-xs font-bold text-brand-800 hover:bg-brand-100"
                    >
                      <Webhook size={16} aria-hidden="true" />
                      گزارش وبهوک
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>

      {/* Webhook Delivery Modal */}
      <Modal
        open={selectedPayment !== null}
        onClose={() => {
          setWebhookError(null);
          setSelectedPayment(null);
        }}
        title={selectedPayment ? <>گزارش وبهوک سفارش <bdi dir="ltr" className="inline-block break-all">#{selectedPayment.order_ref}</bdi></> : "گزارش وبهوک"}
        description={
          selectedPayment
            ? `مبلغ یکتا: ${formatToman(selectedPayment.unique_amount)}`
            : undefined
        }
        error={webhookError}
        onDismissError={() => setWebhookError(null)}
        maxWidthClass="max-w-xl"
      >
        {webhookMessage && (
          <div className="mb-4 rounded-xl border border-slate-200 bg-slate-50 p-3 text-sm text-slate-700">
            {webhookMessage}
          </div>
        )}

        {webhooksLoading ? (
          <PanelSkeleton section="webhooks" />
        ) : webhooks.length === 0 ? (
          <div className="rounded-xl border border-dashed border-slate-200 p-6 text-center text-sm text-slate-500">
            هنوز تلاشی برای ارسال وبهوک این پرداخت ثبت نشده است.
          </div>
        ) : (
          <div className="space-y-3">
            {webhooks.map((wh) => (
              <div
                key={wh.id}
                className="rounded-xl border border-slate-200 bg-slate-50/70 p-3.5 text-xs"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="tabular-fa font-bold text-slate-800">
                    تلاش شماره {formatNumberFa(wh.attempt)}
                  </span>
                  <StatusBadge status={wh.status} />
                </div>
                <div className="tabular-fa mt-2 flex flex-wrap gap-x-4 gap-y-1 text-slate-600">
                  <span>زمان ارسال: {formatJalaliDateTime(wh.sent_at)}</span>
                  <span>کد پاسخ HTTP: {wh.response_code ?? "—"}</span>
                  {wh.next_retry_at && (
                    <span className="text-amber-700">
                      تلاش بعدی: {formatJalaliDateTime(wh.next_retry_at)}
                    </span>
                  )}
                </div>
                {wh.error_message && (
                  <pre
                    dir="ltr"
                    className="mt-2 overflow-x-auto rounded-lg bg-rose-50 p-2 text-[11px] text-rose-800"
                  >
                    {wh.error_message}
                  </pre>
                )}
              </div>
            ))}
          </div>
        )}

        {selectedPayment?.status === "confirmed" &&
          !webhooks.some((w) => w.status === "delivered") && (
            <div className="mt-5 flex justify-end border-t border-slate-100 pt-4">
              <button
                type="button"
                onClick={() => void handleRetryWebhook()}
                disabled={retryingWebhook}
                aria-busy={retryingWebhook}
                className="btn-primary"
              >
                {retryingWebhook ? <ButtonSpinner /> : <Send className="h-4 w-4" aria-hidden="true" />}
                <span>{retryingWebhook ? "در حال ارسال..." : "ارسال مجدد وبهوک"}</span>
              </button>
            </div>
          )}
      </Modal>
    </DashboardShell>
  );
}
