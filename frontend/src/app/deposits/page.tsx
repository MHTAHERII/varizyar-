"use client";

import { ButtonSpinner, PanelSkeleton } from "@/components/Loading";
import { BankLogo } from "@/components/BankLogo";
import {
  AlertCircle,
  CheckCircle2,
  Link2,
  Inbox,
  Search,
  MessageSquareText,
  RefreshCw,
  Trash2,
} from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";

import { useAuth } from "@/components/AuthProvider";
import { BankSmsText } from "@/components/BankSmsText";
import { CardArt } from "@/components/CardArt";
import { DashboardShell } from "@/components/DashboardShell";
import { Modal } from "@/components/Modal";
import { StatusBadge } from "@/components/StatusBadge";
import { useToast } from "@/components/ToastProvider";
import { api } from "@/lib/api";
import { formatJalaliDateTime, formatNumberFa, formatToman } from "@/lib/format";
import type { Deposit, DepositStatus, SellerPayment } from "@/lib/types";

type TabStatus = "all" | DepositStatus;

export default function DepositsPage() {
  const { seller } = useAuth();
  const toast = useToast();
  const [deposits, setDeposits] = useState<Deposit[]>([]);
  const [unmatchedCount, setUnmatchedCount] = useState(0);
  const [activeTab, setActiveTab] = useState<TabStatus>("unmatched");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  // Assign modal state
  const [assignTarget, setAssignTarget] = useState<Deposit | null>(null);
  const [candidatePayments, setCandidatePayments] = useState<SellerPayment[]>([]);
  const [loadingCandidates, setLoadingCandidates] = useState(false);
  const [selectedPaymentId, setSelectedPaymentId] = useState<string>("");
  const [assignSubmitting, setAssignSubmitting] = useState(false);
  const [assignError, setAssignError] = useState<string | null>(null);

  // Reject confirmation modal state
  const [rejectTarget, setRejectTarget] = useState<Deposit | null>(null);
  const [rejectSubmitting, setRejectSubmitting] = useState(false);
  const [rejectError, setRejectError] = useState<string | null>(null);

  const loadDeposits = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [list, stats] = await Promise.all([
        api.listDeposits(activeTab === "all" ? undefined : activeTab),
        api.getTodayStats(),
      ]);
      setDeposits(list);
      setUnmatchedCount(stats.unmatched_deposits_count);
    } catch (err) {
      setError(toast.showError(err, "خطا در دریافت لیست واریزها"));
    } finally {
      setLoading(false);
    }
  }, [activeTab, toast]);

  useEffect(() => {
    if (seller) void loadDeposits();
  }, [loadDeposits, seller]);

  async function openAssignModal(deposit: Deposit) {
    setAssignTarget(deposit);
    setCandidatePayments([]);
    setSelectedPaymentId("");
    setAssignError(null);
    setLoadingCandidates(true);
    setNotice(null);
    try {
      const [pending, expired] = await Promise.all([
        api.listPayments({ status: "pending" }),
        api.listPayments({ status: "expired" }),
      ]);
      const combined = [...pending, ...expired].filter((p) => !p.deposit_id);
      // Sort closest amount difference first so the likely match is right at the top
      combined.sort(
        (a, b) =>
          Math.abs(a.unique_amount - deposit.amount) - Math.abs(b.unique_amount - deposit.amount)
      );
      setCandidatePayments(combined);
      if (combined.length > 0) {
        setSelectedPaymentId(combined[0].id);
      }
    } catch (err) {
      const msg = toast.showError(err, "خطا در دریافت پرداخت‌های قابل تخصیص");
      setAssignError(msg);
      setError(msg);
    } finally {
      setLoadingCandidates(false);
    }
  }

  async function confirmAssign() {
    if (!assignTarget || !selectedPaymentId) return;
    setAssignSubmitting(true);
    setAssignError(null);
    setError(null);
    try {
      const res = await api.assignDeposit(assignTarget.id, selectedPaymentId);
      setAssignTarget(null);
      const msg = `واریز با موفقیت به پرداخت ${res.payment_id.slice(0, 8)} تخصیص داده شد و وبهوک ارسال گردید.`;
      setNotice(msg);
      toast.showSuccess(msg);
      await loadDeposits();
    } catch (err) {
      const msg = toast.showError(err, "تخصیص دستی ناموفق بود");
      setAssignError(msg);
      setError(msg);
    } finally {
      setAssignSubmitting(false);
    }
  }

  async function confirmReject() {
    if (!rejectTarget) return;
    setRejectSubmitting(true);
    setRejectError(null);
    setError(null);
    try {
      await api.rejectDeposit(rejectTarget.id);
      setRejectTarget(null);
      const msg = "واریز با موفقیت رد شد و از صف بررسی دستی خارج گردید.";
      setNotice(msg);
      toast.showSuccess(msg);
      await loadDeposits();
    } catch (err) {
      const msg = toast.showError(err, "رد واریز ناموفق بود");
      setRejectError(msg);
      setError(msg);
    } finally {
      setRejectSubmitting(false);
    }
  }

  const tabs: { key: TabStatus; label: string }[] = useMemo(
    () => [
      { key: "unmatched", label: `صف بررسی دستی (${formatNumberFa(unmatchedCount)})` },
      { key: "matched", label: "تطبیق‌یافته" },
      { key: "rejected", label: "ردشده" },
      { key: "ignored", label: "نادیده‌گرفته‌شده" },
      { key: "all", label: "همه پیامک‌ها" },
    ],
    [unmatchedCount]
  );

  return (
    <DashboardShell unmatchedCount={unmatchedCount}>
      <div className="mb-6 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-extrabold text-slate-900">واریزها و صف بررسی دستی</h1>
          <p className="mt-1 text-sm text-slate-500">
            واریزهایی که مبلغ اشتباه، زمان ناخوانا یا چند نامزد داشته‌اند اینجا منتظر تصمیم شما هستند
          </p>
        </div>
        <button
          type="button"
          disabled={loading}
          aria-busy={loading}
          onClick={() => void loadDeposits()}
          className="btn-secondary"
        >
          <RefreshCw className={`h-4 w-4 ${loading ? "motion-safe:animate-spin" : ""}`} aria-hidden="true" />
          <span>{loading ? "در حال بروزرسانی..." : "بروزرسانی"}</span>
        </button>
      </div>

      {notice && (
        <div
          role="status"
          className="mb-5 flex items-center gap-2 rounded-2xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm font-medium text-emerald-800"
        >
          <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{notice}</span>
        </div>
      )}

      {error && (
        <div
          role="alert"
          className="mb-5 flex items-center gap-2 rounded-2xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800"
        >
          <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{error}</span>
        </div>
      )}

      {/* Status filter tabs */}
      <div className="mb-5 flex flex-wrap gap-2" role="group" aria-label="فیلتر واریزها">
        {tabs.map((tab) => {
          const active = activeTab === tab.key;
          return (
            <button
              key={tab.key}
              type="button"
              aria-pressed={active}
              onClick={() => setActiveTab(tab.key)}
              className={`rounded-xl px-4 py-2 text-xs font-semibold transition-colors ${
                active
                  ? "bg-slate-900 text-white shadow-sm"
                  : "border border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
              }`}
            >
              {tab.label}
            </button>
          );
        })}
      </div>

      {/* Deposits list */}
      {loading ? (
        <PanelSkeleton section="deposits" />
      ) : deposits.length === 0 ? (
        <div className="dashboard-panel feature-review p-8 text-center">
          <CardArt icon={Inbox} badge={Search} />
          <p className="mt-3 text-base font-semibold text-slate-700">
            {activeTab === "unmatched"
              ? "صف بررسی دستی خالی است"
              : "موردی در این دسته‌بندی ثبت نشده است"}
          </p>
          <p className="mt-1 text-sm text-slate-500">
            تمام پیامک‌های واریزی دریافت‌شده در این بخش با جزئیات کامل ثبت می‌شوند.
          </p>
        </div>
      ) : (
        <div className="space-y-4">
          {deposits.map((dep) => (
            <article key={dep.id} className={`dashboard-panel p-4 sm:p-5 ${dep.status === "unmatched" ? "feature-review" : "feature-sms"}`}>
              <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2.5">
                    <CardArt icon={MessageSquareText} badge={dep.status === "unmatched" ? Search : Inbox} />
                    <StatusBadge status={dep.status} />
                    <span className="tabular-fa text-lg font-extrabold text-slate-900">
                      {dep.amount > 0 ? formatToman(dep.amount) : "غیرمالی / بدون مبلغ"}
                    </span>
                    {dep.bank && (
                      <span className="rounded-lg bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-700">
                        <BankLogo bank={dep.bank} size={20} /> بانک {dep.bank}
                      </span>
                    )}
                    {dep.last4 && (
                      <span
                        dir="ltr"
                        className="tabular-fa inline-block rounded-lg bg-slate-100 px-2.5 py-0.5 font-mono text-xs text-slate-700"
                      >
                        ****{dep.last4}
                      </span>
                    )}
                  </div>

                  <div className="tabular-fa mt-2.5 flex flex-wrap gap-x-5 gap-y-1 text-xs text-slate-500">
                    <span>زمان واریز (پیامک): {formatJalaliDateTime(dep.sms_time)}</span>
                    <span>زمان دریافت: {formatJalaliDateTime(dep.received_at)}</span>
                    {dep.tracking_no && <span>پیگیری: <bdi dir="ltr" className="inline-block break-all">{dep.tracking_no}</bdi></span>}
                  </div>

                  <pre className="mt-3 whitespace-pre-wrap break-words rounded-xl border border-slate-200/80 bg-slate-50 p-3 font-sans text-xs leading-6 text-slate-700">
                    <BankSmsText text={dep.raw_text} />
                  </pre>
                </div>

                {dep.status === "unmatched" && (
                  <div className="flex shrink-0 flex-row gap-2 lg:flex-col">
                    <button
                      type="button"
                      onClick={() => void openAssignModal(dep)}
                      className="btn-primary"
                    >
                      <Link2 className="h-4 w-4" aria-hidden="true" />
                      <span>تخصیص به سفارش</span>
                    </button>
                    <button
                      type="button"
                      onClick={() => setRejectTarget(dep)}
                      className="btn-danger"
                    >
                      <Trash2 className="h-4 w-4" aria-hidden="true" />
                      <span>رد واریز</span>
                    </button>
                  </div>
                )}
              </div>
            </article>
          ))}
        </div>
      )}

      {/* Assign Deposit Modal */}
      <Modal
        open={assignTarget !== null}
        onClose={() => {
          if (!assignSubmitting) {
            setAssignError(null);
            setAssignTarget(null);
          }
        }}
        title="تخصیص دستی واریز به پرداخت"
        description={
          assignTarget
            ? `مبلغ واریز: ${formatToman(assignTarget.amount)} — پرداخت مورد نظر را انتخاب کنید تا تأیید و وبهوک ارسال شود.`
            : undefined
        }
        error={assignError}
        onDismissError={() => setAssignError(null)}
        maxWidthClass="max-w-xl"
      >
        {loadingCandidates ? (
          <PanelSkeleton section="webhooks" />
        ) : candidatePayments.length === 0 ? (
          <div className="rounded-xl border border-dashed border-slate-200 p-6 text-center text-sm text-slate-600">
            هیچ پرداخت «در انتظار» یا «منقضی‌شده» بدون واریز برای تخصیص وجود ندارد.
          </div>
        ) : (
          <div className="space-y-2.5">
            {candidatePayments.map((p) => {
              const checked = selectedPaymentId === p.id;
              const diff = assignTarget ? assignTarget.amount - p.unique_amount : 0;
              return (
                <label
                  key={p.id}
                  className={`flex cursor-pointer items-center justify-between gap-3 rounded-xl border p-3.5 transition-colors ${
                    checked
                      ? "border-brand-600 bg-brand-50/50"
                      : "border-slate-200 bg-white hover:bg-slate-50"
                  }`}
                >
                  <div className="flex items-center gap-3">
                    <input
                      type="radio"
                      name="assign-payment"
                      checked={checked}
                      onChange={() => setSelectedPaymentId(p.id)}
                      className="h-4 w-4 accent-brand-700"
                    />
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="inline-block break-all font-bold text-slate-900" dir="ltr">
                          #{p.order_ref}
                        </span>
                        <StatusBadge status={p.status} />
                      </div>
                      <div className="tabular-fa mt-1 text-xs text-slate-500">
                        {p.store_name} · کارت{" "}
                        <span dir="ltr" className="inline-block font-mono">
                          ****{p.card_last4}
                        </span>
                      </div>
                    </div>
                  </div>
                  <div className="tabular-fa text-left">
                    <div className="font-bold text-slate-900">{formatToman(p.unique_amount)}</div>
                    <div
                      className={`text-[11px] ${
                        diff === 0 ? "font-semibold text-emerald-700" : "text-slate-500"
                      }`}
                    >
                      {diff === 0
                        ? "مبلغ دقیقاً برابر"
                        : `اختلاف: ${formatNumberFa(Math.abs(diff))} تومان`}
                    </div>
                  </div>
                </label>
              );
            })}
          </div>
        )}

        <div className="mt-6 flex items-center justify-end gap-2.5 border-t border-slate-100 pt-4">
          <button
            type="button"
            disabled={assignSubmitting}
            onClick={() => setAssignTarget(null)}
            className="btn-secondary"
          >
            انصراف
          </button>
          <button
            type="button"
            disabled={!selectedPaymentId || assignSubmitting || loadingCandidates}
            aria-busy={assignSubmitting}
            onClick={() => void confirmAssign()}
            className="btn-primary"
          >
            {assignSubmitting && <ButtonSpinner />}
            <span>{assignSubmitting ? "در حال تأیید..." : "تأیید تخصیص و ارسال وبهوک"}</span>
          </button>
        </div>
      </Modal>

      {/* Reject Confirmation Modal */}
      <Modal
        open={rejectTarget !== null}
        onClose={() => {
          if (!rejectSubmitting) {
            setRejectError(null);
            setRejectTarget(null);
          }
        }}
        title="رد کردن واریز بدون تطبیق"
        description="پس از رد کردن، این واریز به وضعیت rejected می‌رود و دیگر قابل تخصیص نخواهد بود."
        error={rejectError}
        onDismissError={() => setRejectError(null)}
      >
        {rejectTarget && (
          <div className="rounded-xl bg-slate-50 p-3.5 text-sm text-slate-700">
            مبلغ: <strong className="tabular-fa">{formatToman(rejectTarget.amount)}</strong>
          </div>
        )}
        <div className="mt-5 flex justify-end gap-2.5">
          <button
            type="button"
            disabled={rejectSubmitting}
            onClick={() => setRejectTarget(null)}
            className="btn-secondary"
          >
            انصراف
          </button>
          <button
            type="button"
            disabled={rejectSubmitting}
            aria-busy={rejectSubmitting}
            onClick={() => void confirmReject()}
            className="btn-danger"
          >
            {rejectSubmitting && <ButtonSpinner />}
            <span>{rejectSubmitting ? "در حال ثبت..." : "بله، این واریز رد شود"}</span>
          </button>
        </div>
      </Modal>
    </DashboardShell>
  );
}
