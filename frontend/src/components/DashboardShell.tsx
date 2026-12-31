"use client";

import {
  FlaskConical,
  Inbox,
  LayoutDashboard,
  LogOut,
  Menu,
  Settings,
  ShieldCheck,
  X,
} from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";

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
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  useEffect(() => {
    if (!loading && !seller) {
      router.replace("/login");
    }
  }, [loading, seller, router]);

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
      href: "/",
      label: "پرداخت‌ها و آمار",
      icon: LayoutDashboard,
      badge: null as number | null,
      tag: null as string | null,
    },
    {
      href: "/deposits",
      label: "صف بررسی دستی",
      icon: Inbox,
      badge: unmatchedCount > 0 ? unmatchedCount : null,
      tag: null as string | null,
    },
    {
      href: "/settings",
      label: "کارت، فروشگاه و کلیدها",
      icon: Settings,
      badge: null as number | null,
      tag: null as string | null,
    },
    ...(seller.is_demo
      ? [
          {
            href: "/simulator",
            label: "شبیه‌ساز بانک",
            icon: FlaskConical,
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
    <div className="flex h-full flex-col">
      {/* Brand header */}
      <div className="flex items-center justify-between border-b border-slate-100 px-5 py-5">
        <Link href="/" className="flex items-center gap-3" onClick={() => setMobileMenuOpen(false)}>
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-brand-700 text-white shadow-sm">
            <ShieldCheck className="h-5 w-5" aria-hidden="true" />
          </div>
          <div>
            <div className="text-base font-extrabold tracking-tight text-slate-900">واریزیار</div>
            <div className="text-xs text-slate-500">تأیید خودکار کارت‌به‌کارت</div>
          </div>
        </Link>
        <button
          type="button"
          onClick={() => setMobileMenuOpen(false)}
          aria-label="بستن منو"
          className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 lg:hidden"
        >
          <X className="h-5 w-5" aria-hidden="true" />
        </button>
      </div>

      {/* Navigation */}
      <nav aria-label="منوی اصلی" className="flex-1 space-y-1.5 px-3 py-4">
        {navItems.map((item) => {
          const isActive =
            item.href === "/" ? pathname === "/" : pathname.startsWith(item.href);
          const Icon = item.icon;
          return (
            <Link
              key={item.href}
              href={item.href}
              onClick={() => setMobileMenuOpen(false)}
              className={`flex items-center justify-between rounded-xl px-3.5 py-2.5 text-sm font-medium transition-colors ${
                isActive
                  ? "bg-brand-50 font-semibold text-brand-800"
                  : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
              }`}
            >
              <span className="flex items-center gap-3">
                <Icon
                  className={`h-4 w-4 ${isActive ? "text-brand-700" : "text-slate-400"}`}
                  aria-hidden="true"
                />
                <span>{item.label}</span>
              </span>
              {item.badge !== null && (
                <span className="tabular-fa rounded-full bg-orange-600 px-2 py-0.5 text-xs font-bold text-white">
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
      </nav>

      {/* Seller footer */}
      <div className="border-t border-slate-100 p-4">
        <div className="mb-3 rounded-xl bg-slate-50 px-3.5 py-2.5">
          <div className="flex items-center justify-between">
            <span className="text-xs text-slate-500">حساب فروشنده</span>
            {seller.is_demo && (
              <span className="rounded-md bg-emerald-100 px-1.5 py-0.5 text-[10px] font-bold text-emerald-800">
                حساب دمو
              </span>
            )}
          </div>
          <div className="tabular-fa mt-1 font-mono text-sm font-semibold text-slate-800" dir="ltr">
            {seller.mobile}
          </div>
        </div>
        <button
          type="button"
          onClick={handleLogout}
          className="flex w-full items-center justify-center gap-2 rounded-xl border border-slate-200 px-3 py-2 text-sm font-medium text-slate-600 hover:bg-rose-50 hover:border-rose-200 hover:text-rose-700"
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
      <aside className="hidden w-64 shrink-0 border-l border-slate-200/80 bg-white lg:block">
        <div className="sticky top-0 h-screen">{SidebarContent}</div>
      </aside>

      {/* Mobile header */}
      <div className="sticky top-0 z-30 flex items-center justify-between border-b border-slate-200 bg-white px-4 py-3 lg:hidden">
        <button
          type="button"
          onClick={() => setMobileMenuOpen(true)}
          aria-label="باز کردن منو"
          className="rounded-lg p-2 text-slate-700 hover:bg-slate-100"
        >
          <Menu className="h-5 w-5" aria-hidden="true" />
        </button>
        <div className="flex items-center gap-2 font-bold text-slate-900">
          <ShieldCheck className="h-5 w-5 text-brand-700" aria-hidden="true" />
          <span>واریزیار</span>
        </div>
        <div className="w-9" />
      </div>

      {/* Mobile drawer */}
      {mobileMenuOpen && (
        <div
          className="fixed inset-0 z-40 bg-slate-900/50 lg:hidden"
          onClick={() => setMobileMenuOpen(false)}
        >
          <div
            className="fixed inset-y-0 right-0 w-72 bg-white shadow-elevated"
            onClick={(e) => e.stopPropagation()}
          >
            {SidebarContent}
          </div>
        </div>
      )}

      {/* Main workspace */}
      <main className="min-w-0 flex-1 px-4 py-6 sm:px-6 lg:px-8 lg:py-8">
        <div className="mx-auto max-w-6xl">{children}</div>
      </main>
    </div>
  );
}
