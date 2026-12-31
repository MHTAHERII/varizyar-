import hashlib
import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from zoneinfo import ZoneInfo

import jdatetime

from app.core.security import ensure_utc
from app.core.validators import normalize_digits

PARSER_VERSION = "1.1.0"
TEHRAN_TZ = ZoneInfo("Asia/Tehran")

# Known bank SMS senders for future Android phase (FR-34)
ALLOWED_BANK_SENDERS: dict[str, tuple[str, ...]] = {
    "ملی": ("BMI", "BankMelli", "982000017", "3000017"),
    "ملت": ("BankMellat", "Mellat", "98200033", "200033"),
    "صادرات": ("BSI", "Saderat", "Sepehr", "98200060"),
    "تجارت": ("TejaratBank", "Tejarat", "98200070"),
    "سپه": ("BankSepah", "Sepah", "98200088"),
    "پاسارگاد": ("BPI", "Pasargad", "98200050"),
    "سامان": ("SamanBank", "Saman", "Blu", "BluBank", "98200040"),
    "پارسیان": ("Parsian", "98200022"),
    "کشاورزی": ("BKI", "Keshavarzi", "98200090"),
    "مسکن": ("Maskan", "98200066"),
    "شهر": ("ShahrBank", "98200086"),
    "آینده": ("Ayandeh", "98200062"),
}


class TimePrecision(StrEnum):
    SECOND = "second"
    MINUTE = "minute"
    RECEIVED = "received"
    UNREADABLE = "unreadable"


@dataclass(frozen=True)
class ParsedSMS:
    is_deposit: bool
    ignore_reason: str | None = None
    amount_toman: int | None = None
    raw_amount: int | None = None
    currency_unit: str | None = None  # "toman" | "rial"
    has_exact_toman: bool = True
    last4: str | None = None
    bank: str | None = None
    sms_time: datetime | None = None
    time_precision: TimePrecision = TimePrecision.RECEIVED
    balance: int | None = None
    tracking_no: str | None = None
    template_matched: str | None = None


_BANK_KEYWORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("ملی", ("بانک ملی", "ملی ایران", "bmi")),
    ("ملت", ("بانک ملت", "ملت")),
    ("صادرات", ("بانک صادرات", "سپهر صادرات", "صادرات ایران", "صادرات")),
    ("تجارت", ("بانک تجارت", "تجارت")),
    ("سپه", ("بانک سپه", "سپه")),
    ("پاسارگاد", ("بانک پاسارگاد", "پاسارگاد")),
    ("بلوبانک (سامان)", ("بلوبانک", "بلو بانک", "بلو\n", "بلو ")),
    ("سامان", ("بانک سامان", "سامان")),
    ("پارسیان", ("بانک پارسیان", "پارسیان")),
    ("کشاورزی", ("بانک کشاورزی", "کشاورزی")),
    ("مسکن", ("بانک مسکن", "مسکن")),
    ("رفاه", ("بانک رفاه", "رفاه کارگران")),
    ("شهر", ("بانک شهر",)),
    ("آینده", ("بانک آینده", "آینده")),
    ("مهر ایران", ("مهر ایران",)),
    ("رسالت", ("رسالت",)),
)

_OTP_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"رمز\s*پویا"),
    re.compile(r"رمز\s*دوم"),
    re.compile(r"رمز\s*یک\s*بار\s*مصرف|یکبار\s*مصرف"),
    re.compile(r"کد\s*(?:تایید|تأیید|ورود|فعالسازی|فعال\s*سازی|احراز)"),
    re.compile(r"\botp\b|verification\s+code|dynamic\s+pass", re.IGNORECASE),
)

_AD_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"لغو\s*11|لغو\s*ارسال"),
    re.compile(r"قرعه\s*کشی|جشنواره|تخفیف\s+ویژه|پیشنهاد\s+ویژه"),
)

_DEBIT_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"برداشت"),
    re.compile(r"کسر\s*(?:از|شد|وجه)"),
    re.compile(r"از\s+حساب[^\n]{0,25}(?:کم|برداشت|کسر)"),
    re.compile(r"بدهکار"),
    re.compile(r"انتقال\s+از\s*(?:حساب|کارت|سپرده)"),
    re.compile(r"خرید\s*(?:از|کالا|اینترنتی)|تراکنش\s+خرید"),
    re.compile(r"پرداخت\s*(?:قبض|قسط|اقساط)"),
)

