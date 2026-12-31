import type {
  AuthTokenResponse,
  CardDetail,
  CardSummary,
  Deposit,
  DepositAssignResponse,
  DepositStatus,
  DeviceToken,
  DeviceTokenCreated,
  PaymentStatus,
  Seller,
  SellerPayment,
  SimulatedBank,
  SimulationScenario,
  SimulatorPreview,
  SimulatorSendResult,
  Store,
  StoreCreated,
  TodayStats,
  WebhookDelivery,
} from "./types";

const API_BASE = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000").replace(/\/+$/, "");
const TOKEN_STORAGE_KEY = "varizyar_access_token";

export class ApiError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

export function getStoredToken(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(TOKEN_STORAGE_KEY);
}

export function setStoredToken(token: string | null): void {
  if (typeof window === "undefined") return;
  if (token) {
    window.localStorage.setItem(TOKEN_STORAGE_KEY, token);
  } else {
    window.localStorage.removeItem(TOKEN_STORAGE_KEY);
  }
}

async function request<T>(
  path: string,
  options: RequestInit & { auth?: boolean } = {}
): Promise<T> {
  const { auth = true, headers: extraHeaders, ...rest } = options;
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(extraHeaders as Record<string, string> | undefined),
  };

  if (auth) {
    const token = getStoredToken();
    if (token) {
      headers.Authorization = `Bearer ${token}`;
    }
  }

  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      ...rest,
      headers,
      cache: "no-store",
    });
  } catch {
    throw new ApiError("اتصال به سرور واریزیار برقرار نشد. لطفاً از اجرای بک‌اند مطمئن شوید.", 0);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  const contentType = response.headers.get("content-type") || "";
  const data = contentType.includes("application/json")
    ? await response.json().catch(() => null)
    : null;

  if (!response.ok) {
    let message = "خطایی در پردازش درخواست رخ داد";
    if (data && typeof data === "object") {
      if (typeof data.detail === "string") {
        message = data.detail;
      } else if (Array.isArray(data.detail) && data.detail.length > 0) {
        const first = data.detail[0];
        if (first && typeof first.msg === "string") {
          message = first.msg.replace(/^Value error,\s*/i, "");
        }
      }
    }
    const normalized = message.trim().toLowerCase();
    if (response.status === 405 || normalized === "method not allowed") {
      message = "این عملیات روی نسخه فعلی سرور فعال نیست؛ لطفاً سرور بک‌اند را مجدداً راه‌اندازی کنید.";
    } else if (normalized === "not found") {
      message = "مورد درخواستی در سرور یافت نشد.";
    } else if (response.status >= 500 && (normalized === "internal server error" || message === "خطایی در پردازش درخواست رخ داد")) {
      message = "خطای داخلی سرور رخ داد؛ لطفاً لحظاتی بعد دوباره تلاش کنید.";
    }
    throw new ApiError(message, response.status);
  }

  return data as T;
}

