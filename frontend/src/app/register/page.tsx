"use client";

import { PageLoader } from "@/components/Loading";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";

import { AuthPanel } from "@/components/AuthPanel";
import { useAuth } from "@/components/AuthProvider";
import { ApiError } from "@/lib/api";

export default function RegisterPage() {
  const { seller, loading, register } = useAuth();
  const router = useRouter();
  const [mobile, setMobile] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (!loading && seller && !submitting) {
      router.replace("/dashboard");
    }
  }, [loading, seller, router, submitting]);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    if (password.length < 8) {
      setError("رمز عبور باید حداقل ۸ کاراکتر باشد");
      return;
    }
    if (password !== confirmPassword) {
      setError("رمز عبور و تکرار آن یکسان نیستند");
      return;
    }

    setSubmitting(true);
    try {
      await register(mobile, password);
      router.replace("/settings");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "ثبت‌نام ناموفق بود");
      setSubmitting(false);
    }
  }

  if (loading || submitting || seller) {
    return <PageLoader label={seller ? "در حال آماده‌سازی پنل…" : submitting ? "در حال ساخت حساب…" : "در حال بررسی حساب…"} />;
  }

  return (
    <AuthPanel
      title="ثبت‌نام فروشنده"
      description="حساب بسازید و کارت و فروشگاهتان را متصل کنید."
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
            رمز عبور (حداقل ۸ کاراکتر)
          </label>
          <input
            id="password"
            type="password"
            dir="ltr"
            required
            autoComplete="new-password"
            minLength={8}
            placeholder="••••••••"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="input-field text-left"
          />
        </div>

        <div>
          <label
            htmlFor="confirm-password"
            className="mb-1.5 block text-sm font-semibold text-slate-700"
          >
            تکرار رمز عبور
          </label>
          <input
            id="confirm-password"
            type="password"
            dir="ltr"
            required
            autoComplete="new-password"
            minLength={8}
            placeholder="••••••••"
            value={confirmPassword}
            onChange={(e) => setConfirmPassword(e.target.value)}
            className="input-field text-left"
          />
        </div>

        <button type="submit" className="btn-primary w-full">
          ایجاد حساب فروشنده
        </button>
      </form>

      <p className="mt-3 text-center text-sm text-slate-600">
        قبلاً ثبت‌نام کرده‌اید؟{" "}
        <Link href="/login" className="inline-flex min-h-11 items-center font-semibold text-brand-700 hover:text-brand-800">
          ورود به حساب
        </Link>
      </p>
    </AuthPanel>
  );
}
