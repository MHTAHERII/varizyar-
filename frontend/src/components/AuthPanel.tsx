import { AlertCircle, ShieldCheck } from "lucide-react";
import Image from "next/image";
import Link from "next/link";
import type { ReactNode } from "react";

import shop from "./auth-shop.webp";

interface AuthPanelProps {
  title: string;
  description: string;
  error: string | null;
  children: ReactNode;
}

export function AuthPanel({ title, description, error, children }: AuthPanelProps) {
  return (
    <main className="landing-hero flex min-h-dvh items-center justify-center px-4 py-6 sm:px-7">
      <div className="auth-panel">
        <div className="auth-heading">
          <Link href="/" className="inline-flex min-h-11 items-center gap-2 rounded-xl text-lg font-extrabold text-brand-900">
            <span className="grid size-10 place-items-center rounded-xl bg-brand-700 text-white shadow-md">
              <ShieldCheck aria-hidden="true" />
            </span>
            واریزیار
          </Link>
          <h1 className="mt-4 text-xl font-extrabold leading-8 sm:text-2xl">{title}</h1>
          <p className="mt-1 text-sm leading-6 text-slate-600">{description}</p>
        </div>
        <div className="auth-art">
          <Image
            src={shop}
            alt=""
            fill
            priority
            sizes="(min-width: 1024px) 480px, (min-width: 768px) 44vw, 112px"
            className="object-cover"
          />
        </div>
        <div className="auth-fields">
          {error && (
            <div role="alert" className="mb-4 flex items-start gap-2 rounded-xl border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800">
              <AlertCircle className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
              <span>{error}</span>
            </div>
          )}
          {children}
        </div>
      </div>
    </main>
  );
}