export const api = {
  // Auth
  register(mobile: string, password: string) {
    return request<AuthTokenResponse>("/api/v1/auth/register", {
      method: "POST",
      auth: false,
      body: JSON.stringify({ mobile, password }),
    });
  },
  login(mobile: string, password: string) {
    return request<AuthTokenResponse>("/api/v1/auth/login", {
      method: "POST",
      auth: false,
      body: JSON.stringify({ mobile, password }),
    });
  },
  me() {
    return request<Seller>("/api/v1/auth/me");
  },

  // Payments & Stats
  listPayments(params?: { status?: PaymentStatus; store_id?: string; order_ref?: string }) {
    const qs = new URLSearchParams();
    if (params?.status) qs.set("status", params.status);
    if (params?.store_id) qs.set("store_id", params.store_id);
    if (params?.order_ref) qs.set("order_ref", params.order_ref);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return request<SellerPayment[]>(`/api/v1/payments${suffix}`);
  },
  getTodayStats() {
    return request<TodayStats>("/api/v1/payments/stats/today");
  },
  listPaymentWebhooks(paymentId: string) {
    return request<WebhookDelivery[]>(`/api/v1/payments/${paymentId}/webhooks`);
  },
  retryPaymentWebhook(paymentId: string) {
    return request<WebhookDelivery>(`/api/v1/payments/${paymentId}/webhooks/retry`, {
      method: "POST",
    });
  },

  // Deposits & Manual Review
  listDeposits(status?: DepositStatus) {
    const suffix = status ? `?status=${status}` : "";
    return request<Deposit[]>(`/api/v1/deposits${suffix}`);
  },
  assignDeposit(depositId: string, paymentId: string) {
    return request<DepositAssignResponse>(`/api/v1/deposits/${depositId}/assign`, {
      method: "POST",
      body: JSON.stringify({ payment_id: paymentId }),
    });
  },
  rejectDeposit(depositId: string) {
    return request<Deposit>(`/api/v1/deposits/${depositId}/reject`, {
      method: "POST",
    });
  },

  // Cards
  listCards() {
    return request<CardSummary[]>("/api/v1/cards");
  },
  getCard(cardId: string) {
    return request<CardDetail>(`/api/v1/cards/${cardId}`);
  },
  createCard(payload: {
    card_number: string;
    holder_name: string;
    bank?: string | null;
    account_last4?: string | null;
  }) {
    return request<CardDetail>("/api/v1/cards", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  updateCard(
    cardId: string,
    payload: { holder_name?: string; bank?: string; account_last4?: string | null }
  ) {
    return request<CardDetail>(`/api/v1/cards/${cardId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
  },
  deleteCard(cardId: string) {
    return request<void>(`/api/v1/cards/${cardId}`, { method: "DELETE" });
  },

  // Stores
  listStores() {
    return request<Store[]>("/api/v1/stores");
  },
  createStore(payload: {
    name: string;
    card_id: string;
    webhook_url?: string | null;
    expiry_minutes: number;
  }) {
    return request<StoreCreated>("/api/v1/stores", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  updateStore(
    storeId: string,
    payload: {
      name?: string;
      card_id?: string;
      webhook_url?: string | null;
      expiry_minutes?: number;
    }
  ) {
    return request<Store>(`/api/v1/stores/${storeId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
  },
  regenerateApiKey(storeId: string) {
    return request<{ store_id: string; api_key: string; api_key_prefix: string }>(
      `/api/v1/stores/${storeId}/regenerate-api-key`,
      { method: "POST" }
    );
  },
  regenerateWebhookSecret(storeId: string) {
    return request<{ store_id: string; webhook_secret: string; webhook_secret_masked: string }>(
      `/api/v1/stores/${storeId}/regenerate-webhook-secret`,
      { method: "POST" }
    );
  },
  deleteStore(storeId: string) {
    return request<void>(`/api/v1/stores/${storeId}`, { method: "DELETE" });
  },

  // Device Tokens
  listDeviceTokens() {
    return request<DeviceToken[]>("/api/v1/device-tokens");
  },
  createDeviceToken(name: string) {
    return request<DeviceTokenCreated>("/api/v1/device-tokens", {
      method: "POST",
      body: JSON.stringify({ name }),
    });
  },
  revokeDeviceToken(tokenId: string) {
    return request<DeviceToken>(`/api/v1/device-tokens/${tokenId}/revoke`, {
      method: "POST",
    });
  },
  regenerateDeviceToken(tokenId: string) {
    return request<DeviceTokenCreated>(`/api/v1/device-tokens/${tokenId}/regenerate`, {
      method: "POST",
    });
  },

  // Bank Simulator (Demo Only)
  listSimulatedBanks() {
    return request<SimulatedBank[]>("/api/v1/simulator/banks");
  },
  previewSimulatedSms(payload: {
    bank_code: string;
    amount: number;
    card_id?: string | null;
    last4?: string | null;
    scenario: SimulationScenario;
    omit_year?: boolean;
    omit_seconds?: boolean;
    include_last4?: boolean;
  }) {
    return request<SimulatorPreview>("/api/v1/simulator/preview", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  sendSimulatedSms(payload: {
    bank_code: string;
    amount: number;
    card_id?: string | null;
    last4?: string | null;
    scenario: SimulationScenario;
    omit_year?: boolean;
    omit_seconds?: boolean;
    include_last4?: boolean;
    custom_text?: string | null;
  }) {
    return request<SimulatorSendResult>("/api/v1/simulator/send", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
};
