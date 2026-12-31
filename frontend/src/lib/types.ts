export interface Seller {
  id: string;
  mobile: string;
  is_demo: boolean;
  created_at: string;
}

export interface AuthTokenResponse {
  access_token: string;
  token_type: string;
  seller: Seller;
}

export interface CardSummary {
  id: string;
  holder_name: string;
  bank: string;
  last4: string;
  account_last4: string | null;
  masked_card_number: string;
  created_at: string;
}

export interface CardDetail extends CardSummary {
  card_number: string;
}

export interface Store {
  id: string;
  card_id: string;
  name: string;
  api_key_prefix: string;
  webhook_url: string | null;
  webhook_secret_masked: string;
  expiry_minutes: number;
  created_at: string;
}

export interface StoreCreated extends Store {
  api_key: string;
  webhook_secret: string;
}

export interface DeviceToken {
  id: string;
  name: string;
  token_prefix: string;
  is_active: boolean;
  revoked_at: string | null;
  created_at: string;
}

export interface DeviceTokenCreated extends DeviceToken {
  token: string;
}

export type PaymentStatus = "pending" | "confirmed" | "expired";
export type DepositStatus = "matched" | "unmatched" | "ignored" | "rejected";
export type WebhookStatus = "pending" | "delivered" | "failed";

export interface SellerPayment {
  id: string;
  store_id: string;
  store_name: string;
  card_id: string;
  card_last4: string;
  order_ref: string;
  base_amount: number;
  unique_amount: number;
  status: PaymentStatus;
  created_at: string;
  expires_at: string;
  confirmed_at: string | null;
  deposit_id: string | null;
}

export interface TodayStats {
  confirmed_count_today: number;
  confirmed_amount_today: number;
  pending_count: number;
  unmatched_deposits_count: number;
}

export interface Deposit {
  id: string;
  card_id: string | null;
  amount: number;
  last4: string | null;
  bank: string | null;
  sms_time: string | null;
  received_at: string;
  tracking_no: string | null;
  raw_text: string;
  status: DepositStatus;
  payment_id: string | null;
}

export interface DepositAssignResponse {
  deposit: Deposit;
  payment_id: string;
  payment_status: PaymentStatus;
  confirmed_at: string | null;
}

export interface WebhookDelivery {
  id: string;
  payment_id: string;
  attempt: number;
  status: WebhookStatus;
  response_code: number | null;
  error_message: string | null;
  next_retry_at: string | null;
  sent_at: string;
}

export interface SimulatedBank {
  code: string;
  name: string;
  sender: string;
  currency: "rial" | "toman";
}

export type SimulationScenario = "deposit" | "withdrawal" | "otp" | "promotional";

export interface SimulatorPreview {
  bank_code: string;
  bank_name: string;
  sender: string;
  raw_text: string;
}

export interface SmsIngestResult {
  deposit: Deposit;
  duplicate: boolean;
  matched_payment_id: string | null;
  ignore_reason: string | null;
  time_precision: string | null;
}

export interface SimulatorSendResult {
  bank_code: string;
  bank_name: string;
  sender: string;
  raw_text: string;
  ingest_status_code: number;
  ingest_result: SmsIngestResult;
}
