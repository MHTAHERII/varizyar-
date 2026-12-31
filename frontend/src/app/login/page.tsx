"use client";

import { PageLoader } from "@/components/Loading";
import { FlaskConical } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";

import { AuthPanel } from "@/components/AuthPanel";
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
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "ورود ناموفق بود");
      setSubmitting(false);
    }
  }

  function fillDemoAccount() {
    setMobile("09120000000");
    setPassword("Demo1234!");
    setError(null);
  }

  if (loading || submitting || seller) {
    return <PageLoader label={seller ? "در حال آماده‌سازی پنل…" : submitting ? "در حال ورود…" : "در حال بررسی حساب…"} />;
  }

  return (
    <AuthPanel
      title="ورود به پنل فروشنده"
      description="برای مدیریت پرداخت‌ها وارد حساب خود شوید."
      error={error}
    >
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

        <button type="submit" className="btn-primary w-full">
          ورود به داشبورد
        </button>
      </form>

      <div className="mt-3">
        <button
          type="button"
          onClick={fillDemoAccount}
          className="btn-secondary w-full border-brand-200 bg-brand-50 text-brand-800 hover:bg-brand-50"
        >
          <FlaskConical className="h-4 w-4" aria-hidden="true" />
          <span>پر کردن سریع اطلاعات حساب دمو</span>
        </button>
      </div>

      <p className="mt-3 text-center text-sm text-slate-600">
        حساب کاربری ندارید؟{" "}
        <Link href="/register" className="inline-flex min-h-11 items-center font-semibold text-brand-700 hover:text-brand-800">
          ثبت‌نام فروشنده
        </Link>
      </p>
    </AuthPanel>
  );
}
