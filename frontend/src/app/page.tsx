import { BankLogo } from "@/components/BankLogo";
import {
  ArrowDown, ArrowLeft, ArrowUp, ArrowUpLeft, Banknote, Check, CircleAlert, Clock3, Code2,
  FlaskConical, GitFork, Hash, Inbox, Landmark, LockKeyhole, MessageSquare, ReceiptText,
  Fingerprint, Coins, Search, RefreshCw, Play, KeyRound, Server, EyeOff, MessagesSquare, ShieldCheck, ShoppingBag, Webhook,
} from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import type { ReactNode } from "react";

import { BrandLogo } from "@/components/BrandLogo";
import { CardArt } from "@/components/CardArt";
import { Faq } from "@/components/landing/Faq";
import { HeroDemo } from "@/components/landing/HeroDemo";
import { Integrations } from "@/components/landing/Integrations";
import { LandingNav } from "@/components/landing/LandingNav";

export const metadata: Metadata = {
  title: "واریزیار | تأیید خودکار پرداخت کارت‌به‌کارت",
  description: "پرداخت‌های کارت‌به‌کارت فروشگاه را با مبلغ یکتا و پیامک بانکی تطبیق دهید و نتیجه را با وبهوک امضاشده در ووکامرس دریافت کنید.",
};

const apiDocs = `${(process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000").replace(/\/+$/, "")}/docs`;
const banks = ["ملی", "ملت", "صادرات", "تجارت", "سپه", "پاسارگاد", "سامان", "بلوبانک"];

function Ltr({ children }: { children: ReactNode }) {
  return <bdi dir="ltr" className="landing-ltr">{children}</bdi>;
}

function SectionTitle({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="mb-6 max-w-2xl sm:mb-8">
      <h2 className="text-2xl font-extrabold leading-snug sm:text-4xl">{title}</h2>
      {children && <p className="mt-3 text-sm leading-8 text-slate-600 sm:text-base">{children}</p>}
    </div>
  );
}

const comparisons = [
  {
    icon: ReceiptText,
    title: "تأیید دستی با رسید",
    items: ["درخواست اسکرین‌شات رسید از مشتری", "ریسک رسید جعلی یا استفاده دوباره از یک رسید", "معطلی مشتری تا بررسی فروشنده", "نبود API رسمی برای کارت‌های شخصی"],
  },
  {
    icon: ShieldCheck,
    title: "تأیید خودکار با واریزیار",
    items: ["مبلغ یکتا به‌عنوان اثر انگشت هر سفارش", "تطبیق خودکار شبانه‌روزی با پیامک بانکی", "رزرو ۲۴ ساعته مبلغ یکتا با کنترل همزمانی دیتابیس", "صف بررسی دستی برای واریزهای نامطمئن"],
  },
];

const steps = [
  { icon: Hash, title: "ساخت مبلغ یکتا", text: "برای هر کارت مقصد، عددی تصادفی از ۱ تا ۹۹۹ تومان به مبلغ سفارش اضافه می‌شود." },
  { icon: Banknote, title: "واریز مشتری", text: "خریدار مبلغ دقیق یا شماره کارت را کپی می‌کند و پیش از پایان مهلت، وجه را مستقیم واریز می‌کند." },
  { icon: MessageSquare, title: "خواندن پیامک بانکی", text: <>پیامک با <Ltr>DeviceToken</Ltr> دریافت می‌شود. مبلغ ریالی و تاریخ شمسی تبدیل می‌شوند و پیامک برداشت و رمز یک‌بارمصرف کنار گذاشته می‌شوند.</> },
  { icon: Webhook, title: "تطبیق و اطلاع به فروشگاه", text: <>واریزیار تطبیق قطعی را با وبهوک <Ltr>HMAC-SHA256</Ltr> اعلام می‌کند و سفارش ووکامرس به <Ltr>Processing</Ltr> می‌رود.</> },
];

