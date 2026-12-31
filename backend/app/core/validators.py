import ipaddress
import re
from urllib.parse import urlparse

_DIGIT_TRANSLATION = str.maketrans(
    "۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩",
    "01234567890123456789",
)

IRANIAN_BANK_BINS: dict[str, str] = {
    "603799": "ملی",
    "610433": "ملت",
    "991975": "ملت",
    "603769": "صادرات",
    "627353": "تجارت",
    "585983": "تجارت",
    "589210": "سپه",
    "627381": "سپه",
    "502229": "پاسارگاد",
    "639347": "پاسارگاد",
    "621986": "سامان",
    "622106": "پارسیان",
    "639194": "پارسیان",
    "627884": "پارسیان",
    "603770": "کشاورزی",
    "639217": "کشاورزی",
    "628023": "مسکن",
    "589463": "رفاه",
    "502806": "شهر",
    "504706": "شهر",
    "636214": "آینده",
    "627412": "اقتصاد نوین",
    "627488": "کارآفرین",
    "502910": "کارآفرین",
    "62198618": "بلوبانک (سامان)",
    "62198619": "بلوبانک (سامان)",
    "627760": "پست بانک",
    "502908": "توسعه تعاون",
    "505785": "ایران زمین",
    "606373": "مهر ایران",
    "504172": "رسالت",
    "505416": "گردشگری",
    "636795": "مرکزی",
    "627648": "توسعه صادرات",
    "627961": "صنعت و معدن",
    "585947": "خاورمیانه",
    "502938": "دی",
    "636949": "حکمت ایرانیان",
    "628157": "موسسه اعتباری توسعه",
}


def normalize_digits(text: str) -> str:
    """Convert Persian and Arabic-Indic numerals to ASCII digits."""
    return text.translate(_DIGIT_TRANSLATION)


def normalize_mobile(mobile: str) -> str:
    """Normalize Iranian mobile number to 09xxxxxxxxx format."""
    cleaned = re.sub(r"[\s\-()]+", "", normalize_digits(mobile.strip()))
    if cleaned.startswith("+98"):
        cleaned = "0" + cleaned[3:]
    elif cleaned.startswith("0098"):
        cleaned = "0" + cleaned[4:]
    elif cleaned.startswith("98") and len(cleaned) == 12:
        cleaned = "0" + cleaned[2:]

    if not re.fullmatch(r"09\d{9}", cleaned):
        raise ValueError("شماره موبایل معتبر نیست (فرمت صحیح: 09xxxxxxxxx)")
    return cleaned


def clean_card_number(card_number: str) -> str:
    """Strip separators and normalize numerals in a 16-digit card number."""
    cleaned = re.sub(r"[\s\-]+", "", normalize_digits(card_number.strip()))
    if not re.fullmatch(r"\d{16}", cleaned):
        raise ValueError("شماره کارت باید دقیقاً ۱۶ رقم باشد")
    return cleaned


def is_valid_luhn(digits: str) -> bool:
    """Validate a numeric string with the Luhn checksum algorithm (FR-02)."""
    if not digits.isdigit():
        return False
    total = 0
    reverse_digits = digits[::-1]
    for idx, ch in enumerate(reverse_digits):
        n = int(ch)
        if idx % 2 == 1:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return total % 10 == 0


def validate_iranian_card(card_number: str) -> str:
    """Clean and Luhn-validate a 16-digit bank card number."""
    cleaned = clean_card_number(card_number)
    if not is_valid_luhn(cleaned):
        raise ValueError("شماره کارت نامعتبر است (خطای اعتبارسنجی Luhn)")
    return cleaned


def mask_card_number(card_number: str) -> str:
    """Mask card number leaving only the last 4 digits visible."""
    cleaned = re.sub(r"\D", "", normalize_digits(card_number))
    last4 = cleaned[-4:] if len(cleaned) >= 4 else "****"
    return f"****-****-****-{last4}"


def detect_bank_from_card(card_number: str) -> str | None:
    """Best-effort bank name detection from Iranian card BIN prefix."""
    cleaned = re.sub(r"\D", "", normalize_digits(card_number))
    if len(cleaned) >= 8 and cleaned[:8] in IRANIAN_BANK_BINS:
        return IRANIAN_BANK_BINS[cleaned[:8]]
    if len(cleaned) >= 6:
        return IRANIAN_BANK_BINS.get(cleaned[:6])
    return None


def validate_last4(value: str) -> str:
    """Validate a 4-digit account or card suffix."""
    cleaned = re.sub(r"\s+", "", normalize_digits(value.strip()))
    if not re.fullmatch(r"\d{4}", cleaned):
        raise ValueError("چهار رقم آخر باید دقیقاً ۴ رقم عددی باشد")
    return cleaned


def _is_forbidden_ssrf_host(hostname: str) -> bool:
    lowered = hostname.strip().lower().rstrip(".")
    if not lowered or lowered in {"localhost", "localhost.localdomain"}:
        return True
    if lowered.endswith((".local", ".localhost", ".internal")):
        return True
    try:
        ip = ipaddress.ip_address(lowered)
    except ValueError:
        return False
    return (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    )


def validate_webhook_url(url: str, *, require_https: bool = False) -> str:
    """Validate webhook URL scheme, host, and SSRF boundaries in production (NFR-02)."""
    cleaned = url.strip()
    parsed = urlparse(cleaned)
    allowed_schemes = ("https",) if require_https else ("http", "https")
    if parsed.scheme not in allowed_schemes or not parsed.netloc or not parsed.hostname:
        if require_https:
            raise ValueError("آدرس وبهوک در محیط عملیاتی باید با https شروع شود")
        raise ValueError("آدرس وبهوک معتبر نیست")
    if parsed.username or parsed.password:
        raise ValueError("آدرس وبهوک نباید شامل نام کاربری یا رمز عبور باشد")
    if require_https and _is_forbidden_ssrf_host(parsed.hostname):
        raise ValueError("آدرس وبهوک در محیط عملیاتی نمی‌تواند به آدرس داخلی یا لوکال اشاره کند")
    return cleaned
