"use client";

import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  EyeOff,
  TimerOff,
  XCircle,
} from "lucide-react";

import type { DepositStatus, PaymentStatus, WebhookStatus } from "@/lib/types";

type StatusKind = PaymentStatus | DepositStatus | WebhookStatus;

const STATUS_META: Record<
  StatusKind,
  { label: string; className: string; Icon: typeof CheckCircle2 }
> = {
  confirmed: {
    label: "تأییدشده",
    className: "bg-emerald-50 text-emerald-800 border-emerald-200",
    Icon: CheckCircle2,
  },
  matched: {
    label: "تطبیق‌یافته",
    className: "bg-emerald-50 text-emerald-800 border-emerald-200",
    Icon: CheckCircle2,
  },
  delivered: {
    label: "ارسال موفق",
    className: "bg-emerald-50 text-emerald-800 border-emerald-200",
    Icon: CheckCircle2,
  },
  pending: {
    label: "در انتظار",
    className: "bg-amber-50 text-amber-800 border-amber-200",
    Icon: Clock,
  },
  expired: {
    label: "منقضی‌شده",
    className: "bg-slate-100 text-slate-700 border-slate-200",
    Icon: TimerOff,
  },
  unmatched: {
    label: "بررسی دستی",
    className: "bg-orange-50 text-orange-800 border-orange-200",
    Icon: AlertTriangle,
  },
  rejected: {
    label: "ردشده",
    className: "bg-rose-50 text-rose-800 border-rose-200",
    Icon: XCircle,
  },
  failed: {
    label: "ناموفق",
    className: "bg-rose-50 text-rose-800 border-rose-200",
    Icon: XCircle,
  },
  ignored: {
    label: "نادیده‌گرفته‌شده",
    className: "bg-slate-100 text-slate-600 border-slate-200",
    Icon: EyeOff,
  },
};

export function StatusBadge({ status }: { status: StatusKind }) {
  const meta = STATUS_META[status] ?? STATUS_META.pending;
  const Icon = meta.Icon;

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs font-semibold ${meta.className}`}
    >
      <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      <span>{meta.label}</span>
    </span>
  );
}