_CREDIT_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"واریز"),
    re.compile(r"به\s+حساب[^\n]{0,25}نشست"),
    re.compile(r"بستانکار"),
    re.compile(r"افزایش\s+موجودی"),
    re.compile(r"(?:انتقال|مبلغ)\s*[:：]?\s*\+\s*\d"),
    re.compile(r"(?:^|\n)\s*\+\s*\d[\d,٬،]*\s*(?:ریال|تومان|تومن)?"),
    re.compile(r"\d[\d,٬،]+\s*\+"),
)

# Amount patterns prioritized from most explicit deposit label to generic credit phrasing.
# Explicitly avoids matching مانده / موجودی lines.
_AMOUNT_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "variz_label",
        re.compile(
            r"(?:واریز(?:\s+مبلغ|\s+وجه)?|مبلغ\s+واریزی?|بستانکار)\s*[:：]?\s*\+?\s*"
            r"(\d[\d,٬،\.]*)\s*\+?\s*(ریال|تومان|تومن|rial|irr)?",
            re.IGNORECASE,
        ),
    ),
    (
        "mablagh_label",
        re.compile(
            r"(?:مبلغ|انتقال)\s*[:：]?\s*\+?\s*(\d[\d,٬،\.]*)\s*\+?\s*(ریال|تومان|تومن|rial|irr)?",
            re.IGNORECASE,
        ),
    ),
    (
        "plus_amount",
        re.compile(
            r"(?:^|[\s:：])\+\s*(\d[\d,٬،\.]*)\s*(ریال|تومان|تومن|rial|irr)?",
            re.IGNORECASE | re.MULTILINE,
        ),
    ),
    (
        "amount_plus",
        re.compile(
            r"(?<!\d)(\d[\d,٬،\.]*)\s*\+\s*(ریال|تومان|تومن|rial|irr)?",
            re.IGNORECASE,
        ),
    ),
    (
        "amount_before_variz",
        re.compile(
            r"(?<!\d)(\d[\d,٬،\.]*)\s*(ریال|تومان|تومن)\s+[^\n]{0,40}واریز",
            re.IGNORECASE,
        ),
    ),
    (
        "amount_be_hesab_neshast",
        re.compile(
            r"(?<!\d)(\d[\d,٬،\.]*)\s*(ریال|تومان|تومن)\s+[^\n]{0,40}"
            r"(?:به\s+حساب[^\n]{0,25}(?:نشست|واریز|اضافه)|نشست)",
            re.IGNORECASE,
        ),
    ),
)

_BALANCE_PATTERN = re.compile(
    r"(?:مانده|موجودی)\s*[:：]?\s*(\d[\d,٬،\.]*)\s*(ریال|تومان|تومن)?",
    re.IGNORECASE,
)

_TRACKING_PATTERN = re.compile(
    r"(?:کد\s*پیگیری|شماره\s*پیگیری|پیگیری|رهگیری|مرجع|ارجاع)\s*[:：]?\s*([A-Za-z0-9\-]{4,32})",
    re.IGNORECASE,
)

_LAST4_PATTERNS: tuple[re.Pattern[str], ...] = (
    # Masked card or explicit card label: "به کارت: 6037****4455" / "کارت ****4455"
    re.compile(r"(?:به\s+)?کارت\s*[:：]?\s*[\d\*\-ـ\.xX]{0,20}(\d{4})(?!\d)"),
    # Explicit account/deposit label: "به حساب 0105***7890" / "سپرده 201-800-***7890"
    re.compile(r"(?:به\s+)?(?:حساب|سپرده)\s*[:：]?\s*[\d\*\-ـ\.\/xX]{0,24}(\d{4})(?!\d)"),
    # Standalone masked token like ****4455 or 6037****4455
    re.compile(r"(?:\*{2,}|\.{2,}|x{2,})\s*[-ـ]?\s*(\d{4})(?!\d)", re.IGNORECASE),
)

