"use client";

import { AlertCircle, FlaskConical, ShieldCheck } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";

import { useAuth } from "@/components/AuthProvider";
import { ApiError } from "@/lib/api";

export default function LoginPage() {
  const { seller, loading, login } = useAuth();
  const router = useRouter();
  const [mobile, setMobile] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (!loading && seller) {
      router.replace("/dashboard");
    }
  }, [loading, seller, router]);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await login(mobile, password);
      router.replace("/dashboard");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "ورود ناموفق بود");
    } finally {
      setSubmitting(false);
    }
  }

  function fillDemoAccount() {
    setMobile("09120000000");
    setPassword("Demo1234!");
    setError(null);
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-50 px-4 py-12">
      <div className="w-full max-w-md">
        <div className="mb-8 text-center">
          <div className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-brand-700 text-white shadow-sm">
            <ShieldCheck className="h-7 w-7" aria-hidden="true" />
          </div>
          <h1 className="text-2xl font-extrabold text-slate-900">ورود به پنل واریزیار</h1>
          <p className="mt-2 text-sm text-slate-600">
            تأیید خودکار پرداخت‌های کارت‌به‌کارت برای فروشگاه شما
          </p>
        </div>

        <div className="card-surface p-6 sm:p-8">
          {error && (
            <div
              role="alert"
              className="mb-5 flex items-start gap-2.5 rounded-xl border border-rose-200 bg-rose-50 p-3.5 text-sm text-rose-800"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{error}</span>
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label htmlFor="mobile" className="mb-1.5 block text-sm font-semibold text-slate-700">
                شماره موبایل
              </label>
              <input
                id="mobile"
                type="tel"
                dir="ltr"
                required
                autoComplete="tel"
                placeholder="09123456789"
                value={mobile}
                onChange={(e) => setMobile(e.target.value)}
                className="input-field text-left font-mono"
              />
            </div>

            <div>
              <label
                htmlFor="password"
                className="mb-1.5 block text-sm font-semibold text-slate-700"
              >
                رمز عبور
              </label>
              <input
                id="password"
                type="password"
                dir="ltr"
                required
                autoComplete="current-password"
                placeholder="••••••••"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="input-field text-left"
              />
            </div>

            <button type="submit" disabled={submitting} className="btn-primary w-full">
              {submitting ? "در حال ورود..." : "ورود به داشبورد"}
            </button>
          </form>

          <div className="mt-5 border-t border-slate-100 pt-5">
            <button
              type="button"
              onClick={fillDemoAccount}
              className="btn-secondary w-full border-brand-200 bg-brand-50/50 text-brand-800 hover:bg-brand-50"
            >
              <FlaskConical className="h-4 w-4" aria-hidden="true" />
              <span>پر کردن سریع اطلاعات حساب دمو</span>
            </button>
          </div>

          <p className="mt-6 text-center text-sm text-slate-600">
            حساب کاربری ندارید؟{" "}
            <Link href="/register" className="font-semibold text-brand-700 hover:text-brand-800">
              ثبت‌نام فروشنده
            </Link>
          </p>
        </div>
      </div>
    </div>
  );
}
