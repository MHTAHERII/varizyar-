"use client";

import {
  FlaskConical,
  Inbox,
  ExternalLink,
  LayoutDashboard,
  LogOut,
  Menu,
  Settings,
  Store,
  X,
} from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useRef, type ReactNode } from "react";

import { BrandLogo } from "@/components/BrandLogo";
import { useAuth } from "./AuthProvider";
import { formatNumberFa } from "@/lib/format";

interface DashboardShellProps {
  children: ReactNode;
  unmatchedCount?: number;
}

export function DashboardShell({ children, unmatchedCount = 0 }: DashboardShellProps) {
  const { seller, loading, logout } = useAuth();
  const pathname = usePathname();
  const router = useRouter();
  const mobileMenu = useRef<HTMLDialogElement>(null);
  const closeMenu = () => mobileMenu.current?.close();

  useEffect(() => {
    if (!loading && !seller) {
      router.replace("/login");
    }
  }, [loading, seller, router]);

  useEffect(() => {
    const desktop = window.matchMedia("(min-width: 1024px)");
    const closeOnDesktop = (event: MediaQueryListEvent) => {
      if (event.matches) mobileMenu.current?.close();
    };
    desktop.addEventListener("change", closeOnDesktop);
    return () => desktop.removeEventListener("change", closeOnDesktop);
  }, []);

  if (loading || !seller) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50">
        <div className="flex items-center gap-3 rounded-2xl border border-slate-200 bg-white px-6 py-4 shadow-card">
          <span className="h-5 w-5 animate-spin rounded-full border-2 border-brand-600 border-t-transparent" />
          <span className="text-sm font-medium text-slate-700">در حال بارگذاری داشبورد...</span>
        </div>
      </div>
    );
  }

  const navItems = [
    {
      href: "/dashboard",
      label: "پرداخت‌ها و آمار",
      icon: LayoutDashboard,
      theme: "retry",
      badge: null as number | null,
      tag: null as string | null,
    },
    {
      href: "/deposits",
      label: "صف بررسی دستی",
      icon: Inbox,
      theme: "review",
      badge: unmatchedCount > 0 ? unmatchedCount : null,
      tag: null as string | null,
    },
    {
      href: "/settings",
      label: "کارت، فروشگاه و کلیدها",
      icon: Settings,
      theme: "sms",
      badge: null as number | null,
      tag: null as string | null,
    },
    ...(seller.is_demo
      ? [
          {
            href: "/simulator",
            label: "شبیه‌ساز بانک",
            icon: FlaskConical,
            theme: "demo",
            badge: null as number | null,
            tag: "دمو",
          },
        ]
      : []),
  ];

  function handleLogout() {
    logout();
    router.replace("/login");
  }

  const SidebarContent = (
    <div className="seller-sidebar flex min-h-full flex-col">
      {/* Brand header */}
      <div className="flex items-center justify-between border-b border-brand-700/10 px-4 py-6">
        <Link href="/dashboard" className="flex items-center gap-3 rounded-xl" onClick={closeMenu}>
          <BrandLogo size={46} />
          <div>
            <div className="text-xl font-extrabold text-brand-900">واریزیار</div>
            <div className="text-xs text-slate-600">تأیید خودکار کارت‌به‌کارت</div>
          </div>
        </Link>
        <button
          type="button"
          onClick={closeMenu}
          aria-label="بستن منو"
          className="grid size-11 shrink-0 place-items-center rounded-lg text-slate-600 hover:bg-slate-100 lg:hidden"
        >
          <X className="h-5 w-5" aria-hidden="true" />
        </button>
      </div>

      {/* Navigation */}
      <nav aria-label="منوی اصلی" className="flex-1 space-y-2 px-3 py-5">
        {navItems.map((item) => {
          const isActive = pathname === item.href;
          const Icon = item.icon;
          return (
            <Link
              key={item.href}
              href={item.href}
              aria-current={isActive ? "page" : undefined}
              onClick={closeMenu}
              className={`seller-nav-link feature-${item.theme}`}
            >
              <span className="seller-nav-icon">
                <Icon className="size-5" aria-hidden="true" />
              </span>
              <span className="flex-1">{item.label}</span>
              {item.badge !== null && (
                <span className="tabular-fa rounded-full bg-orange-700 px-2 py-0.5 text-xs font-bold text-white">
                  {formatNumberFa(item.badge)}
                </span>
              )}
              {item.tag && (
                <span className="rounded-md bg-brand-100 px-2 py-0.5 text-[11px] font-bold text-brand-800">
                  {item.tag}
                </span>
              )}
            </Link>
          );
        })}
        <div className="border-t border-slate-200 pt-2">
          <Link href="/" onClick={closeMenu} className="flex min-h-11 items-center gap-3 rounded-xl px-4 text-sm text-slate-600 hover:bg-brand-50 hover:text-brand-900">
            <ExternalLink className="size-4" aria-hidden="true" />
            صفحه معرفی محصول
          </Link>
        </div>
      </nav>

      {/* Seller footer */}
      <div className="p-3">
        <div className="feature-card feature-unique seller-account mb-3">
          <div className="flex items-center gap-2">
            <span className="grid size-8 place-items-center rounded-xl border border-white/25 bg-white/10">
              <Store className="size-4 text-emerald-100" aria-hidden="true" />
            </span>
            <span className="flex-1 text-xs font-bold">حساب فروشنده</span>
            {seller.is_demo && (
              <span className="rounded-lg bg-emerald-100 px-2 py-1 text-[11px] font-bold text-brand-900">
                دمو
              </span>
            )}
          </div>
          <bdi dir="ltr" className="inline-block text-right font-mono text-lg font-bold tracking-widest">
            {seller.mobile}
          </bdi>
        </div>
        <button
          type="button"
          onClick={handleLogout}
          className="btn-secondary w-full text-rose-800 hover:border-rose-200 hover:bg-rose-50 hover:text-rose-900"
        >
          <LogOut className="h-4 w-4" aria-hidden="true" />
          <span>خروج از حساب</span>
        </button>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen bg-slate-50 lg:flex">
      {/* Desktop sidebar */}
      <aside className="hidden w-64 shrink-0 py-4 ps-3 lg:block">
        <div className="sticky top-4 h-[calc(100dvh-2rem)] overflow-y-auto rounded-3xl border border-brand-700/10 bg-white shadow-card">{SidebarContent}</div>
      </aside>

      {/* Mobile header */}
      <div className="landing-bar sticky top-2 z-30 mx-3 flex items-center justify-between lg:hidden">
        <button
          type="button"
          onClick={() => mobileMenu.current?.showModal()}
          aria-label="باز کردن منو"
          aria-haspopup="dialog"
          className="grid size-11 place-items-center rounded-xl border border-brand-100 bg-brand-50 text-brand-900 hover:bg-brand-100"
        >
          <Menu className="h-5 w-5" aria-hidden="true" />
        </button>
        <div className="flex items-center gap-2 font-bold text-slate-900">
          <BrandLogo size={32} />
          <span>واریزیار</span>
        </div>
        <div className="w-11" />
      </div>

      {/* Mobile drawer */}
      <dialog
        ref={mobileMenu}
        aria-label="منوی داشبورد"
        className="fixed inset-y-3 end-auto start-3 m-0 h-[calc(100dvh-1.5rem)] max-h-none w-72 max-w-[calc(100%-1.5rem)] overflow-y-auto rounded-3xl bg-white p-0 text-slate-900 shadow-elevated backdrop:bg-slate-900/50 backdrop:backdrop-blur-sm lg:hidden"
        onClick={(event) => {
          if (event.target === event.currentTarget) closeMenu();
        }}
      >
        {SidebarContent}
      </dialog>

      {/* Main workspace */}
      <main className="min-w-0 flex-1 px-4 py-6 sm:px-6 lg:px-8 lg:py-8">
        <div className="mx-auto max-w-6xl">{children}</div>
      </main>
    </div>
  );
}
