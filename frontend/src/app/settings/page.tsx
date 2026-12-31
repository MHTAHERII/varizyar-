"use client";

import { ButtonSpinner, PanelSkeleton } from "@/components/Loading";
import { BankCardFace } from "@/components/BankCardFace";
import { BankLogo } from "@/components/BankLogo";
import { CardSelect } from "@/components/CardSelect";
import {
  CheckCircle2,
  CreditCard,
  Eye,
  EyeOff,
  KeyRound,
  LockKeyhole,
  MessageSquare,
  Pencil,
  Plus,
  RefreshCw,
  ShieldAlert,
  Smartphone,
  Store as StoreIcon,
  Trash2,
} from "lucide-react";
import { useCallback, useEffect, useState, type FormEvent, type ReactNode } from "react";

import { CopyButton } from "@/components/CopyButton";
import { useAuth } from "@/components/AuthProvider";
import { CardArt } from "@/components/CardArt";
import { DashboardShell } from "@/components/DashboardShell";
import { Modal } from "@/components/Modal";
import { ErrorAlert, extractErrorInfo, useToast } from "@/components/ToastProvider";
import { detectBank } from "@/lib/card";
import { api } from "@/lib/api";
import {
  formatJalaliShort,
  formatNumberFa,
  toAsciiDigits,
} from "@/lib/format";
import type { CardSummary, DeviceToken, Store } from "@/lib/types";

interface SecretRevealPayload {
  title: string;
  warning: string;
  items: { label: string; value: string }[];
}