_TIME_LABEL_PATTERN = re.compile(r"(?:تاریخ|ساعت|زمان)\s*[:：]")
_FULL_SLASH_DATE_PATTERN = re.compile(r"(?<!\d)(\d{4})/(\d{1,2})/(\d{1,2})(?!\d)")
_FULL_DASH_DATE_PATTERN = re.compile(
    r"(?<!\d)((?:13|14|20)\d{2})[\-\.](\d{1,2})[\-\.](\d{1,2})(?!\d)"
)
_SHORT_YY_DATE_PATTERN = re.compile(r"(?<!\d)(\d{2})/(\d{1,2})/(\d{1,2})(?!\d)")
_MONTH_DAY_PATTERN = re.compile(r"(?<!\d|/)(\d{1,2})/(\d{1,2})(?!\d|/)")
_TIME_TOKEN_PATTERN = re.compile(r"(?<!\d)(\d{1,2}):(\d{2})(?::(\d{2}))?(?!\d)")
_CORRUPT_TIME_PATTERN = re.compile(
    r"(?:\?{1,4}[/:]\?{1,2}|(?:تاریخ|ساعت|زمان)\s*[:：]\s*(?:نامشخص|ناخوانا|خطا|\?+|-{2,}|null|n/a))",
    re.IGNORECASE,
)


def normalize_persian_text(raw_text: str) -> str:
    """Normalize numerals, Arabic letter variants, and line endings."""
    text = raw_text.replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace("ي", "ی").replace("ك", "ک").replace("\u200c", " ")
    text = normalize_digits(text)
    return text.strip()


def _parse_int_amount(raw_num: str) -> int | None:
    cleaned = raw_num.strip()
    # Reject malformed dot decimals if they are not 3-digit thousand groups (e.g., 12.5)
    if "." in cleaned:
        parts = cleaned.split(".")
        if not all(len(part) == 3 for part in parts[1:]):
            return None
    digits = re.sub(r"[,٬،\.\s]", "", cleaned)
    if not digits.isdigit():
        return None
    val = int(digits)
    return val if val > 0 else None


def _detect_bank(normalized_text: str, sender: str | None = None) -> str | None:
    lowered = normalized_text.lower()
    for bank_name, keywords in _BANK_KEYWORDS:
        for kw in keywords:
            if kw in lowered:
                return bank_name

    if sender:
        sender_lower = sender.strip().lower()
        for bank_name, sender_ids in ALLOWED_BANK_SENDERS.items():
            for sid in sender_ids:
                if sid.lower() in sender_lower:
                    return bank_name
    return None


def _strip_balance_lines(text: str) -> str:
    """Remove balance-only clauses so amount regexes never accidentally capture balance."""
    lines = []
    for line in text.split("\n"):
        stripped = line.strip()
        if re.match(r"^(?:مانده|موجودی)\b", stripped):
            continue
        lines.append(line)
    return "\n".join(lines)


def _extract_amount(normalized_text: str) -> tuple[int | None, int | None, str | None, str | None]:
    """Return (amount_toman, raw_amount, unit, matched_pattern_name)."""
    text_no_balance = _strip_balance_lines(normalized_text)
    for pattern_name, pattern in _AMOUNT_PATTERNS:
        match = pattern.search(text_no_balance)
        if not match:
            continue
        raw_val = _parse_int_amount(match.group(1))
        if raw_val is None:
            continue

        unit_raw = (match.group(2) or "").strip().lower()
        if unit_raw in ("تومان", "تومن"):
            return raw_val, raw_val, "toman", pattern_name

        # Default Iranian bank SMS unit when omitted is Rial (except explicit Toman)
        # Convert Rial -> Toman (FR-10)
        if raw_val < 10:
            return None, raw_val, "rial", pattern_name
        return raw_val // 10, raw_val, "rial", pattern_name

    return None, None, None, None


def _extract_balance(normalized_text: str) -> int | None:
    match = _BALANCE_PATTERN.search(normalized_text)
    if not match:
        return None
    raw_val = _parse_int_amount(match.group(1))
    if raw_val is None:
        return None
    unit_raw = (match.group(2) or "").strip().lower()
    if unit_raw in ("تومان", "تومن"):
        return raw_val
    return raw_val // 10


def _extract_tracking_no(normalized_text: str) -> str | None:
    match = _TRACKING_PATTERN.search(normalized_text)
    return match.group(1) if match else None


def _extract_last4(normalized_text: str) -> str | None:
    for pattern in _LAST4_PATTERNS:
        match = pattern.search(normalized_text)
        if match:
            return match.group(1)
    return None


