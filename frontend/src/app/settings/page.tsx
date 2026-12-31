"use client";

import {
  AlertCircle,
  CheckCircle2,
  CreditCard,
  Eye,
  EyeOff,
  KeyRound,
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
import { DashboardShell } from "@/components/DashboardShell";
import { Modal } from "@/components/Modal";
import { api, ApiError } from "@/lib/api";
import {
  formatCardNumberGrouped,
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
  const [cards, setCards] = useState<CardSummary[]>([]);
  const [stores, setStores] = useState<Store[]>([]);
  const [tokens, setTokens] = useState<DeviceToken[]>([]);
  const [revealedCards, setRevealedCards] = useState<Record<string, string>>({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  // Add card form
  const [cardNumber, setCardNumber] = useState("");
  const [holderName, setHolderName] = useState("");
  const [bankName, setBankName] = useState("");
  const [accountLast4, setAccountLast4] = useState("");
  const [savingCard, setSavingCard] = useState(false);

  const [editingCard, setEditingCard] = useState<CardSummary | null>(null);
  const [updatingCard, setUpdatingCard] = useState(false);
  const [cardEditError, setCardEditError] = useState<string | null>(null);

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
      setError(err instanceof ApiError ? err.message : "خطا در بارگذاری تنظیمات");
    } finally {
      setLoading(false);
    }
  }, []);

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
    try {
      const detail = await api.getCard(cardId);
      setRevealedCards((prev) => ({ ...prev, [cardId]: detail.card_number }));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "خطا در دریافت شماره کارت");
    }
  }

  async function handleAddCard(e: FormEvent) {
    e.preventDefault();
    setSavingCard(true);
    setError(null);
    setNotice(null);
    try {
      await api.createCard({
        card_number: toAsciiDigits(cardNumber),
        holder_name: holderName,
        bank: bankName.trim() || null,
        account_last4: accountLast4.trim() ? toAsciiDigits(accountLast4.trim()) : null,
      });
      setCardNumber("");
      setHolderName("");
      setBankName("");
      setAccountLast4("");
      setNotice("کارت مقصد با اعتبارسنجی Luhn و رمزنگاری با موفقیت ثبت شد.");
      await loadAll();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "ثبت کارت ناموفق بود");
    } finally {
      setSavingCard(false);
    }
  }

  async function handleUpdateCard(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!editingCard || updatingCard) return;
    const form = new FormData(event.currentTarget);
    const holderName = String(form.get("holder_name")).trim();
    const bank = String(form.get("bank")).trim();
    const last4 = toAsciiDigits(String(form.get("account_last4")).trim());

    if (holderName.length < 2 || bank.length < 2) {
      setCardEditError("نام صاحب کارت و نام بانک باید دست‌کم دو کاراکتر داشته باشند.");
      return;
    }
    if (last4 && !/^\d{4}$/.test(last4)) {
      setCardEditError("چهار رقم آخر حساب را وارد کنید یا این فیلد را خالی بگذارید.");
      return;
    }

    setUpdatingCard(true);
    setCardEditError(null);
    setNotice(null);
    try {
      const updated = await api.updateCard(editingCard.id, {
        holder_name: holderName,
        bank,
        account_last4: last4 || null,
      });
      setCards((current) => current.map((card) => card.id === updated.id ? {
        ...card,
        holder_name: updated.holder_name,
        bank: updated.bank,
        account_last4: updated.account_last4,
      } : card));
      setEditingCard(null);
      setNotice("اطلاعات کارت به‌روزرسانی شد.");
    } catch (err) {
      setCardEditError(err instanceof ApiError ? err.message : "به‌روزرسانی کارت ناموفق بود.");
    } finally {
      setUpdatingCard(false);
    }
  }

  async function handleCreateStore(e: FormEvent) {
    e.preventDefault();
    if (!storeCardId) {
      setError("ابتدا حداقل یک کارت مقصد ثبت کنید");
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
      setError(err instanceof ApiError ? err.message : "ساخت فروشگاه ناموفق بود");
    } finally {
      setSavingStore(false);
    }
  }

  function openEditStore(store: Store) {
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
    try {
      await api.updateStore(editingStore.id, {
        name: editStoreName.trim(),
        card_id: editStoreCardId,
        webhook_url: editWebhookUrl.trim(),
        expiry_minutes: Number(toAsciiDigits(editExpiryMinutes)) || 30,
      });
      setEditingStore(null);
      setNotice("تنظیمات فروشگاه بروزرسانی شد.");
      await loadAll();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "بروزرسانی فروشگاه ناموفق بود");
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
      setSecretReveal({
        title: `توکن دستگاه «${created.name}»`,
        warning:
          "این توکن مخصوص ارسال پیامک به /api/v1/sms/ingest است و فقط همین یک‌بار نمایش داده می‌شود.",
        items: [{ label: "توکن دستگاه (X-Device-Token)", value: created.token }],
      });
      await loadAll();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "ساخت توکن دستگاه ناموفق بود");
    } finally {
      setSavingToken(false);
    }
  }

  async function executeConfirmAction() {
    if (!confirmAction) return;
    setConfirmBusy(true);
    setError(null);
    try {
      await confirmAction.run();
      setConfirmAction(null);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "عملیات ناموفق بود");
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
        <div
          role="alert"
          className="mb-5 flex items-center gap-2 rounded-2xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800"
        >
          <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{error}</span>
        </div>
      )}

      {loading ? (
        <div className="card-surface p-10 text-center text-sm text-slate-500">
          در حال بارگذاری تنظیمات...
        </div>
      ) : (
        <div className="space-y-8">
          {/* SECTION 1: CARDS */}
          <section className="card-surface p-6">
            <div className="mb-5 flex items-center gap-2.5 border-b border-slate-100 pb-4">
              <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-brand-50 text-brand-700">
                <CreditCard className="h-5 w-5" aria-hidden="true" />
              </span>
              <div>
                <h2 className="text-lg font-bold text-slate-900">کارت‌های مقصد</h2>
                <p className="text-xs text-slate-500">
                  شماره کارت با الگوریتم Luhn اعتبارسنجی و به صورت رمزنگاری‌شده ذخیره می‌شود
                </p>
              </div>
            </div>

            <div className="mb-6 grid gap-3 sm:grid-cols-2">
              {cards.map((card) => {
                const fullNum = revealedCards[card.id];
                return (
                  <div
                    key={card.id}
                    className="rounded-xl border border-slate-200 bg-slate-50/70 p-4"
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <div className="text-sm font-bold text-slate-900">بانک {card.bank}</div>
                        <div className="mt-0.5 text-xs text-slate-600">{card.holder_name}</div>
                      </div>
                      <div className="flex shrink-0 items-center gap-1">
                        <button
                          type="button"
                          aria-label="ویرایش کارت"
                          onClick={() => {
                            setCardEditError(null);
                            setEditingCard(card);
                          }}
                          className="grid size-11 place-items-center rounded-lg border border-slate-200 bg-white text-brand-700 hover:bg-brand-50"
                        >
                          <Pencil className="size-4" aria-hidden="true" />
                        </button>
                        <button
                          type="button"
                          onClick={() => void toggleRevealCard(card.id)}
                          aria-label={fullNum ? "مخفی کردن شماره کارت" : "نمایش شماره کامل کارت"}
                          className="grid size-11 place-items-center rounded-lg border border-slate-200 bg-white text-slate-600 hover:bg-slate-100"
                        >
                          {fullNum ? (
                            <EyeOff className="h-4 w-4" aria-hidden="true" />
                          ) : (
                            <Eye className="h-4 w-4" aria-hidden="true" />
                          )}
                        </button>
                        <button
                          type="button"
                          aria-label="حذف کارت"
                          onClick={() =>
                            setConfirmAction({
                              title: <>حذف کارت <bdi dir="ltr" className="inline-block font-mono">****{card.last4}</bdi></>,
                              description:
                                "اگر این کارت به فروشگاهی متصل نباشد برای همیشه حذف می‌شود.",
                              confirmLabel: "حذف کارت",
                              run: async () => {
                                await api.deleteCard(card.id);
                                setNotice("کارت با موفقیت حذف شد.");
                                await loadAll();
                              },
                            })
                          }
                          className="grid size-11 place-items-center rounded-lg border border-rose-200 bg-white text-rose-700 hover:bg-rose-50"
                        >
                          <Trash2 className="h-4 w-4" aria-hidden="true" />
                        </button>
                      </div>
                    </div>

                    <div
                      dir="ltr"
                      className="tabular-fa mt-3 inline-block max-w-full break-all font-mono text-base font-bold tracking-wider text-slate-800"
                    >
                      {fullNum ? formatCardNumberGrouped(fullNum) : card.masked_card_number}
                    </div>
                    <div className="mt-2 text-xs text-slate-500">
                      ۴ رقم آخر حساب متصل:{" "}
                      <span dir={card.account_last4 ? "ltr" : undefined} className="tabular-fa inline-block font-semibold text-slate-700">
                        {card.account_last4 || "ثبت نشده"}
                      </span>
                    </div>
                  </div>
                );
              })}
            </div>

            <form
              onSubmit={handleAddCard}
              className="grid gap-3 rounded-xl border border-slate-200/80 bg-slate-50/40 p-4 sm:grid-cols-2 lg:grid-cols-3"
            >
              <input
                type="text"
                dir="ltr"
                required
                placeholder="شماره کارت ۱۶ رقمی"
                value={cardNumber}
                onChange={(e) => setCardNumber(e.target.value)}
                className="input-field font-mono text-left"
              />
              <input
                type="text"
                required
                placeholder="نام صاحب کارت"
                value={holderName}
                onChange={(e) => setHolderName(e.target.value)}
                className="input-field"
              />
              <input
                type="text"
                dir="ltr"
                maxLength={4}
                placeholder="۴ رقم آخر حساب متصل (اختیاری)"
                value={accountLast4}
                onChange={(e) => setAccountLast4(e.target.value)}
                className="input-field font-mono text-left"
              />
              <input
                type="text"
                placeholder="نام بانک (اختیاری — تشخیص خودکار از BIN کارت)"
                value={bankName}
                onChange={(e) => setBankName(e.target.value)}
                className="input-field sm:col-span-2"
              />
              <button type="submit" disabled={savingCard} className="btn-primary">
                <Plus className="h-4 w-4" aria-hidden="true" />
                <span>{savingCard ? "در حال ثبت..." : "افزودن کارت مقصد"}</span>
              </button>
            </form>
          </section>

          {/* SECTION 2: STORES */}
          <section className="card-surface p-6">
            <div className="mb-5 flex items-center gap-2.5 border-b border-slate-100 pb-4">
              <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-brand-50 text-brand-700">
                <StoreIcon className="h-5 w-5" aria-hidden="true" />
              </span>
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
                                {card.bank}{" "}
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
                            setConfirmAction({
                              title: `بازتولید کلید API برای «${store.name}»`,
                              description:
                                "کلید API قبلی فوراً از کار می‌افتد و باید کلید جدید را در ووکامرس وارد کنید.",
                              confirmLabel: "بازتولید کلید API",
                              run: async () => {
                                const res = await api.regenerateApiKey(store.id);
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
                            setConfirmAction({
                              title: `بازتولید راز وبهوک برای «${store.name}»`,
                              description:
                                "امضای HMAC وبهوک‌های بعدی با راز جدید تولید می‌شود و باید در ووکامرس بروزرسانی شود.",
                              confirmLabel: "بازتولید راز وبهوک",
                              run: async () => {
                                const res = await api.regenerateWebhookSecret(store.id);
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
              <select
                value={storeCardId}
                onChange={(e) => setStoreCardId(e.target.value)}
                required
                aria-label="کارت مقصد فروشگاه"
                className="input-field"
              >
                <option value="" disabled>
                  انتخاب کارت مقصد...
                </option>
                {cards.map((c) => (
                  <option key={c.id} value={c.id}>
                    {`بانک ${c.bank} — ${c.last4}`}
                  </option>
                ))}
              </select>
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
                className="btn-primary"
              >
                <Plus className="h-4 w-4" aria-hidden="true" />
                <span>{savingStore ? "در حال ساخت..." : "ایجاد فروشگاه"}</span>
              </button>
            </form>
          </section>

          {/* SECTION 3: DEVICE TOKENS */}
          <section className="card-surface p-6">
            <div className="mb-5 flex items-center gap-2.5 border-b border-slate-100 pb-4">
              <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-brand-50 text-brand-700">
                <Smartphone className="h-5 w-5" aria-hidden="true" />
              </span>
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
                          setConfirmAction({
                            title: `بازتولید توکن «${tok.name}»`,
                            description:
                              "توکن فعلی فوراً باطل و یک توکن جدید جایگزین آن می‌شود. توکن جدید فقط یک‌بار نمایش داده می‌شود.",
                            confirmLabel: "بازتولید توکن",
                            run: async () => {
                              const res = await api.regenerateDeviceToken(tok.id);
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
                          setConfirmAction({
                            title: `ابطال توکن «${tok.name}»`,
                            description:
                              "پس از ابطال، دستگاه متصل با این توکن دیگر نمی‌تواند پیامک ارسال کند.",
                            confirmLabel: "ابطال توکن",
                            run: async () => {
                              await api.revokeDeviceToken(tok.id);
                              setNotice("توکن دستگاه با موفقیت ابطال شد.");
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
              <button type="submit" disabled={savingToken} className="btn-primary shrink-0">
                <Plus className="h-4 w-4" aria-hidden="true" />
                <span>{savingToken ? "در حال ساخت..." : "تولید توکن دستگاه جدید"}</span>
              </button>
            </form>
          </section>
        </div>
      )}

      <Modal
        open={editingCard !== null}
        onClose={() => { if (!updatingCard) setEditingCard(null); }}
        title="ویرایش کارت مقصد"
      >
        {editingCard && (
          <form onSubmit={handleUpdateCard} className="space-y-4">
            <p className="text-sm text-slate-600">
              کارت <bdi dir="ltr" className="inline-block font-mono">{editingCard.masked_card_number}</bdi>
            </p>
            {cardEditError && <p role="alert" className="rounded-lg bg-rose-50 p-3 text-sm text-rose-800">{cardEditError}</p>}
            <fieldset disabled={updatingCard} className="space-y-4">
              <label className="block text-sm font-semibold text-slate-700">
                نام صاحب کارت
                <input name="holder_name" defaultValue={editingCard.holder_name} required minLength={2} maxLength={120} className="input-field mt-1.5" />
              </label>
              <label className="block text-sm font-semibold text-slate-700">
                نام بانک
                <input name="bank" defaultValue={editingCard.bank} required minLength={2} maxLength={64} className="input-field mt-1.5" />
              </label>
              <label className="block text-sm font-semibold text-slate-700">
                چهار رقم آخر حساب (اختیاری)
                <input name="account_last4" defaultValue={editingCard.account_last4 ?? ""} inputMode="numeric" dir="ltr" maxLength={4} className="input-field mt-1.5 text-left font-mono" />
              </label>
              <div className="flex flex-wrap justify-end gap-2.5">
                <button type="button" onClick={() => setEditingCard(null)} className="btn-secondary">انصراف</button>
                <button type="submit" className="btn-primary">{updatingCard ? "در حال ذخیره..." : "ذخیره تغییرات کارت"}</button>
              </div>
            </fieldset>
          </form>
        )}
      </Modal>

      {/* Edit Store Modal */}
      <Modal
        open={editingStore !== null}
        onClose={() => setEditingStore(null)}
        title={editingStore ? `ویرایش فروشگاه «${editingStore.name}»` : "ویرایش فروشگاه"}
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
            <select
              id="edit-store-card"
              value={editStoreCardId}
              onChange={(e) => setEditStoreCardId(e.target.value)}
              className="input-field"
            >
              {cards.map((c) => (
                <option key={c.id} value={c.id}>
                  بانک {c.bank} {"\u2066"}(****{c.last4}){"\u2069"}
                </option>
              ))}
            </select>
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
              onClick={() => setEditingStore(null)}
              className="btn-secondary"
            >
              انصراف
            </button>
            <button type="submit" disabled={updatingStore} className="btn-primary">
              {updatingStore ? "در حال ذخیره..." : "ذخیره تغییرات"}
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
        onClose={() => setConfirmAction(null)}
        title={confirmAction?.title || "تأیید عملیات"}
        description={confirmAction?.description}
      >
        <div className="mt-4 flex justify-end gap-2.5">
          <button
            type="button"
            onClick={() => setConfirmAction(null)}
            className="btn-secondary"
          >
            انصراف
          </button>
          <button
            type="button"
            disabled={confirmBusy}
            onClick={() => void executeConfirmAction()}
            className="btn-danger"
          >
            {confirmBusy ? "در حال انجام..." : confirmAction?.confirmLabel}
          </button>
        </div>
      </Modal>
    </DashboardShell>
  );
}
