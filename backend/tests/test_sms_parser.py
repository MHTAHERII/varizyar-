from datetime import UTC, datetime

import pytest

from app.services.sms_parser import TEHRAN_TZ, TimePrecision, parse_bank_sms

# 1405/10/10 14:30:00 Asia/Tehran == 2026-12-31 11:00:00 UTC
DEFAULT_RECEIVED = datetime(2026, 12, 31, 11, 0, 0, tzinfo=UTC)


@pytest.mark.parametrize(
    "bank_label,sms_text,expected_amount,expected_last4,expected_bank,expected_tracking",
    [
        (
            "melli_full",
            "بانک ملی ایران\nانتقال وجه\nواریز: 5,001,370 ریال\n"
            "به کارت: 6037****4455\nمانده: 12,500,000\n1405/10/10-14:25:30\nپیگیری: 482910",
            500_137,
            "4455",
            "ملی",
            "482910",
        ),
        (
            "melli_short_persian",
            "بانک ملی\nحساب:۰۱۰۵***۷۸۹۰\nواریز:۵٬۰۰۱٬۳۷۰\nمانده:۱۴٬۲۰۰٬۰۰۰\n۱۰/۱۰-۱۴:۲۵",
            500_137,
            "7890",
            "ملی",
            None,
        ),
        (
            "mellat_standard",
            "بانک ملت\nواریز به حساب 1234567890\nمبلغ: 5,001,370 ریال\n"
            "مانده: 20,000,000 ریال\nتاریخ: 1405/10/10 ساعت: 14:25",
            500_137,
            "7890",
            "ملت",
            None,
        ),
        (
            "mellat_compact_plus",
            "بانک ملت\nحساب: 8912347890\nواریز: 5,001,370+\nمانده: 18,450,000\n05/10/10-14:25",
            500_137,
            "7890",
            "ملت",
            None,
        ),
        (
            "saderat",
            "بانک صادرات ایران\nحساب 0105***7890\nواریز مبلغ 5,001,370 ریال\n"
            "مانده 15,000,000 ریال\n1405/10/10 14:25:10\nکد پیگیری: 987654",
            500_137,
            "7890",
            "صادرات",
            "987654",
        ),
        (
            "tejarat",
            "بانک تجارت\nحساب 1234***7890\nواریز: 5,001,370 ریال\n"
            "تاریخ: 1405/10/10 14:25\nمانده: 8,000,000 ریال",
            500_137,
            "7890",
            "تجارت",
            None,
        ),
        (
            "sepah",
            "بانک سپه\nواریز وجه به کارت ****4455\nمبلغ: 5,001,370 ریال\n"
            "تاریخ: 1405/10/10 - 14:25\nمانده: 9,500,000",
            500_137,
            "4455",
            "سپه",
            None,
        ),
        (
            "pasargad",
            "بانک پاسارگاد\nواریز به سپرده 201-800-12345-7890\nمبلغ: 5,001,370 ریال\n"
            "مانده: 40,000,000 ریال\n1405/10/10 14:25:00\nرهگیری: 551234",
            500_137,
            "7890",
            "پاسارگاد",
            "551234",
        ),
        (
            "saman",
            "بانک سامان\nمبلغ 5,001,370 ریال به کارت ***4455 واریز شد.\n"
            "مانده: 30,000,000 ریال\n1405/10/10 14:25",
            500_137,
            "4455",
            "سامان",
            None,
        ),
        (
            "blubank_toman",
            "بلوبانک\nمبلغ ۵۰۰٬۱۳۷ تومان به کارت ****4455 واریز شد\n"
            "موجودی: ۴٬۲۰۰٬۰۰۰ تومان\n۱۴۰۵/۱۰/۱۰ ۱۴:۲۵",
            500_137,
            "4455",
            "بلوبانک (سامان)",
            None,
        ),
    ],
)
def test_parse_major_iranian_bank_templates(
    bank_label: str,
    sms_text: str,
    expected_amount: int,
    expected_last4: str,
    expected_bank: str,
    expected_tracking: str | None,
):
    parsed = parse_bank_sms(sms_text, received_at=DEFAULT_RECEIVED)
    assert parsed.is_deposit is True, f"Failed for {bank_label}: {parsed}"
    assert parsed.amount_toman == expected_amount
    assert parsed.has_exact_toman is True
    assert parsed.last4 == expected_last4
    assert parsed.bank == expected_bank
    assert parsed.tracking_no == expected_tracking
    assert parsed.sms_time is not None
    # 1405/10/10 14:25 Asia/Tehran == 2026-12-31 10:55 UTC
    tehran_dt = parsed.sms_time.astimezone(TEHRAN_TZ)
    assert (tehran_dt.year, tehran_dt.month, tehran_dt.day) == (2026, 12, 31)
    assert (tehran_dt.hour, tehran_dt.minute) == (14, 25)


