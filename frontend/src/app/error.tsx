"use client";

import { AlertTriangle, RefreshCw } from "lucide-react";
import Link from "next/link";
import { useEffect } from "react";

export default function GlobalError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  useEffect(() => {
    console.error("Unhandled VarizYar UI error:", error);
  }, [error]);

  return (
    <div className="grid min-h-dvh place-items-center bg-slate-50 px-4 py-12" dir="rtl">
      <div className="card-surface w-full max-w-md p-6 text-center sm:p-8">
        <div className="mx-auto mb-4 grid size-14 place-items-center rounded-2xl bg-rose-50 text-rose-700">
          <AlertTriangle className="size-7" aria-hidden="true" />
        </div>
        <h1 className="text-xl font-extrabold text-slate-900">خطای غیرمنتظره‌ای رخ داد</h1>
        <p className="mt-2 text-sm leading-7 text-slate-600">
          {error.message || "در نمایش این بخش مشکلی پیش آمد. می‌توانید دوباره تلاش کنید."}
        </p>
        <div className="mt-6 flex flex-wrap justify-center gap-2.5">
          <button type="button" onClick={reset} className="btn-primary">
            <RefreshCw className="size-4" aria-hidden="true" />
            <span>تلاش مجدد</span>
          </button>
          <Link href="/dashboard" className="btn-secondary">
            بازگشت به داشبورد
          </Link>
        </div>
      </div>
    </div>
  );
}