def _build_jalali_utc(
    year: int, month: int, day: int, hour: int, minute: int, second: int
) -> datetime | None:
    try:
        j_dt = jdatetime.datetime(year, month, day, hour, minute, second)
        g_dt = j_dt.togregorian()
        aware_tehran = g_dt.replace(tzinfo=TEHRAN_TZ)
        return aware_tehran.astimezone(UTC)
    except ValueError:
        return None


def _build_gregorian_utc(
    year: int, month: int, day: int, hour: int, minute: int, second: int
) -> datetime | None:
    try:
        aware_tehran = datetime(year, month, day, hour, minute, second, tzinfo=TEHRAN_TZ)
        return aware_tehran.astimezone(UTC)
    except ValueError:
        return None


def _parse_sms_datetime(
    normalized_text: str, received_at_utc: datetime
) -> tuple[datetime | None, TimePrecision]:
    """Parse Jalali/Gregorian date+time in Asia/Tehran per FR-33."""
    if _CORRUPT_TIME_PATTERN.search(normalized_text):
        return None, TimePrecision.UNREADABLE

    full_date_match = _FULL_SLASH_DATE_PATTERN.search(
        normalized_text
    ) or _FULL_DASH_DATE_PATTERN.search(normalized_text)
    short_yy_match = None if full_date_match else _SHORT_YY_DATE_PATTERN.search(normalized_text)
    md_match = (
        None if (full_date_match or short_yy_match) else _MONTH_DAY_PATTERN.search(normalized_text)
    )
    time_match = _TIME_TOKEN_PATTERN.search(normalized_text)

    has_any_date = any((full_date_match, short_yy_match, md_match))
    has_time_label = bool(_TIME_LABEL_PATTERN.search(normalized_text))

    # No date, no time, and no time label -> use received_at (FR-33)
    if not has_any_date and not time_match:
        if has_time_label:
            return None, TimePrecision.UNREADABLE
        return received_at_utc, TimePrecision.RECEIVED

    # Date present without any time token -> cannot reliably match a 30-min window -> manual review
    if has_any_date and not time_match:
        return None, TimePrecision.UNREADABLE

    assert time_match is not None
    hour = int(time_match.group(1))
    minute = int(time_match.group(2))
    has_second = time_match.group(3) is not None
    second = int(time_match.group(3)) if has_second else 0

    if not (0 <= hour <= 23 and 0 <= minute <= 59 and 0 <= second <= 59):
        return None, TimePrecision.UNREADABLE

    precision = TimePrecision.SECOND if has_second else TimePrecision.MINUTE
    received_tehran = received_at_utc.astimezone(TEHRAN_TZ)
    received_jalali = jdatetime.datetime.fromgregorian(
        datetime=received_tehran.replace(tzinfo=None)
    )

    if full_date_match:
        year = int(full_date_match.group(1))
        month = int(full_date_match.group(2))
        day = int(full_date_match.group(3))
        if 1300 <= year <= 1500:
            parsed = _build_jalali_utc(year, month, day, hour, minute, second)
        elif 2000 <= year <= 2100:
            parsed = _build_gregorian_utc(year, month, day, hour, minute, second)
        else:
            parsed = None
        return (parsed, precision) if parsed else (None, TimePrecision.UNREADABLE)

    if short_yy_match:
        yy = int(short_yy_match.group(1))
        month = int(short_yy_match.group(2))
        day = int(short_yy_match.group(3))
        year = 1300 + yy if yy >= 90 else 1400 + yy
        parsed = _build_jalali_utc(year, month, day, hour, minute, second)
        return (parsed, precision) if parsed else (None, TimePrecision.UNREADABLE)

    if md_match:
        month = int(md_match.group(1))
        day = int(md_match.group(2))
        inferred_year = received_jalali.year
        parsed = _build_jalali_utc(inferred_year, month, day, hour, minute, second)
        if parsed is None:
            # Could be leap day 12/30 in previous Jalali year when crossing Nowruz
            parsed_prev = _build_jalali_utc(inferred_year - 1, month, day, hour, minute, second)
            if parsed_prev is not None and parsed_prev <= received_at_utc + timedelta(days=2):
                return parsed_prev, precision
            return None, TimePrecision.UNREADABLE

        # Handle Esfand -> Farvardin year boundary rollover
        if parsed > received_at_utc + timedelta(days=2):
            parsed_prev = _build_jalali_utc(inferred_year - 1, month, day, hour, minute, second)
            if parsed_prev is not None:
                return parsed_prev, precision
        return parsed, precision

    # Only time (HH:MM[:SS]) was present -> infer Jalali date from received_at
    parsed = _build_jalali_utc(
        received_jalali.year,
        received_jalali.month,
        received_jalali.day,
        hour,
        minute,
        second,
    )
    if parsed is None:
        return None, TimePrecision.UNREADABLE
    if parsed > received_at_utc + timedelta(hours=12):
        parsed = parsed - timedelta(days=1)
    return parsed, precision


