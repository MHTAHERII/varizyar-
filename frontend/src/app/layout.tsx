import type { Metadata } from "next";
import { Vazirmatn } from "next/font/google";
import type { ReactNode } from "react";

import { AuthProvider } from "@/components/AuthProvider";
import "./globals.css";

const vazirmatn = Vazirmatn({
  subsets: ["arabic", "latin"],
  weight: ["400", "500", "600", "700", "800"],
  variable: "--font-vazirmatn",
  display: "swap",
});

export const metadata: Metadata = {
  title: "واریزیار | داشبورد تأیید خودکار پرداخت کارت‌به‌کارت",
  description:
    "سرویس تأیید خودکار پرداخت‌های کارت‌به‌کارت فروشگاه‌های آنلاین و ووکامرس با مبلغ یکتا و وبهوک امضاشده",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html data-scroll-behavior="smooth" lang="fa" dir="rtl" className={vazirmatn.variable}>
      <body className="font-sans">
        <AuthProvider>{children}</AuthProvider>
      </body>
    </html>
  );
}
