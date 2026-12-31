"use client";

import { ArrowUpLeft, LogIn, Menu, X } from "lucide-react";
import Link from "next/link";
import { useRef, useState } from "react";

import { BrandLogo } from "@/components/BrandLogo";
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
    <Link href={seller ? "/dashboard" : "/login"} className="btn-primary whitespace-nowrap px-3 text-xs shadow-md shadow-emerald-900/15 sm:px-4 sm:text-sm" onClick={() => setOpen(false)}>
      {seller ? "ورود به داشبورد" : "تست دموی زنده"}
      <ArrowUpLeft className="size-4" aria-hidden="true" />
    </Link>
  );

  return (
    <header
      className="landing-header sticky top-0 z-30"
      onBlur={(event) => {
        if (!event.currentTarget.contains(event.relatedTarget)) setOpen(false);
      }}
      onKeyDown={(event) => {
        if (event.key === "Escape" && open) {
          setOpen(false);
          menuButton.current?.focus();
        }
      }}
    >
      <div className="landing-bar flex items-center justify-between gap-2">
        <Link href="/" className="flex min-h-11 items-center gap-2 text-lg font-extrabold text-brand-900 sm:gap-3 sm:text-2xl" onClick={() => setOpen(false)}>
          <BrandLogo size={44} />
          واریزیار
        </Link>
        <nav aria-label="بخش‌های صفحه معرفی" className="hidden items-center gap-1 lg:flex xl:gap-2">
          {links.map(([id, label]) => (
            <a key={id} href={`#${id}`} className="inline-flex min-h-11 items-center rounded-xl px-2 text-sm font-semibold text-slate-700 hover:bg-brand-50 hover:text-brand-800 xl:px-3">{label}</a>
          ))}
        </nav>
        <div className="ms-auto flex items-center gap-2 lg:ms-0">
          {!seller && <Link href="/login" className="btn-secondary hidden lg:inline-flex"><LogIn className="size-4 text-brand-700" aria-hidden="true" />ورود فروشنده</Link>}
          {action}
        </div>
        <button
          ref={menuButton}
          type="button"
          className="grid size-11 place-items-center rounded-xl border border-brand-100 bg-brand-50 text-brand-900 lg:hidden"
          aria-label={open ? "بستن منوی معرفی" : "باز کردن منوی معرفی"}
          aria-expanded={open}
          aria-controls="landing-mobile-nav"
          onClick={() => setOpen(!open)}
        >
          {open ? <X className="size-5" aria-hidden="true" /> : <Menu className="size-5" aria-hidden="true" />}
        </button>
      </div>
      <nav id="landing-mobile-nav" hidden={!open} aria-label="منوی موبایل معرفی" className="landing-dropdown lg:hidden">
        <div className="grid gap-1 p-3">
          {links.map(([id, label]) => (
            <a key={id} href={`#${id}`} onClick={() => setOpen(false)} className="flex min-h-11 items-center rounded-lg px-2 text-sm font-semibold text-slate-700 hover:bg-brand-50">{label}</a>
          ))}
          {!seller && <Link href="/login" className="btn-secondary mt-2">ورود فروشنده</Link>}
        </div>
      </nav>
    </header>
  );
}