export default function SettingsPage() {
  const { seller } = useAuth();
  const toast = useToast();
  const [cards, setCards] = useState<CardSummary[]>([]);
  const [stores, setStores] = useState<Store[]>([]);
  const [tokens, setTokens] = useState<DeviceToken[]>([]);
  const [revealedCards, setRevealedCards] = useState<Record<string, string>>({});
  const [revealingCardId, setRevealingCardId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  // Add card form
  const [cardNumber, setCardNumber] = useState("");
  const [holderName, setHolderName] = useState("");
  const digits = toAsciiDigits(cardNumber).replace(/[\s-]/g, "");
  const bank = detectBank(digits);
  const numberError = /\D/.test(digits) || digits.length > 16
    ? "شماره کارت باید ۱۶ رقم باشد."
    : digits.length >= 6 && !bank ? "بانک شناسایی نشد. شماره کارت را بررسی کنید." : "";
  const [savingCard, setSavingCard] = useState(false);

  const [editingCard, setEditingCard] = useState<CardSummary | null>(null);
  const [updatingCard, setUpdatingCard] = useState(false);
  const [cardEditError, setCardEditError] = useState<string | null>(null);
  const [cardEditErrorCode, setCardEditErrorCode] = useState<number | undefined>(undefined);

  // Add store form
  const [storeName, setStoreName] = useState("");
  const [storeCardId, setStoreCardId] = useState("");
  const [webhookUrl, setWebhookUrl] = useState("");
  const [expiryMinutes, setExpiryMinutes] = useState("30");
  const [savingStore, setSavingStore] = useState(false);

  // Edit store modal
  const [editingStore, setEditingStore] = useState<Store | null>(null);
  const [editStoreName, setEditStoreName] = useState("");
  const [editStoreCardId, setEditStoreCardId] = useState("");
  const [editWebhookUrl, setEditWebhookUrl] = useState("");
  const [editExpiryMinutes, setEditExpiryMinutes] = useState("30");
  const [updatingStore, setUpdatingStore] = useState(false);
  const [storeEditError, setStoreEditError] = useState<string | null>(null);
  const [storeEditErrorCode, setStoreEditErrorCode] = useState<number | undefined>(undefined);

  // Add device token form
  const [deviceName, setDeviceName] = useState("گوشی فروشنده");
  const [savingToken, setSavingToken] = useState(false);

  // One-time secret reveal modal (FR-03, FR-08)
  const [secretReveal, setSecretReveal] = useState<SecretRevealPayload | null>(null);

  // Destructive confirmation modal
  const [confirmAction, setConfirmAction] = useState<{
    title: ReactNode;
    description: string;
    confirmLabel: string;
    run: () => Promise<void>;
  } | null>(null);
  const [confirmBusy, setConfirmBusy] = useState(false);
  const [confirmError, setConfirmError] = useState<string | null>(null);
  const [confirmErrorCode, setConfirmErrorCode] = useState<number | undefined>(undefined);

  function openConfirm(action: NonNullable<typeof confirmAction>) {
    setConfirmError(null);
    setConfirmErrorCode(undefined);
    setConfirmAction(action);
  }

  function closeConfirm() {
    if (confirmBusy) return;
    setConfirmError(null);
    setConfirmErrorCode(undefined);
    setConfirmAction(null);
  }

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [c, s, t] = await Promise.all([
        api.listCards(),
        api.listStores(),
        api.listDeviceTokens(),
      ]);
      setCards(c);
      setStores(s);
      setTokens(t);
      setStoreCardId((previous) => c.some((card) => card.id === previous) ? previous : c[0]?.id ?? "");
    } catch (err) {
      setError(toast.showError(err, "خطا در بارگذاری تنظیمات"));
    } finally {
      setLoading(false);
    }
  }, [toast]);

  useEffect(() => {
    if (seller) void loadAll();
  }, [loadAll, seller]);

  async function toggleRevealCard(cardId: string) {
    if (revealedCards[cardId]) {
      setRevealedCards((prev) => {
        const next = { ...prev };
        delete next[cardId];
        return next;
      });
      return;
    }
    setRevealingCardId(cardId);
    try {
      const detail = await api.getCard(cardId);
      setRevealedCards((prev) => ({ ...prev, [cardId]: detail.card_number }));
    } catch (err) {
      setError(toast.showError(err, "خطا در دریافت شماره کارت"));
    } finally {
      setRevealingCardId(null);
    }
  }

  async function handleAddCard(e: FormEvent) {
    e.preventDefault();
    if (savingCard || numberError || digits.length !== 16 || holderName.trim().length < 2) return;
    setSavingCard(true);
    setError(null);
    setNotice(null);
    try {
      await api.createCard({ card_number: digits, holder_name: holderName.trim() });
      setCardNumber("");
      setHolderName("");
      const msg = "کارت مقصد با اعتبارسنجی Luhn و رمزنگاری با موفقیت ثبت شد.";
      setNotice(msg);
      toast.showSuccess(msg);
      await loadAll();
    } catch (err) {
      setError(toast.showError(err, "ثبت کارت ناموفق بود"));
    } finally {
      setSavingCard(false);
    }
  }

  async function handleUpdateCard(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!editingCard || updatingCard) return;
    const form = new FormData(event.currentTarget);
    const holderName = String(form.get("holder_name")).trim();
    if (holderName.length < 2) {
      setCardEditError("نام صاحب کارت باید دست‌کم دو کاراکتر داشته باشد.");
      setCardEditErrorCode(undefined);
      return;
    }

    setUpdatingCard(true);
    setCardEditError(null);
    setCardEditErrorCode(undefined);
    setNotice(null);
    try {
      const updated = await api.updateCard(editingCard.id, { holder_name: holderName });
      setCards((current) => current.map((card) => card.id === updated.id
        ? { ...card, holder_name: updated.holder_name }
        : card));
      setEditingCard(null);
      const msg = "اطلاعات کارت به‌روزرسانی شد.";
      setNotice(msg);
      toast.showSuccess(msg);
    } catch (err) {
      const info = extractErrorInfo(err, "به‌روزرسانی کارت ناموفق بود.");
      setCardEditError(info.message);
      setCardEditErrorCode(info.code);
      toast.showError(err, "به‌روزرسانی کارت ناموفق بود.");
    } finally {
      setUpdatingCard(false);
    }
  }

  async function handleCreateStore(e: FormEvent) {
    e.preventDefault();
    if (!storeCardId) {
      const msg = "ابتدا حداقل یک کارت مقصد ثبت کنید";
      setError(msg);
      toast.showWarning(msg);
      return;
    }
    setSavingStore(true);
    setError(null);
    try {
      const created = await api.createStore({
        name: storeName,
        card_id: storeCardId,
        webhook_url: webhookUrl.trim() || null,
        expiry_minutes: Number(toAsciiDigits(expiryMinutes)) || 30,
      });
      setStoreName("");
      setWebhookUrl("");
      setExpiryMinutes("30");
      toast.showSuccess(`فروشگاه «${created.name}» با موفقیت ایجاد شد.`);
      setSecretReveal({
        title: `کلیدهای فروشگاه «${created.name}»`,
        warning:
          "کلید API فقط همین یک‌بار نمایش داده می‌شود و در سرور به صورت هش ذخیره شده است. همین الان آن را در تنظیمات پلاگین ووکامرس ذخیره کنید.",
        items: [
          { label: "کلید API فروشگاه (X-API-Key)", value: created.api_key },
          { label: "راز امضای وبهوک (Webhook Secret)", value: created.webhook_secret },
        ],
      });
      await loadAll();
    } catch (err) {
      setError(toast.showError(err, "ساخت فروشگاه ناموفق بود"));
    } finally {
      setSavingStore(false);
    }
  }

  function openEditStore(store: Store) {
    setStoreEditError(null);
    setStoreEditErrorCode(undefined);
    setEditingStore(store);
    setEditStoreName(store.name);
    setEditStoreCardId(store.card_id);
    setEditWebhookUrl(store.webhook_url || "");
    setEditExpiryMinutes(String(store.expiry_minutes));
  }

  async function handleUpdateStore(e: FormEvent) {
    e.preventDefault();
    if (!editingStore) return;
    setUpdatingStore(true);
    setError(null);
    setStoreEditError(null);
    setStoreEditErrorCode(undefined);
    try {
      await api.updateStore(editingStore.id, {
        name: editStoreName.trim(),
        card_id: editStoreCardId,
        webhook_url: editWebhookUrl.trim(),
        expiry_minutes: Number(toAsciiDigits(editExpiryMinutes)) || 30,
      });
      setEditingStore(null);
      const msg = "تنظیمات فروشگاه بروزرسانی شد.";
      setNotice(msg);
      toast.showSuccess(msg);
      await loadAll();
    } catch (err) {
      const info = extractErrorInfo(err, "بروزرسانی فروشگاه ناموفق بود");
      setStoreEditError(info.message);
      setStoreEditErrorCode(info.code);
      toast.showError(err, "بروزرسانی فروشگاه ناموفق بود");
    } finally {
      setUpdatingStore(false);
    }
  }

  async function handleCreateToken(e: FormEvent) {
    e.preventDefault();
    setSavingToken(true);
    setError(null);
    try {
      const created = await api.createDeviceToken(deviceName);
      setDeviceName("گوشی فروشنده");
      toast.showSuccess(`توکن دستگاه «${created.name}» با موفقیت تولید شد.`);
      setSecretReveal({
        title: `توکن دستگاه «${created.name}»`,
        warning:
          "این توکن مخصوص ارسال پیامک به /api/v1/sms/ingest است و فقط همین یک‌بار نمایش داده می‌شود.",
        items: [{ label: "توکن دستگاه (X-Device-Token)", value: created.token }],
      });
      await loadAll();
    } catch (err) {
      setError(toast.showError(err, "ساخت توکن دستگاه ناموفق بود"));
    } finally {
      setSavingToken(false);
    }
  }

  async function executeConfirmAction() {
    if (!confirmAction) return;
    setConfirmBusy(true);
    setError(null);
    setConfirmError(null);
    setConfirmErrorCode(undefined);
    try {
      await confirmAction.run();
      setConfirmAction(null);
    } catch (err) {
      const info = extractErrorInfo(err, "عملیات ناموفق بود");
      setConfirmError(info.message);
      setConfirmErrorCode(info.code);
      toast.showError(err, "عملیات ناموفق بود");
    } finally {
      setConfirmBusy(false);
    }
  }

  return (
    <DashboardShell>
      <div className="mb-6">
        <h1 className="text-2xl font-extrabold text-slate-900">تنظیمات کارت، فروشگاه و کلیدها</h1>
        <p className="mt-1 text-sm text-slate-500">
          پیکربندی کارت مقصد، فروشگاه‌های متصل به ووکامرس، آدرس وبهوک و توکن دستگاه خواندن پیامک
        </p>
      </div>

      {notice && (
        <div
          role="status"
          className="mb-5 flex items-center gap-2 rounded-2xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm font-medium text-emerald-800"
        >
          <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{notice}</span>
        </div>
      )}

      {error && (
        <ErrorAlert
          message={error}
          onDismiss={() => setError(null)}
          className="mb-5"
        />
      )}

      {loading ? (
        <PanelSkeleton section="settings" />
      ) : (
        <div className="space-y-8">
          {/* SECTION 1: CARDS */}
          <section className="dashboard-panel feature-retry p-4 sm:p-6">
            <div className="mb-5 flex items-center gap-2.5 border-b border-slate-100 pb-4">
              <CardArt icon={CreditCard} badge={LockKeyhole} />
              <div>
                <h2 className="text-lg font-bold text-slate-900">کارت‌های مقصد</h2>
                <p className="text-xs text-slate-500">
                  شماره کارت با الگوریتم Luhn اعتبارسنجی و به صورت رمزنگاری‌شده ذخیره می‌شود
                </p>
              </div>
            </div>

            <div className="mb-6 grid grid-cols-[repeat(auto-fit,minmax(min(100%,18rem),1fr))] items-start gap-5">
              {cards.map((card) => {
                const fullNum = revealedCards[card.id];
                return (
                  <article key={card.id} className="destination-card">
                    <BankCardFace card={card} number={fullNum} />
                    <div className="bank-actions">
                    <button
                      type="button"
                      aria-label="ویرایش کارت"
                      onClick={() => {
                        setCardEditError(null);
                        setCardEditErrorCode(undefined);
                        setEditingCard(card);
                      }}
                      className="hover:bg-slate-50 hover:text-brand-800"
                    >
                      <Pencil className="size-4" aria-hidden="true" /> ویرایش
                    </button>
                    <button
                      type="button"
                      disabled={revealingCardId === card.id}
                      aria-busy={revealingCardId === card.id}
                      onClick={() => void toggleRevealCard(card.id)}
                      aria-label={fullNum ? "مخفی کردن شماره کارت" : "نمایش شماره کامل کارت"}
                      className="hover:bg-slate-50 hover:text-brand-800 disabled:opacity-60"
                    >
                      {revealingCardId === card.id ? (
                        <ButtonSpinner />
                      ) : fullNum ? (
                        <EyeOff className="h-4 w-4" aria-hidden="true" />
                      ) : (
                        <Eye className="h-4 w-4" aria-hidden="true" />
                      )}
                      {revealingCardId === card.id ? "در حال نمایش..." : fullNum ? "پنهان" : "نمایش"}
                    </button>
                    <button
                      type="button"
                      aria-label="حذف کارت"
                      onClick={() =>
                        openConfirm({
                          title: <>حذف کارت <bdi dir="ltr" className="inline-block font-mono">****{card.last4}</bdi></>,
                          description:
                            "اگر این کارت به فروشگاهی متصل نباشد برای همیشه حذف می‌شود.",
                          confirmLabel: "حذف کارت",
                          run: async () => {
                            await api.deleteCard(card.id);
                            const msg = "کارت با موفقیت حذف شد.";
                            setNotice(msg);
                            toast.showSuccess(msg);
                            await loadAll();
                          },
                        })
                      }
                      className="text-rose-700 hover:bg-rose-50"
                    >
                      <Trash2 className="h-4 w-4" aria-hidden="true" /> حذف
                    </button>
                    </div>
                  </article>
                );
              })}
            </div>

            <form
              onSubmit={handleAddCard}
              className="grid gap-4 rounded-2xl border border-brand-200 bg-brand-50/50 p-4 sm:grid-cols-2"
            >
              <div className="min-w-0">
                <label htmlFor="card-number" className="text-sm font-semibold text-slate-800">شماره کارت (۱۶ رقم)</label>
                <input
                  id="card-number"
                  dir="ltr"
                  inputMode="numeric"
                  autoComplete="off"
                  required
                  disabled={savingCard}
                  placeholder="0000 0000 0000 0000"
                  value={cardNumber}
                  onChange={(e) => setCardNumber(toAsciiDigits(e.target.value))}
                  aria-describedby="bank-preview"
                  aria-invalid={Boolean(numberError)}
                  className="input-field mt-1.5 text-left font-mono tracking-wider"
                />
                <div id="bank-preview" aria-live="polite" className="mt-2 text-xs">
                  {numberError ? (
                    <span className="text-rose-800">{numberError}</span>
                  ) : bank ? (
                    <span className="inline-flex items-center gap-2 rounded-xl border border-brand-200 bg-white px-3 py-1.5 font-bold text-brand-800">
                      <BankLogo bank={bank} size={26} />
                      بانک {bank}
                      {digits.length === 16 && <bdi dir="ltr" className="inline-block font-mono">****{digits.slice(-4)}</bdi>}
                    </span>
                  ) : (
                    <span className="text-slate-600">با وارد کردن ۶ رقم اول، نام بانک نمایش داده می‌شود.</span>
                  )}
                </div>
              </div>
              <label className="min-w-0 text-sm font-semibold text-slate-800">
                نام صاحب کارت
                <input
                  required
                  minLength={2}
                  maxLength={120}
                  disabled={savingCard}
                  placeholder="مثلاً علی محمدی"
                  value={holderName}
                  onChange={(e) => setHolderName(e.target.value)}
                  className="input-field mt-1.5 font-normal"
                />
              </label>
              <button
                type="submit"
                disabled={savingCard || Boolean(numberError) || digits.length !== 16 || holderName.trim().length < 2}
                aria-busy={savingCard}
                className="btn-primary sm:col-span-2 sm:justify-self-start"
              >
                {savingCard ? <ButtonSpinner /> : <Plus className="h-4 w-4" aria-hidden="true" />}
                <span>{savingCard ? "در حال ثبت..." : "افزودن کارت مقصد"}</span>
              </button>
            </form>
          </section>

          {/* SECTION 2: STORES */}
          <section className="dashboard-panel feature-demo p-4 sm:p-6">
            <div className="mb-5 flex items-center gap-2.5 border-b border-slate-100 pb-4">
              <CardArt icon={StoreIcon} badge={KeyRound} />
              <div>
                <h2 className="text-lg font-bold text-slate-900">فروشگاه‌ها، API Key و وبهوک</h2>
                <p className="text-xs text-slate-500">
                  تنظیم کارت مقصد، زمان انقضای پرداخت، آدرس وبهوک و بازتولید کلیدها
                </p>
              </div>
            </div>

            <div className="mb-6 space-y-3">
              {stores.map((store) => {
                const card = cards.find((c) => c.id === store.card_id);
                return (
                  <div
                    key={store.id}
                    className="rounded-xl border border-slate-200 bg-slate-50/70 p-4"
                  >
                    <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                      <div>
                        <div className="text-base font-bold text-slate-900">{store.name}</div>
                        <div className="tabular-fa mt-1 flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-600">
                          <span>
                            کارت متصل:{" "}
                            {card ? (
                              <>
                                <BankLogo bank={card.bank} size={18} /> {card.bank}{" "}
                                <span dir="ltr" className="inline-block font-mono">
                                  (****{card.last4})
                                </span>
                              </>
                            ) : (
                              store.card_id
                            )}
                          </span>
                          <span>مهلت پرداخت: {formatNumberFa(store.expiry_minutes)} دقیقه</span>
                          <span>
                            کلید API:{" "}
                            <code
                              className="inline-block rounded bg-white px-1.5 py-0.5 font-mono"
                              dir="ltr"
                            >
                              {store.api_key_prefix}
                            </code>
                          </span>
                          <span>
                            راز وبهوک:{" "}
                            <code
                              className="inline-block rounded bg-white px-1.5 py-0.5 font-mono"
                              dir="ltr"
                            >
                              {store.webhook_secret_masked}
                            </code>
                          </span>
                        </div>
                        <div className="mt-1.5 text-xs text-slate-500">
                          آدرس وبهوک:{" "}
                          <span dir="ltr" className="inline-block break-all font-mono text-slate-700">
                            {store.webhook_url || "تنظیم نشده"}
                          </span>
                        </div>
                      </div>

                      <div className="flex flex-wrap gap-2">
                        <button
                          type="button"
                          onClick={() => openEditStore(store)}
                          className="btn-secondary px-3 py-1.5 text-xs"
                        >
                          ویرایش تنظیمات
                        </button>
                        <button
                          type="button"
                          onClick={() =>
                            openConfirm({
                              title: `بازتولید کلید API برای «${store.name}»`,
                              description:
                                "کلید API قبلی فوراً از کار می‌افتد و باید کلید جدید را در ووکامرس وارد کنید.",
                              confirmLabel: "بازتولید کلید API",
                              run: async () => {
                                const res = await api.regenerateApiKey(store.id);
                                toast.showSuccess(`کلید API فروشگاه «${store.name}» بازتولید شد.`);
                                setSecretReveal({
                                  title: `کلید API جدید «${store.name}»`,
                                  warning: "کلید قبلی باطل شد. کلید جدید فقط همین یک‌بار نمایش داده می‌شود.",
                                  items: [{ label: "کلید API جدید", value: res.api_key }],
                                });
                                await loadAll();
                              },
                            })
                          }
                          className="btn-secondary px-3 py-1.5 text-xs"
                        >
                          <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                          <span>بازتولید API Key</span>
                        </button>
                        <button
                          type="button"
                          onClick={() =>
                            openConfirm({
                              title: `بازتولید راز وبهوک برای «${store.name}»`,
                              description:
                                "امضای HMAC وبهوک‌های بعدی با راز جدید تولید می‌شود و باید در ووکامرس بروزرسانی شود.",
                              confirmLabel: "بازتولید راز وبهوک",
                              run: async () => {
                                const res = await api.regenerateWebhookSecret(store.id);
                                toast.showSuccess(`راز وبهوک فروشگاه «${store.name}» بازتولید شد.`);
                                setSecretReveal({
                                  title: `راز وبهوک جدید «${store.name}»`,
                                  warning: "راز وبهوک جدید را در تنظیمات پلاگین ووکامرس جایگزین کنید.",
                                  items: [{ label: "راز وبهوک جدید", value: res.webhook_secret }],
                                });
                                await loadAll();
                              },
                            })
                          }
                          className="btn-secondary px-3 py-1.5 text-xs"
                        >
                          <KeyRound className="h-3.5 w-3.5" aria-hidden="true" />
                          <span>بازتولید راز وبهوک</span>
                        </button>
                        <button
                          type="button"
                          onClick={() =>
                            openConfirm({
                              title: `حذف فروشگاه «${store.name}»`,
                              description:
                                "اگر برای این فروشگاه سابقه پرداخت ثبت نشده باشد، فروشگاه و کلیدهای آن برای همیشه حذف می‌شوند.",
                              confirmLabel: "حذف فروشگاه",
                              run: async () => {
                                await api.deleteStore(store.id);
                                const msg = `فروشگاه «${store.name}» با موفقیت حذف شد.`;
                                setNotice(msg);
                                toast.showSuccess(msg);
                                await loadAll();
                              },
                            })
                          }
                          className="btn-danger px-3 py-1.5 text-xs"
                        >
                          <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                          <span>حذف فروشگاه</span>
                        </button>
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>

            <form
              onSubmit={handleCreateStore}
              className="grid gap-3 rounded-xl border border-slate-200/80 bg-slate-50/40 p-4 sm:grid-cols-2 lg:grid-cols-3"
            >
              <input
                type="text"
                required
                placeholder="نام فروشگاه (مثلاً فروشگاه اصلی)"
                value={storeName}
                onChange={(e) => setStoreName(e.target.value)}
                className="input-field"
              />
              <CardSelect
                value={storeCardId}
                onChange={(e) => setStoreCardId(e.target.value)}
                required
                aria-label="کارت مقصد فروشگاه"
                cards={cards}
              >
                <option value="" disabled>انتخاب کارت مقصد...</option>
              </CardSelect>
              <input
                type="number"
                min={5}
                max={1440}
                value={expiryMinutes}
                onChange={(e) => setExpiryMinutes(e.target.value)}
                placeholder="مهلت پرداخت (دقیقه)"
                aria-label="مدت انقضای پرداخت به دقیقه"
                className="input-field"
              />
              <input
                type="url"
                dir="ltr"
                placeholder="https://shop.ir/?wc-api=varizyar"
                value={webhookUrl}
                onChange={(e) => setWebhookUrl(e.target.value)}
                className="input-field font-mono text-left sm:col-span-2"
              />
              <button
                type="submit"
                disabled={savingStore || cards.length === 0}
                aria-busy={savingStore}
                className="btn-primary"
              >
                {savingStore ? <ButtonSpinner /> : <Plus className="h-4 w-4" aria-hidden="true" />}
                <span>{savingStore ? "در حال ساخت..." : "ایجاد فروشگاه"}</span>
              </button>
            </form>
          </section>

          {/* SECTION 3: DEVICE TOKENS */}
          <section className="dashboard-panel feature-sms p-4 sm:p-6">
            <div className="mb-5 flex items-center gap-2.5 border-b border-slate-100 pb-4">
              <CardArt icon={Smartphone} badge={MessageSquare} />
              <div>
                <h2 className="text-lg font-bold text-slate-900">توکن دستگاه دریافت پیامک</h2>
                <p className="text-xs text-slate-500">
                  توکن جداگانه و قابل ابطال برای ارسال پیامک بانکی به{" "}
                  <code dir="ltr" className="inline-block rounded bg-slate-100 px-1.5 py-0.5 font-mono text-slate-700">
                    /api/v1/sms/ingest
                  </code>
                </p>
              </div>
            </div>

            <div className="mb-5 space-y-2.5">
              {tokens.map((tok) => (
                <div
                  key={tok.id}
                  className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-slate-50/70 px-4 py-3 text-sm"
                >
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-semibold text-slate-900">{tok.name}</span>
                      <span
                        className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${
                          tok.is_active
                            ? "bg-emerald-50 text-emerald-800"
                            : "bg-slate-200 text-slate-600"
                        }`}
                      >
                        {tok.is_active ? "فعال" : "ابطال‌شده"}
                      </span>
                    </div>
                    <div className="tabular-fa mt-1 text-xs text-slate-500">
                      پیشوند:{" "}
                      <code className="inline-block break-all font-mono text-slate-700" dir="ltr">
                        {tok.token_prefix}
                      </code>{" "}
                      · ایجاد: {formatJalaliShort(tok.created_at)}
                    </div>
                  </div>
                  {tok.is_active && (
                    <div className="flex flex-wrap gap-2">
                      <button
                        type="button"
                        onClick={() =>
                          openConfirm({
                            title: `بازتولید توکن «${tok.name}»`,
                            description:
                              "توکن فعلی فوراً باطل و یک توکن جدید جایگزین آن می‌شود. توکن جدید فقط یک‌بار نمایش داده می‌شود.",
                            confirmLabel: "بازتولید توکن",
                            run: async () => {
                              const res = await api.regenerateDeviceToken(tok.id);
                              toast.showSuccess(`توکن دستگاه «${res.name}» بازتولید شد.`);
                              setSecretReveal({
                                title: `توکن جدید دستگاه «${res.name}»`,
                                warning:
                                  "توکن قبلی باطل شد. این توکن جدید مخصوص ارسال پیامک به /api/v1/sms/ingest است و فقط همین یک‌بار نمایش داده می‌شود.",
                                items: [{ label: "توکن دستگاه جدید (X-Device-Token)", value: res.token }],
                              });
                              await loadAll();
                            },
                          })
                        }
                        className="btn-secondary px-3 py-1.5 text-xs"
                      >
                        <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                        <span>بازتولید توکن</span>
                      </button>
                      <button
                        type="button"
                        onClick={() =>
                          openConfirm({
                            title: `ابطال توکن «${tok.name}»`,
                            description:
                              "پس از ابطال، دستگاه متصل با این توکن دیگر نمی‌تواند پیامک ارسال کند.",
                            confirmLabel: "ابطال توکن",
                            run: async () => {
                              await api.revokeDeviceToken(tok.id);
                              const msg = "توکن دستگاه با موفقیت ابطال شد.";
                              setNotice(msg);
                              toast.showSuccess(msg);
                              await loadAll();
                            },
                          })
                        }
                        className="btn-danger px-3 py-1.5 text-xs"
                      >
                        ابطال توکن
                      </button>
                    </div>
                  )}
                </div>
              ))}
            </div>

            <form
              onSubmit={handleCreateToken}
              className="flex flex-col gap-3 rounded-xl border border-slate-200/80 bg-slate-50/40 p-4 sm:flex-row"
            >
              <input
                type="text"
                required
                placeholder="نام دستگاه (مثلاً گوشی سامسونگ فروشگاه)"
                value={deviceName}
                onChange={(e) => setDeviceName(e.target.value)}
                className="input-field flex-1"
              />
              <button type="submit" disabled={savingToken} aria-busy={savingToken} className="btn-primary shrink-0">
                {savingToken ? <ButtonSpinner /> : <Plus className="h-4 w-4" aria-hidden="true" />}
                <span>{savingToken ? "در حال ساخت..." : "تولید توکن دستگاه جدید"}</span>
              </button>
            </form>
          </section>
        </div>
      )}

      <Modal
        open={editingCard !== null}
        onClose={() => {
          if (updatingCard) return;
          setEditingCard(null);
          setCardEditError(null);
          setCardEditErrorCode(undefined);
        }}
        title="ویرایش کارت مقصد"
        error={cardEditError}
        errorCode={cardEditErrorCode}
        onDismissError={() => {
          setCardEditError(null);
          setCardEditErrorCode(undefined);
        }}
      >
        {editingCard && (
          <form onSubmit={handleUpdateCard} className="space-y-4">
            <p className="text-sm text-slate-600">
              <BankLogo bank={editingCard.bank} /> بانک {editingCard.bank} · کارت <bdi dir="ltr" className="inline-block font-mono">{editingCard.masked_card_number}</bdi>
            </p>
            <fieldset disabled={updatingCard} className="space-y-4">
              <label className="block text-sm font-semibold text-slate-700">
                نام صاحب کارت
                <input name="holder_name" defaultValue={editingCard.holder_name} required minLength={2} maxLength={120} className="input-field mt-1.5" />
              </label>
              <div className="flex flex-wrap justify-end gap-2.5">
                <button type="button" onClick={() => setEditingCard(null)} className="btn-secondary">انصراف</button>
                <button type="submit" aria-busy={updatingCard} className="btn-primary">
                  {updatingCard && <ButtonSpinner />}
                  <span>{updatingCard ? "در حال ذخیره..." : "ذخیره تغییرات کارت"}</span>
                </button>
              </div>
            </fieldset>
          </form>
        )}
      </Modal>

      {/* Edit Store Modal */}
      <Modal
        open={editingStore !== null}
        onClose={() => {
          if (updatingStore) return;
          setEditingStore(null);
          setStoreEditError(null);
          setStoreEditErrorCode(undefined);
        }}
        title={editingStore ? `ویرایش فروشگاه «${editingStore.name}»` : "ویرایش فروشگاه"}
        error={storeEditError}
        errorCode={storeEditErrorCode}
        onDismissError={() => {
          setStoreEditError(null);
          setStoreEditErrorCode(undefined);
        }}
      >
        <form onSubmit={handleUpdateStore} className="space-y-4">
          <div>
            <label htmlFor="edit-store-name" className="mb-1.5 block text-sm font-semibold text-slate-700">نام فروشگاه</label>
            <input
              type="text"
              required
              minLength={2}
              maxLength={120}
              id="edit-store-name"
              value={editStoreName}
              onChange={(e) => setEditStoreName(e.target.value)}
              className="input-field"
            />
          </div>
          <div>
            <label htmlFor="edit-store-card" className="mb-1.5 block text-sm font-semibold text-slate-700">کارت مقصد</label>
            <CardSelect
              id="edit-store-card"
              value={editStoreCardId}
              onChange={(e) => setEditStoreCardId(e.target.value)}
              cards={cards}
            />
          </div>
          <div>
            <label htmlFor="edit-store-webhook" className="mb-1.5 block text-sm font-semibold text-slate-700">آدرس وبهوک</label>
            <input
              type="url"
              dir="ltr"
              placeholder="https://shop.ir/?wc-api=varizyar"
              id="edit-store-webhook"
              value={editWebhookUrl}
              onChange={(e) => setEditWebhookUrl(e.target.value)}
              className="input-field font-mono text-left"
            />
          </div>
          <div>
            <label htmlFor="edit-store-expiry" className="mb-1.5 block text-sm font-semibold text-slate-700">
              مدت انقضای پرداخت (دقیقه)
            </label>
            <input
              type="number"
              min={5}
              max={1440}
              id="edit-store-expiry"
              value={editExpiryMinutes}
              onChange={(e) => setEditExpiryMinutes(e.target.value)}
              className="input-field"
            />
          </div>
          <div className="flex justify-end gap-2.5 pt-2">
            <button
              type="button"
              disabled={updatingStore}
              onClick={() => setEditingStore(null)}
              className="btn-secondary"
            >
              انصراف
            </button>
            <button type="submit" disabled={updatingStore} aria-busy={updatingStore} className="btn-primary">
              {updatingStore && <ButtonSpinner />}
              <span>{updatingStore ? "در حال ذخیره..." : "ذخیره تغییرات"}</span>
            </button>
          </div>
        </form>
      </Modal>

      {/* One-Time Secret Reveal Modal */}
      <Modal
        open={secretReveal !== null}
        onClose={() => setSecretReveal(null)}
        title={secretReveal?.title || "ذخیره کلید امنیتی"}
        maxWidthClass="max-w-xl"
      >
        {secretReveal && (
          <div className="space-y-4">
            <div className="flex items-start gap-2.5 rounded-xl border border-amber-200 bg-amber-50 p-3.5 text-xs leading-6 text-amber-900">
              <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{secretReveal.warning}</span>
            </div>

            {secretReveal.items.map((item) => (
              <div key={item.label} className="rounded-xl border border-slate-200 bg-slate-50 p-3.5">
                <div className="mb-2 flex items-center justify-between gap-2">
                  <span className="text-xs font-semibold text-slate-600">{item.label}</span>
                  <CopyButton value={item.value} label="کپی" compact />
                </div>
                <code
                  dir="ltr"
                  className="inline-block w-full break-all rounded-lg bg-white p-2.5 text-left font-mono text-xs text-slate-900"
                >
                  {item.value}
                </code>
              </div>
            ))}

            <div className="flex justify-end pt-2">
              <button
                type="button"
                onClick={() => setSecretReveal(null)}
                className="btn-primary"
              >
                ذخیره کردم، بستن پنجره
              </button>
            </div>
          </div>
        )}
      </Modal>

      {/* Destructive Action Confirmation Modal */}
      <Modal
        open={confirmAction !== null}
        onClose={closeConfirm}
        title={confirmAction?.title || "تأیید عملیات"}
        description={confirmAction?.description}
        error={confirmError}
        errorCode={confirmErrorCode}
        onDismissError={() => {
          setConfirmError(null);
          setConfirmErrorCode(undefined);
        }}
      >
        <div className="mt-4 flex justify-end gap-2.5">
          <button
            type="button"
            disabled={confirmBusy}
            onClick={closeConfirm}
            className="btn-secondary"
          >
            انصراف
          </button>
          <button
            type="button"
            disabled={confirmBusy}
            aria-busy={confirmBusy}
            onClick={() => void executeConfirmAction()}
            className="btn-danger"
          >
            {confirmBusy && <ButtonSpinner />}
            <span>{confirmBusy ? "در حال انجام..." : confirmAction?.confirmLabel}</span>
          </button>
        </div>
      </Modal>
    </DashboardShell>
  );
}