def test_parse_jalali_year_rollover_at_nowruz():
    # 1406/01/01 00:05 Asia/Tehran == 2027-03-20 20:35 UTC
    received_nowruz = datetime(2027, 3, 20, 20, 35, 0, tzinfo=UTC)
    sms = "بانک ملی\nحساب:0105***7890\nواریز: 2,500,000 ریال\n12/29-23:55"
    parsed = parse_bank_sms(sms, received_at=received_nowruz)
    assert parsed.is_deposit is True
    assert parsed.time_precision == TimePrecision.MINUTE
    assert parsed.sms_time is not None
    # 1405/12/29 23:55 Tehran == 2027-03-20 20:25 UTC (10 min before received_nowruz!)
    assert parsed.sms_time == datetime(2027, 3, 20, 20, 25, 0, tzinfo=UTC)


def test_parse_no_time_uses_received_at():
    sms = "بانک ملت\nواریز به حساب 1234567890\nمبلغ: 5,001,370 ریال"
    parsed = parse_bank_sms(sms, received_at=DEFAULT_RECEIVED)
    assert parsed.is_deposit is True
    assert parsed.time_precision == TimePrecision.RECEIVED
    assert parsed.sms_time == DEFAULT_RECEIVED


@pytest.mark.parametrize(
    "bad_sms",
    [
        "بانک ملی\nواریز: 5,001,370 ریال\nبه کارت: ****4455\nتاریخ: 1405/15/45 29:99",
        "بانک ملت\nواریز: 5,001,370 ریال\nتاریخ: نامشخص",
        "بانک سپه\nواریز: 5,001,370 ریال\nساعت: ??:??",
        "بانک تجارت\nواریز: 5,001,370 ریال\n1405/10/10",
    ],
)
def test_parse_unreadable_time_flags_manual_review(bad_sms: str):
    parsed = parse_bank_sms(bad_sms, received_at=DEFAULT_RECEIVED)
    assert parsed.is_deposit is True
    assert parsed.time_precision == TimePrecision.UNREADABLE
    assert parsed.sms_time is None


def test_non_exact_rial_amount_flagged():
    sms = "بانک ملی\nواریز: 500,137 ریال\nبه کارت: ****4455\n1405/10/10 14:25"
    parsed = parse_bank_sms(sms, received_at=DEFAULT_RECEIVED)
    assert parsed.is_deposit is True
    assert parsed.has_exact_toman is False


@pytest.mark.parametrize(
    "ignored_sms,expected_reason",
    [
        (
            "بانک ملت\nرمز پویا: 849201\nمبلغ: 5,001,370 ریال\nکارت: ****4455",
            "otp",
        ),
        (
            "کد تایید ورود به همراه بانک: 123456",
            "otp",
        ),
        (
            "بانک ملی ایران\nبرداشت از حساب 0105***7890\nمبلغ: 5,001,370 ریال\n1405/10/10 14:25",
            "withdrawal",
        ),
        (
            "بانک سامان\nخرید از پایانه فروشگاهی\nمبلغ: 2,000,000 ریال\n1405/10/10 14:25",
            "withdrawal",
        ),
        (
            "بانک تجارت\nحساب: ***7890\n-5,001,370 ریال\nمانده: 10,000,000",
            "withdrawal",
        ),
        (
            "جشنواره پاییزی! با واریز 1,000,000 تومان در قرعه کشی شرکت کنید. لغو 11",
            "promotional",
        ),
        (
            "سلام، سفارشتون آماده ارسال هست.",
            "not_a_deposit",
        ),
    ],
)
def test_ignore_non_deposit_sms(ignored_sms: str, expected_reason: str):
    parsed = parse_bank_sms(ignored_sms, received_at=DEFAULT_RECEIVED)
    assert parsed.is_deposit is False
    assert parsed.ignore_reason == expected_reason


def test_parse_real_blubank_deposit_and_debit_sms():
    """Real physical BluBank (Saman) SMS captured on 1405.10.10 (T017)."""
    real_deposit = (
        "بلو\n"
        "واریز پول\n"
        "کاربر عزیز، 103,760ریال به حساب شما نشست.\n"
        "موجودی: 5,000,000 ریال\n"
        "۱۶:۰۵\n"
        "۱۴۰۵.۱۰.۱۰"
    )
    parsed = parse_bank_sms(real_deposit, received_at=DEFAULT_RECEIVED)
    assert parsed.is_deposit is True
    assert parsed.bank == "بلوبانک (سامان)"
    assert parsed.amount_toman == 10_376
    assert parsed.raw_amount == 103_760
    assert parsed.currency_unit == "rial"
    assert parsed.has_exact_toman is True
    assert parsed.balance == 500_000
    assert parsed.last4 is None
    assert parsed.time_precision == TimePrecision.MINUTE
    assert parsed.sms_time == datetime(2026, 12, 31, 12, 35, 0, tzinfo=UTC)

    real_debit = (
        "بلو\n"
        "برداشت پول\n"
        "کاربر عزیز، 103,760ریال از حساب شما کم شد.\n"
        "موجودی: 4,896,240 ریال\n"
        "۱۶:۰۶\n"
        "۱۴۰۵.۱۰.۱۰"
    )
    parsed_debit = parse_bank_sms(real_debit, received_at=DEFAULT_RECEIVED)
    assert parsed_debit.is_deposit is False
    assert parsed_debit.ignore_reason == "withdrawal"
