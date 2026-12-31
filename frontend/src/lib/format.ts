const FA_NUMBER = new Intl.NumberFormat("fa-IR");

const FA_DATETIME = new Intl.DateTimeFormat("fa-IR-u-ca-persian", {
  timeZone: "Asia/Tehran",
  year: "numeric",
  month: "2-digit",
  day: "2-digit",
  hour: "2-digit",
  minute: "2-digit",
  second: "2-digit",
  hour12: false,
});

const FA_SHORT_TIME = new Intl.DateTimeFormat("fa-IR-u-ca-persian", {
  timeZone: "Asia/Tehran",
  month: "2-digit",
  day: "2-digit",
  hour: "2-digit",
  minute: "2-digit",
  hour12: false,
});

export function formatNumberFa(value: number): string {
  return FA_NUMBER.format(value);
}

export function formatToman(amount: number): string {
  return `${FA_NUMBER.format(amount)} تومان`;
}

export function formatRial(amountToman: number): string {
  return `${FA_NUMBER.format(amountToman * 10)} ریال`;
}

export function formatJalaliDateTime(iso: string | null | undefined): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "—";
  return FA_DATETIME.format(d);
}

export function formatJalaliShort(iso: string | null | undefined): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "—";
  return FA_SHORT_TIME.format(d);
}

export function formatCardNumberGrouped(cardNumber: string): string {
  const digits = cardNumber.replace(/\D/g, "");
  if (digits.length !== 16) return cardNumber;
  return `${digits.slice(0, 4)}-${digits.slice(4, 8)}-${digits.slice(8, 12)}-${digits.slice(12, 16)}`;
}

export function toAsciiDigits(input: string): string {
  const persian = "۰۱۲۳۴۵۶۷۸۹";
  const arabic = "٠١٢٣٤٥٦٧٨٩";
  let result = input;
  for (let i = 0; i < 10; i++) {
    result = result.replaceAll(persian[i], String(i)).replaceAll(arabic[i], String(i));
  }
  return result;
}
