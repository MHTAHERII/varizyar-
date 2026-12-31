"use client";

import {
  AlertCircle,
  AlertTriangle,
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
import { DashboardShell } from "@/components/DashboardShell";
import { Modal } from "@/components/Modal";
import { StatusBadge } from "@/components/StatusBadge";
import { api, ApiError } from "@/lib/api";
import {
  formatJalaliDateTime,
  formatJalaliShort,
  formatNumberFa,
  formatToman,
} from "@/lib/format";
import type { PaymentStatus, SellerPayment, TodayStats, WebhookDelivery } from "@/lib/types";

type FilterStatus = "all" | PaymentStatus;

export default function DashboardPage() {
  const { seller } = useAuth();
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
        setError(err instanceof ApiError ? err.message : "خطا در دریافت اطلاعات داشبورد");
      } finally {
        setLoading(false);
        setRefreshing(false);
      }
    },
    [statusFilter]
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
    const q = searchQuery.trim().toLowerCase();
    if (!q) return payments;
    return payments.filter(
      (p) =>
        p.order_ref.toLowerCase().includes(q) ||
        p.store_name.toLowerCase().includes(q) ||
        String(p.unique_amount).includes(q)
    );
  }, [payments, searchQuery]);

  async function openWebhooks(payment: SellerPayment) {
    setSelectedPayment(payment);
    setWebhooks([]);
    setWebhookMessage(null);
    setWebhooksLoading(true);
    try {
      const list = await api.listPaymentWebhooks(payment.id);
      setWebhooks(list);
    } catch (err) {
      setWebhookMessage(err instanceof ApiError ? err.message : "خطا در دریافت وضعیت وبهوک");
    } finally {
      setWebhooksLoading(false);
    }
  }

  async function handleRetryWebhook() {
    if (!selectedPayment) return;
    setRetryingWebhook(true);
    setWebhookMessage(null);
    try {
      const result = await api.retryPaymentWebhook(selectedPayment.id);
      const updated = await api.listPaymentWebhooks(selectedPayment.id);
      setWebhooks(updated);
      setWebhookMessage(
        result.status === "delivered"
          ? "وبهوک با موفقیت ارسال و تأیید شد."
          : `ارسال وبهوک ناموفق بود (${result.response_code ?? "خطای شبکه"}).`
      );
    } catch (err) {
      setWebhookMessage(err instanceof ApiError ? err.message : "خطا در ارسال مجدد وبهوک");
    } finally {
      setRetryingWebhook(false);
    }
  }

  const filterTabs: { key: FilterStatus; label: string }[] = [
    { key: "all", label: "همه پرداخت‌ها" },
    { key: "pending", label: "در انتظار" },
    { key: "confirmed", label: "تأییدشده" },
    { key: "expired", label: "منقضی‌شده" },
  ];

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
            className="btn-secondary"
          >
            <RefreshCw
              className={`h-4 w-4 ${refreshing ? "animate-spin" : ""}`}
              aria-hidden="true"
            />
            <span>بروزرسانی</span>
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
        <div className="card-surface p-5">
          <div className="flex items-center justify-between">
            <span className="text-sm font-medium text-slate-500">تأییدهای امروز</span>
            <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-emerald-50 text-emerald-700">
              <CheckCircle2 className="h-5 w-5" aria-hidden="true" />
            </span>
          </div>
          <div className="tabular-fa mt-3 text-2xl font-extrabold text-slate-900">
            {stats ? `${formatNumberFa(stats.confirmed_count_today)} سفارش` : "—"}
          </div>
          <p className="mt-1 text-xs text-slate-500">از ساعت ۰۰:۰۰ به وقت تهران</p>
        </div>

        <div className="card-surface p-5">
          <div className="flex items-center justify-between">
            <span className="text-sm font-medium text-slate-500">مجموع تأییدهای امروز</span>
            <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-brand-50 text-brand-700">
              <Banknote className="h-5 w-5" aria-hidden="true" />
            </span>
          </div>
          <div className="tabular-fa mt-3 text-2xl font-extrabold text-slate-900">
            {stats ? formatToman(stats.confirmed_amount_today) : "—"}
          </div>
          <p className="mt-1 text-xs text-slate-500">جمع مبالغ یکتای تأییدشده</p>
        </div>

        <div className="card-surface p-5">
          <div className="flex items-center justify-between">
            <span className="text-sm font-medium text-slate-500">پرداخت‌های در انتظار</span>
            <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-amber-50 text-amber-700">
              <Clock className="h-5 w-5" aria-hidden="true" />
            </span>
          </div>
          <div className="tabular-fa mt-3 text-2xl font-extrabold text-slate-900">
            {stats ? `${formatNumberFa(stats.pending_count)} مورد` : "—"}
          </div>
          <p className="mt-1 text-xs text-slate-500">منتظر رسیدن پیامک واریز</p>
        </div>

        <Link
          href="/deposits"
          className="card-surface block p-5 transition-colors hover:border-orange-300"
        >
          <div className="flex items-center justify-between">
            <span className="text-sm font-medium text-slate-500">صف بررسی دستی</span>
            <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-orange-50 text-orange-700">
              <AlertTriangle className="h-5 w-5" aria-hidden="true" />
            </span>
          </div>
          <div className="tabular-fa mt-3 text-2xl font-extrabold text-slate-900">
            {stats ? `${formatNumberFa(stats.unmatched_deposits_count)} واریز` : "—"}
          </div>
          <p className="mt-1 text-xs font-medium text-orange-700">مشاهده و تخصیص دستی ←</p>
        </Link>
      </section>

      {/* Filter bar + Payments Table (FR-22) */}
      <section className="card-surface overflow-hidden">
        <div className="flex flex-col gap-3 border-b border-slate-100 p-4 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex flex-wrap items-center gap-1.5" role="tablist" aria-label="فیلتر وضعیت">
            {filterTabs.map((tab) => {
              const active = statusFilter === tab.key;
              return (
                <button
                  key={tab.key}
                  type="button"
                  role="tab"
                  aria-selected={active}
                  onClick={() => setStatusFilter(tab.key)}
                  className={`rounded-xl px-3.5 py-2 text-xs font-semibold transition-colors ${
                    active
                      ? "bg-slate-900 text-white"
                      : "bg-slate-100 text-slate-600 hover:bg-slate-200/70 hover:text-slate-900"
                  }`}
                >
                  {tab.label}
                </button>
              );
            })}
          </div>

          <div className="relative w-full sm:w-64">
            <Search
              className="pointer-events-none absolute right-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500"
              aria-hidden="true"
            />
            <input
              type="search"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="جستجو با شماره سفارش یا مبلغ..."
              aria-label="جستجوی پرداخت‌ها"
              className="input-field py-2 pr-9 text-xs"
            />
          </div>
        </div>

        {loading ? (
          <div className="p-12 text-center text-sm text-slate-500">در حال دریافت لیست پرداخت‌ها...</div>
        ) : filteredPayments.length === 0 ? (
          <div className="p-12 text-center">
            <p className="text-base font-semibold text-slate-700">پرداختی برای نمایش وجود ندارد</p>
            <p className="mt-1.5 text-sm text-slate-500">
              پس از ثبت سفارش در ووکامرس یا ارسال درخواست به{" "}
              <code className="inline-block rounded bg-slate-100 px-1.5 py-0.5 text-xs" dir="ltr">
                POST /api/v1/payments
              </code>{" "}
              پرداخت‌ها اینجا نمایش داده می‌شوند.
            </p>
          </div>
        ) : (
          <div>
            <table role="table" className="payments-table w-full table-fixed text-right text-sm">
              <thead role="rowgroup" className="border-b border-slate-100 bg-slate-50/80 text-xs font-semibold text-slate-500">
                <tr role="row">
                  <th scope="col" role="columnheader" className="px-4 py-3.5">سفارش / فروشگاه</th>
                  <th scope="col" role="columnheader" className="px-4 py-3.5">مبلغ پایه</th>
                  <th scope="col" role="columnheader" className="px-4 py-3.5">مبلغ یکتا (اثر انگشت)</th>
                  <th scope="col" role="columnheader" className="px-4 py-3.5">وضعیت</th>
                  <th scope="col" role="columnheader" className="px-4 py-3.5">زمان ایجاد / انقضا</th>
                  <th scope="col" role="columnheader" className="px-4 py-3.5 text-left">وبهوک</th>
                </tr>
              </thead>
              <tbody role="rowgroup" className="divide-y divide-slate-100">
                {filteredPayments.map((p) => {
                  const delta = p.unique_amount - p.base_amount;
                  return (
                    <tr role="row" key={p.id} className="hover:bg-slate-50/70">
                      <td role="cell" className="px-4 py-3.5">
                        <bdi className="inline-block break-all font-semibold text-slate-900" dir="ltr">
                          #{p.order_ref}
                        </bdi>
                        <div className="mt-0.5 text-xs text-slate-500">
                          {p.store_name} · کارت{" "}
                          <span dir="ltr" className="tabular-fa inline-block font-mono">
                            ****{p.card_last4}
                          </span>
                        </div>
                      </td>
                      <td role="cell" className="tabular-fa px-4 py-3.5 text-slate-600">
                        <span className="block text-xs text-slate-600 xl:hidden">مبلغ پایه</span>
                        {formatToman(p.base_amount)}
                      </td>
                      <td role="cell" className="tabular-fa px-4 py-3.5">
                        <span className="block text-xs text-slate-600 xl:hidden">مبلغ یکتا</span>
                        <div className="font-bold text-slate-900">{formatToman(p.unique_amount)}</div>
                        <span className="mt-0.5 inline-block rounded-md bg-brand-50 px-1.5 py-0.5 text-[11px] font-semibold text-brand-800">
                          +{formatNumberFa(delta)} تومان
                        </span>
                      </td>
                      <td role="cell" className="px-4 py-3.5">
                        <StatusBadge status={p.status} />
                        {p.confirmed_at && (
                          <div className="tabular-fa mt-1 text-[11px] text-emerald-700">
                            تأیید: {formatJalaliShort(p.confirmed_at)}
                          </div>
                        )}
                      </td>
                      <td role="cell" className="tabular-fa px-4 py-3.5 text-xs text-slate-600">
                        <div>ایجاد: {formatJalaliShort(p.created_at)}</div>
                        <div className="mt-0.5 text-slate-500">
                          انقضا: {formatJalaliShort(p.expires_at)}
                        </div>
                      </td>
                      <td role="cell" className="px-4 py-3.5 text-left">
                        <button
                          type="button"
                          onClick={() => void openWebhooks(p)}
                          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                        >
                          <Webhook className="h-3.5 w-3.5 text-slate-500" aria-hidden="true" />
                          <span>گزارش وبهوک</span>
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {/* Webhook Delivery Modal */}
      <Modal
        open={selectedPayment !== null}
        onClose={() => setSelectedPayment(null)}
        title={selectedPayment ? <>گزارش وبهوک سفارش <bdi dir="ltr" className="inline-block break-all">#{selectedPayment.order_ref}</bdi></> : "گزارش وبهوک"}
        description={
          selectedPayment
            ? `مبلغ یکتا: ${formatToman(selectedPayment.unique_amount)}`
            : undefined
        }
        maxWidthClass="max-w-xl"
      >
        {webhookMessage && (
          <div className="mb-4 rounded-xl border border-slate-200 bg-slate-50 p-3 text-sm text-slate-700">
            {webhookMessage}
          </div>
        )}

        {webhooksLoading ? (
          <p className="py-6 text-center text-sm text-slate-500">در حال دریافت تاریخچه وبهوک...</p>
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
                className="btn-primary"
              >
                <Send className="h-4 w-4" aria-hidden="true" />
                <span>{retryingWebhook ? "در حال ارسال..." : "ارسال مجدد وبهوک"}</span>
              </button>
            </div>
          )}
      </Modal>
    </DashboardShell>
  );
}