const features = [
  { icon: Fingerprint, badge: Check, theme: "unique", title: "یک مبلغ یکتا برای هر سفارش", text: <>قید <code dir="ltr" className="landing-ltr break-all text-xs">UNIQUE(card_id, unique_amount)</code> از تداخل بین فروشگاه‌های متصل به یک کارت جلوگیری می‌کند. مبلغ پس از انقضا تا ۲۴ ساعت رزرو می‌ماند.</>, wide: true },
  { icon: Landmark, badge: Coins, theme: "banks", title: "پشتیبانی از ۸ بانک ایرانی", text: <>نرمال‌سازی رقم‌های فارسی و عربی و تفسیر تاریخ شمسی با منطقه زمانی <Ltr>Asia/Tehran</Ltr>.</>, wide: true, banks: true },
  { icon: MessageSquare, badge: Clock3, theme: "sms", title: "پیامک دیررس تا ۲۴ ساعت", text: "واریز در مهلت سفارش، با زمان خوانا، تا ۲۴ ساعت پس از انقضا قابل تطبیق است." },
  { icon: Inbox, badge: Search, theme: "review", title: "صف بررسی دستی", text: "مبلغ اشتباه، زمان ناخوانا یا چند نامزد به صف می‌رود تا فروشنده آن را تخصیص دهد یا رد کند." },
  { icon: Webhook, badge: RefreshCw, theme: "retry", title: "وبهوک با پنج تلاش مجدد", text: <>امضای <Ltr>HMAC-SHA256</Ltr> و تکرار خودکار بعد از ۱، ۵، ۱۵، ۳۰ و ۶۰ دقیقه در صورت تحویل ناموفق.</> },
  { icon: FlaskConical, badge: Play, theme: "demo", title: "شبیه‌ساز حساب دمو", text: "مسیر پیامک، تطبیق و بررسی دستی را با داده آزمایشی و بدون تراکنش بانکی اجرا کنید." },
];

const security = [
  { icon: Banknote, badge: Check, theme: "retry", title: "واریز مستقیم به فروشنده", text: "وجه مستقیم به کارت فروشنده می‌رسد. واریزیار فقط واریز را با سفارش تطبیق می‌دهد و وجهی دریافت، نگهداری یا جابه‌جا نمی‌کند." },
  { icon: LockKeyhole, badge: KeyRound, theme: "review", title: "رمزنگاری، هش و ماسک", text: <>شماره کارت و راز وبهوک با <Ltr>Fernet</Ltr> رمزنگاری می‌شوند. کلید API و توکن دستگاه به‌صورت هش ذخیره می‌شوند و شماره کارت در لاگ‌ها ماسک می‌شود.</> },
  { icon: MessageSquare, badge: EyeOff, theme: "sms", title: "حریم پیامک بانکی", text: "متن پیامک برای تطبیق و رفع اختلاف نگهداری می‌شود و در اختیار شخص ثالث قرار نمی‌گیرد. فروشنده هر زمان می‌تواند توکن دستگاه را باطل کند." },
  { icon: ShieldCheck, badge: Server, theme: "demo", title: "کلید فروشگاه روی سرور", text: <>کلید API فروشگاه به مرورگر خریدار فرستاده نمی‌شود. پلاگین صحت امضای وبهوک را با مقایسه زمان‌ثابت <code dir="ltr" className="landing-ltr">hash_equals</code> بررسی می‌کند.</> },
];

