"use client";

import { ArrowUpLeft, Menu, ShieldCheck, X } from "lucide-react";
import Link from "next/link";
import { useRef, useState } from "react";

import { useAuth } from "@/components/AuthProvider";

const links = [
  ["how-it-works", "چطور کار می‌کند؟"],
  ["features", "امکانات"],
  ["integrations", "ووکامرس و API"],
  ["security", "امنیت"],
  ["faq", "سوالات متداول"],
];

export function LandingNav() {
  const { seller } = useAuth();
  const [open, setOpen] = useState(false);
  const menuButton = useRef<HTMLButtonElement>(null);
  const action = (
    <Link href={seller ? "/dashboard" : "/login"} className="btn-primary whitespace-nowrap" onClick={() => setOpen(false)}>
      {seller ? "ورود به داشبورد" : "تست دموی زنده"}
      <ArrowUpLeft className="size-4" aria-hidden="true" />
    </Link>
  );

  return (
    <header
      className="sticky top-0 z-30 border-b border-slate-200 bg-white/95 backdrop-blur-md"
      onKeyDown={(event) => {
        if (event.key === "Escape" && open) {
          setOpen(false);
          menuButton.current?.focus();
        }
      }}
    >
      <div className="landing-wrap flex min-h-[72px] items-center justify-between gap-4">
        <Link href="/" className="flex min-h-11 items-center gap-2.5 text-xl font-extrabold" onClick={() => setOpen(false)}>
          <span className="grid size-10 place-items-center rounded-xl bg-brand-700 text-white">
            <ShieldCheck className="size-6" aria-hidden="true" />
          </span>
          واریزیار
        </Link>
        <nav aria-label="بخش‌های صفحه معرفی" className="hidden items-center gap-5 lg:flex xl:gap-7">
          {links.map(([id, label]) => (
            <a key={id} href={`#${id}`} className="inline-flex min-h-11 items-center text-sm font-semibold text-slate-600 hover:text-brand-800">{label}</a>
          ))}
        </nav>
        <div className="hidden items-center gap-4 lg:flex">
          {!seller && <Link href="/login" className="inline-flex min-h-11 items-center text-sm font-bold text-slate-700">ورود فروشنده</Link>}
          {action}
        </div>
        <button
          ref={menuButton}
          type="button"
          className="grid size-11 place-items-center rounded-xl border border-slate-200 lg:hidden"
          aria-label={open ? "بستن منوی معرفی" : "باز کردن منوی معرفی"}
          aria-expanded={open}
          aria-controls="landing-mobile-nav"
          onClick={() => setOpen(!open)}
        >
          {open ? <X className="size-5" aria-hidden="true" /> : <Menu className="size-5" aria-hidden="true" />}
        </button>
      </div>
      <nav id="landing-mobile-nav" hidden={!open} aria-label="منوی موبایل معرفی" className="border-t border-slate-200 lg:hidden">
        <div className="landing-wrap grid gap-1 py-3">
          {links.map(([id, label]) => (
            <a key={id} href={`#${id}`} onClick={() => setOpen(false)} className="flex min-h-11 items-center rounded-lg px-2 text-sm font-semibold text-slate-700 hover:bg-brand-50">{label}</a>
          ))}
          {!seller && <Link href="/login" className="btn-secondary mt-2">ورود فروشنده</Link>}
          {action}
        </div>
      </nav>
    </header>
  );
}
