import { RefreshCw } from "lucide-react";

import { BrandLogo } from "./BrandLogo";

export function ButtonSpinner({ className = "size-4" }: { className?: string }) {
  return (
    <RefreshCw
      className={`shrink-0 motion-safe:animate-spin ${className}`}
      aria-hidden="true"
    />
  );
}

export function PageLoader({ label = "در حال آماده‌سازی صفحه…" }: { label?: string }) {
  return (
    <div role="status" className="grid min-h-dvh place-items-center bg-slate-50 text-brand-900">
      <div className="flex flex-col items-center gap-5">
        <div className="relative grid size-24 place-items-center rounded-full bg-white shadow-lg shadow-emerald-100">
          <span aria-hidden="true" className="absolute inset-0 rounded-full border-[3px] border-emerald-100 border-t-brand-700 border-r-emerald-400 motion-safe:animate-spin" />
          <BrandLogo size={60} />
        </div>
        <div className="text-center">
          <strong className="text-xl">واریزیار</strong>
          <p className="mt-1 text-sm text-slate-600">{label}</p>
        </div>
      </div>
    </div>
  );
}

function Placeholder({ className }: { className: string }) {
  return <div className={`skeleton-fill rounded-xl ${className}`} />;
}

export function PanelSkeleton({ section }: { section: "dashboard" | "settings" | "deposits" | "simulator" | "webhooks" }) {
  const form = section === "settings" || section === "simulator";
  return (
    <div role="status">
      <span className="sr-only">در حال دریافت اطلاعات…</span>
      <div aria-hidden="true" className="space-y-5">
        {section === "dashboard" && (
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            {[0, 1, 2, 3].map((i) => (
              <div key={i} className="card-surface space-y-4 p-5">
                <Placeholder className="size-12" />
                <Placeholder className="h-3 w-1/2" />
                <Placeholder className="h-6 w-3/4" />
              </div>
            ))}
          </div>
        )}
        {form ? (
          <div className="card-surface space-y-6 p-5">
            <Placeholder className="h-7 w-40" />
            {section === "settings" ? (
              <Placeholder className="aspect-[1.6] w-full max-w-sm" />
            ) : (
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                {Array.from({ length: 8 }, (_, i) => <Placeholder key={i} className="h-12" />)}
              </div>
            )}
            <div className="grid gap-4 sm:grid-cols-2">
              <Placeholder className="h-12" />
              <Placeholder className="h-12" />
            </div>
            <Placeholder className="h-11 w-36" />
          </div>
        ) : (
          <div className="card-surface divide-y divide-slate-100 px-4">
            {Array.from({ length: section === "webhooks" ? 2 : 4 }, (_, i) => (
              <div key={i} className="flex items-center gap-4 py-6">
                <Placeholder className="size-11" />
                <div className="flex-1 space-y-3">
                  <Placeholder className="h-4 w-2/3 max-w-48" />
                  <Placeholder className="h-3 w-1/2 max-w-32" />
                </div>
                <Placeholder className="h-7 w-16 sm:w-28" />
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