export default function LandingPage() {
  return (
    <div id="top" className="landing bg-white">
      <a href="#landing-content" className="sr-only focus:not-sr-only focus:fixed focus:z-50 focus:rounded-lg focus:bg-white focus:p-3">رفتن به محتوای اصلی</a>
      <LandingNav />
      <main id="landing-content">
        <section className="landing-hero">
          <div className="landing-wrap grid items-center gap-8 pb-12 pt-9 sm:gap-10 sm:py-16 lg:grid-cols-[minmax(0,0.94fr)_minmax(0,1.06fr)] lg:gap-12 lg:py-20">
            <div className="min-w-0">
              <p className="mb-4 inline-flex items-center gap-2 rounded-full border border-brand-200 bg-white px-3 py-1.5 text-xs font-bold text-brand-800">
                <ShoppingBag className="size-4" aria-hidden="true" /> برای فروشگاه‌های آنلاین و ووکامرس
              </p>
              <h1 className="text-balance text-[2.25rem] font-extrabold leading-[1.35] sm:text-5xl xl:text-[3.55rem]">
                پرداخت کارت‌به‌کارت را <span className="text-brand-700">بدون رسید تأیید کنید</span>
              </h1>
              <p className="mt-5 max-w-lg text-sm leading-8 text-slate-700 sm:text-lg sm:leading-9">
                برای هر سفارش یک مبلغ یکتا بسازید. واریزیار پیامک بانکی را با سفارش تطبیق می‌دهد و تأیید را خودکار به فروشگاه می‌فرستد. وجه مستقیم به کارت شما واریز می‌شود.
              </p>
              <div className="mt-6 flex flex-wrap gap-2.5">
                <a href="#live-demo" className="btn-primary px-3 text-xs sm:px-4 sm:text-sm">اجرای دموی تعاملی <ArrowDown className="size-4" aria-hidden="true" /></a>
                <a href="#how-it-works" className="btn-secondary px-3 text-xs sm:px-4 sm:text-sm">معماری و نحوه عملکرد <ArrowLeft className="size-4" aria-hidden="true" /></a>
              </div>
              <ul className="mt-6 flex flex-wrap gap-x-4 gap-y-2 border-t border-brand-200 pt-4 text-xs font-semibold leading-6 text-slate-700">
                <li className="flex items-center gap-1.5"><Clock3 className="size-4 text-brand-700" aria-hidden="true" /> هدف تأیید زیر ۵ ثانیه پس از دریافت پیامک</li>
                <li className="flex items-center gap-1.5"><ShieldCheck className="size-4 text-brand-700" aria-hidden="true" /> بدون نگهداری وجه</li>
                <li className="flex items-center gap-1.5"><Check className="size-4 text-brand-700" aria-hidden="true" /> ووکامرس <Ltr>HPOS / Blocks</Ltr></li>
              </ul>
            </div>
            <HeroDemo />
          </div>
        </section>

        <section className="landing-wrap landing-section">
          <SectionTitle title="از بررسی رسید تا تطبیق بانکی" />
          <div className="grid gap-4 md:grid-cols-2">
            {comparisons.map(({ icon: Icon, title, items }, index) => (
              <article key={title} className={`feature-card comparison-card ${index ? "feature-banks" : "feature-review"}`}>
                <CardArt icon={Icon} badge={index ? Check : CircleAlert} />
                <h3 className="text-xl font-extrabold">{title}</h3>
                <ul className="space-y-2">
                  {items.map((item) => {
                    const ItemIcon = index ? Check : CircleAlert;
                    return <li key={item} className="flex items-start gap-2.5 text-sm leading-7 text-slate-700"><ItemIcon className={`mt-1 size-4 shrink-0 ${index ? "text-brand-700" : "text-amber-800"}`} aria-hidden="true" />{item}</li>;
                  })}
                </ul>
              </article>
            ))}
          </div>
        </section>

        <section id="how-it-works" className="landing-section border-y border-slate-200 bg-slate-50">
          <div className="landing-wrap">
            <SectionTitle title="تأیید پرداخت در چهار گام" />
            <ol className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              {steps.map(({ icon: Icon, title, text }, index) => (
                <li key={title} className={`feature-card step-card feature-${["demo", "review", "sms", "retry"][index]}`}>
                  <CardArt icon={Icon} badge={["۱", "۲", "۳", "۴"][index]} />
                  <div>
                    <h3 className="text-base font-extrabold">{title}</h3>
                    <p className="mt-2 text-sm leading-7">{text}</p>
                  </div>
                </li>
              ))}
            </ol>
          </div>
        </section>

        <section id="features" className="landing-wrap landing-section">
          <SectionTitle title="امکانات فنی" />
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {features.map(({ icon: Icon, badge: Badge, theme, title, text, wide, banks: showBanks }) => (
              <article key={theme} className={`feature-card feature-${theme} ${wide ? "feature-wide sm:col-span-2" : ""}`}>
                <CardArt icon={Icon} badge={Badge} />
                <div className="min-w-0">
                  <h3 className="text-base font-extrabold leading-7">{title}</h3>
                  <p className="mt-2 text-sm leading-7">{text}</p>
                </div>
                {showBanks && (
                  <ul aria-label="بانک‌های پشتیبانی‌شده" className="col-span-full grid grid-cols-2 gap-1.5 sm:grid-cols-4">
                    {banks.map((bank) => (
                      <li key={bank} className="rounded-lg border border-brand-700/15 bg-white/80 py-1 text-center text-xs font-bold text-brand-900">
                        <BankLogo bank={bank} size={20} /> {bank}
                      </li>
                    ))}
                  </ul>
                )}
              </article>
            ))}
          </div>
        </section>

        <section id="integrations" className="landing-wrap pb-12 sm:pb-20">
          <SectionTitle title="اتصال واریزیار به فروشگاه">با پلاگین ووکامرس یا از طریق <Ltr>REST API</Ltr> پرداخت بسازید و تأیید آن را دریافت کنید.</SectionTitle>
          <Integrations />
        </section>

        <section id="security" className="landing-section landing-security">
          <div className="landing-wrap">
            <div className="mb-7 flex flex-wrap items-center gap-3">
              <ShieldCheck className="size-8 text-emerald-200" aria-hidden="true" />
              <h2 className="text-2xl font-extrabold text-white sm:text-4xl">امنیت و شفافیت حقوقی</h2>
            </div>
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              {security.map(({ icon, badge, theme, title, text }) => (
                <article key={title} className={`feature-card security-card feature-${theme}`}>
                  <CardArt icon={icon} badge={badge} />
                  <div>
                    <h3 className="font-extrabold text-white">{title}</h3>
                    <p className="mt-2 text-sm leading-7">{text}</p>
                  </div>
                </article>
              ))}
            </div>
          </div>
        </section>

        <section id="faq" className="landing-wrap landing-section grid items-start gap-2 lg:grid-cols-[1fr_2fr] lg:gap-8">
          <div className="faq-heading">
            <SectionTitle title="سوالات متداول" />
            <CardArt icon={MessagesSquare} badge={Search} />
          </div>
          <Faq />
        </section>

        <section className="landing-wrap pb-12 sm:pb-20">
          <div className="feature-card feature-banks closing-card">
            <div>
              <h2 className="text-xl font-extrabold sm:text-2xl">یک پرداخت آزمایشی را از ابتدا تا تأیید دنبال کنید</h2>
              <p className="mt-2 text-sm leading-7 text-slate-700">داشبورد دمو، شبیه‌ساز بانکی و صف بررسی دستی را امتحان کنید.</p>
            </div>
            <CardArt icon={ShoppingBag} badge={Play} />
            <div className="flex flex-wrap gap-2.5">
              <Link href="/login" className="btn-primary">ورود به دموی زنده <ArrowUpLeft className="size-4" aria-hidden="true" /></Link>
              <a href={apiDocs} target="_blank" rel="noopener noreferrer" className="btn-secondary"><Code2 className="size-4" aria-hidden="true" /> مشاهده داکیومنت API</a>
            </div>
          </div>
        </section>
      </main>
      <footer className="landing-footer landing-security text-white">
        <div className="landing-wrap">
          <div className="grid grid-cols-2 gap-6 py-9 md:grid-cols-[2fr_1fr_1fr] md:py-12">
            <div className="col-span-full md:col-span-1">
              <a href="#top" className="inline-flex items-center gap-3 rounded-xl text-2xl font-extrabold">
                <BrandLogo size={52} /> واریزیار
              </a>
              <p className="mt-3 max-w-xs text-sm leading-7 text-emerald-50">
                تأیید خودکار پرداخت‌های کارت‌به‌کارت برای فروشگاه‌های آنلاین و ووکامرس
              </p>
            </div>
            <nav aria-label="معرفی محصول">
              <h2>واریزیار</h2>
              <a href="#how-it-works">چطور کار می‌کند؟</a>
              <a href="#features">امکانات</a>
              <a href="#security">امنیت</a>
              <a href="#faq">سوالات متداول</a>
            </nav>
            <nav aria-label="پیوندهای فوتر">
              <h2>فروشندگان</h2>
              <Link href="/login">ورود فروشنده</Link>
              <Link href="/register">ثبت‌نام فروشنده</Link>
              <a href="#integrations">اتصال فروشگاه</a>
              <a href={apiDocs} target="_blank" rel="noopener noreferrer">مستندات <Ltr>API</Ltr></a>
            </nav>
          </div>
          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-white/20 py-5">
            <p className="text-sm leading-7 text-emerald-50">
              <Ltr>BuildUp Challenge</Ltr> · دانشگاه صنعتی نوشیروانی بابل
            </p>
            <div className="flex gap-2">
              <a className="footer-action" href="https://github.com/MHTAHERII/varizyar-" target="_blank" rel="noopener noreferrer">
                <GitFork className="size-4" aria-hidden="true" /> گیت‌هاب
              </a>
              <a className="footer-action" href="#top">
                بازگشت به بالا <ArrowUp className="size-4" aria-hidden="true" />
              </a>
            </div>
          </div>
        </div>
      </footer>
    </div>
  );
}
