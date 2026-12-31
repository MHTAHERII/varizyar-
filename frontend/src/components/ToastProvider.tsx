"use client";

import { AlertCircle, AlertTriangle, CheckCircle2, X } from "lucide-react";
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";

import { ApiError } from "@/lib/api";
import { formatNumberFa } from "@/lib/format";

export type ToastKind = "error" | "success" | "warning";

interface ToastItem {
  id: number;
  kind: ToastKind;
  title: string;
  message: string;
  code?: number;
}

interface ToastContextValue {
  showError: (err: unknown, fallback?: string) => string;
  showSuccess: (message: string, title?: string) => void;
  showWarning: (message: string, title?: string) => void;
}

const ToastContext = createContext<ToastContextValue | null>(null);

export function extractErrorInfo(
  err: unknown,
  fallback = "خطایی در انجام عملیات رخ داد"
): { message: string; code?: number } {
  if (err instanceof ApiError) {
    return { message: err.message || fallback, code: err.status || undefined };
  }
  if (err instanceof Error && err.message.trim()) {
    return { message: err.message.trim() };
  }
  if (typeof err === "string" && err.trim()) {
    return { message: err.trim() };
  }
  return { message: fallback };
}

export function ErrorAlert({
  message,
  code,
  onDismiss,
  className = "",
}: {
  message: string;
  code?: number;
  onDismiss?: () => void;
  className?: string;
}) {
  return (
    <div
      role="alert"
      className={`flex items-start justify-between gap-3 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-3 text-sm text-rose-900 ${className}`}
    >
      <div className="flex min-w-0 items-start gap-2.5">
        <AlertCircle className="mt-0.5 size-4 shrink-0 text-rose-700" aria-hidden="true" />
        <div className="min-w-0">
          <p className="leading-6 font-medium">{message}</p>
          {typeof code === "number" && code > 0 && (
            <span className="tabular-fa mt-1 inline-block rounded-md bg-rose-100 px-1.5 py-0.5 text-[11px] font-bold text-rose-800">
              کد خطا: {formatNumberFa(code)}
            </span>
          )}
        </div>
      </div>
      {onDismiss && (
        <button
          type="button"
          onClick={onDismiss}
          aria-label="بستن پیام خطا"
          className="grid size-8 shrink-0 place-items-center rounded-lg text-rose-700 hover:bg-rose-100"
        >
          <X className="size-4" aria-hidden="true" />
        </button>
      )}
    </div>
  );
}

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<ToastItem[]>([]);
  const nextId = useRef(1);
  const timers = useRef<Map<number, number>>(new Map());

  const dismiss = useCallback((id: number) => {
    const timer = timers.current.get(id);
    if (timer !== undefined) {
      window.clearTimeout(timer);
      timers.current.delete(id);
    }
    setToasts((prev) => prev.filter((item) => item.id !== id));
  }, []);

  const push = useCallback(
    (kind: ToastKind, title: string, message: string, code?: number) => {
      const id = nextId.current++;
      setToasts((prev) => [...prev.slice(-3), { id, kind, title, message, code }]);
      const durationMs = kind === "error" ? 7000 : 4500;
      const timer = window.setTimeout(() => dismiss(id), durationMs);
      timers.current.set(id, timer);
    },
    [dismiss]
  );

  useEffect(() => {
    const activeTimers = timers.current;
    return () => {
      activeTimers.forEach((timer) => window.clearTimeout(timer));
      activeTimers.clear();
    };
  }, []);

  const showError = useCallback(
    (err: unknown, fallback = "خطایی در انجام عملیات رخ داد") => {
      const { message, code } = extractErrorInfo(err, fallback);
      push("error", "خطا در انجام عملیات", message, code);
      return message;
    },
    [push]
  );

  useEffect(() => {
    const onUnhandledRejection = (event: PromiseRejectionEvent) => {
      const reason = event.reason;
      if (reason instanceof DOMException && reason.name === "AbortError") {
        return;
      }
      if (reason instanceof Error && reason.name === "AbortError") {
        return;
      }
      const { message, code } = extractErrorInfo(
        reason,
        "خطای پیش‌بینی‌نشده‌ای در برنامه رخ داد"
      );
      push("error", "خطای غیرمنتظره", message, code);
    };
    window.addEventListener("unhandledrejection", onUnhandledRejection);
    return () => {
      window.removeEventListener("unhandledrejection", onUnhandledRejection);
    };
  }, [push]);

  const showSuccess = useCallback(
    (message: string, title = "انجام شد") => {
      push("success", title, message);
    },
    [push]
  );

  const showWarning = useCallback(
    (message: string, title = "توجه") => {
      push("warning", title, message);
    },
    [push]
  );

  const value = useMemo(
    () => ({ showError, showSuccess, showWarning }),
    [showError, showSuccess, showWarning]
  );

  return (
    <ToastContext.Provider value={value}>
      {children}
      <div
        aria-live="polite"
        aria-label="اعلان‌های سیستم"
        className="pointer-events-none fixed bottom-4 left-4 right-4 z-[90] flex flex-col gap-2.5 sm:left-5 sm:right-auto sm:w-full sm:max-w-md"
      >
        {toasts.map((item) => {
          const isError = item.kind === "error";
          const isWarning = item.kind === "warning";
          const Icon = isError ? AlertCircle : isWarning ? AlertTriangle : CheckCircle2;
          const tone = isError
            ? "border-rose-200 bg-white text-rose-950 shadow-elevated ring-1 ring-rose-100"
            : isWarning
              ? "border-amber-200 bg-white text-amber-950 shadow-elevated ring-1 ring-amber-100"
              : "border-emerald-200 bg-white text-emerald-950 shadow-elevated ring-1 ring-emerald-100";
          const iconTone = isError
            ? "bg-rose-50 text-rose-700"
            : isWarning
              ? "bg-amber-50 text-amber-700"
              : "bg-emerald-50 text-emerald-700";

          return (
            <div
              key={item.id}
              role={isError ? "alert" : "status"}
              className={`demo-enter pointer-events-auto flex items-start gap-3 rounded-2xl border p-3.5 ${tone}`}
            >
              <span className={`grid size-9 shrink-0 place-items-center rounded-xl ${iconTone}`}>
                <Icon className="size-5" aria-hidden="true" />
              </span>
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2">
                  <strong className="text-xs font-extrabold">{item.title}</strong>
                  {typeof item.code === "number" && item.code > 0 && (
                    <span className="tabular-fa rounded-md bg-rose-100 px-1.5 py-0.5 text-[10px] font-bold text-rose-800">
                      HTTP {formatNumberFa(item.code)}
                    </span>
                  )}
                </div>
                <p className="mt-1 text-xs leading-6 text-slate-700">{item.message}</p>
              </div>
              <button
                type="button"
                onClick={() => dismiss(item.id)}
                aria-label="بستن اعلان"
                className="grid size-8 shrink-0 place-items-center rounded-lg text-slate-500 hover:bg-slate-100 hover:text-slate-800"
              >
                <X className="size-4" aria-hidden="true" />
              </button>
            </div>
          );
        })}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast(): ToastContextValue {
  const ctx = useContext(ToastContext);
  if (!ctx) {
    throw new Error("useToast must be used within ToastProvider");
  }
  return ctx;
}