def compute_sms_dedup_hash(
    *,
    seller_id: str,
    raw_text: str,
    sms_time: datetime | None,
    received_at: datetime,
) -> str:
    """Compute FR-12 idempotency hash for an incoming SMS (same text + time)."""
    norm_text = normalize_persian_text(raw_text)
    if sms_time is not None:
        time_key = ensure_utc(sms_time).strftime("%Y-%m-%dT%H:%M:%S")
    else:
        time_key = ensure_utc(received_at).strftime("%Y-%m-%dT%H:%M")
    canonical = f"{seller_id}|{norm_text}|{time_key}"
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def is_sender_allowed(sender: str | None) -> bool:
    """FR-34 hook for verifying bank shortcodes in Android app phase."""
    if not sender or not sender.strip():
        return False
    cleaned = sender.strip().lower()
    for sender_ids in ALLOWED_BANK_SENDERS.values():
        if any(sid.lower() == cleaned or sid.lower() in cleaned for sid in sender_ids):
            return True
    return False


def parse_bank_sms(
    raw_text: str,
    *,
    received_at: datetime,
    sender: str | None = None,
) -> ParsedSMS:
    """Parse an Iranian bank SMS into structured deposit fields (FR-09..11, FR-33)."""
    received_utc = ensure_utc(received_at)
    normalized = normalize_persian_text(raw_text)
    bank = _detect_bank(normalized, sender=sender)

    if not normalized:
        return ParsedSMS(is_deposit=False, ignore_reason="empty_sms", bank=bank)

    # FR-11: Ignore OTP / dynamic password SMS immediately
    if any(p.search(normalized) for p in _OTP_PATTERNS):
        return ParsedSMS(is_deposit=False, ignore_reason="otp", bank=bank)

    # FR-11: Ignore promotional / ad SMS
    if any(p.search(normalized) for p in _AD_PATTERNS):
        return ParsedSMS(is_deposit=False, ignore_reason="promotional", bank=bank)

    has_credit_signal = any(p.search(normalized) for p in _CREDIT_PATTERNS)
    has_debit_signal = any(p.search(normalized) for p in _DEBIT_PATTERNS)
    has_negative_amount = bool(
        re.search(r"(?:^|[\s:：])-\s*\d[\d,٬،]+|\d[\d,٬،]+\s*-(?!\d)", normalized, re.MULTILINE)
    )

    # FR-11: Ignore withdrawals / debits (check before credit to avoid false positives)
    if has_debit_signal or (has_negative_amount and not has_credit_signal):
        return ParsedSMS(is_deposit=False, ignore_reason="withdrawal", bank=bank)

    if not has_credit_signal:
        return ParsedSMS(is_deposit=False, ignore_reason="not_a_deposit", bank=bank)

    amount_toman, raw_amount, unit, template_name = _extract_amount(normalized)
    if amount_toman is None or amount_toman <= 0:
        return ParsedSMS(is_deposit=False, ignore_reason="no_valid_amount", bank=bank)

    has_exact_toman = not (unit == "rial" and raw_amount is not None and raw_amount % 10 != 0)
    last4 = _extract_last4(normalized)
    balance = _extract_balance(normalized)
    tracking_no = _extract_tracking_no(normalized)
    sms_time, time_precision = _parse_sms_datetime(normalized, received_utc)

    return ParsedSMS(
        is_deposit=True,
        amount_toman=amount_toman,
        raw_amount=raw_amount,
        currency_unit=unit,
        has_exact_toman=has_exact_toman,
        last4=last4,
        bank=bank,
        sms_time=sms_time,
        time_precision=time_precision,
        balance=balance,
        tracking_no=tracking_no,
        template_matched=template_name,
    )
