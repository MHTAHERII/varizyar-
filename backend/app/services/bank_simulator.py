import secrets
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

import jdatetime

from app.core.security import ensure_utc, utc_now
from app.services.sms_parser import TEHRAN_TZ


class SimulationScenario(StrEnum):
    DEPOSIT = "deposit"
    WITHDRAWAL = "withdrawal"
    OTP = "otp"
    PROMOTIONAL = "promotional"


@dataclass(frozen=True)
class SimulatedBankInfo:
    code: str
    name: str
    sender: str
    currency: str  # "rial" | "toman"


SIMULATED_BANKS: dict[str, SimulatedBankInfo] = {
    "melli": SimulatedBankInfo("melli", "بانک ملی ایران", "BMI", "rial"),
    "mellat": SimulatedBankInfo("mellat", "بانک ملت", "BankMellat", "rial"),
    "saderat": SimulatedBankInfo("saderat", "بانک صادرات ایران", "BSI", "rial"),
    "tejarat": SimulatedBankInfo("tejarat", "بانک تجارت", "TejaratBank", "rial"),
    "sepah": SimulatedBankInfo("sepah", "بانک سپه", "BankSepah", "rial"),
    "pasargad": SimulatedBankInfo("pasargad", "بانک پاسارگاد", "BPI", "rial"),
    "saman": SimulatedBankInfo("saman", "بانک سامان", "SamanBank", "rial"),
    "blubank": SimulatedBankInfo("blubank", "بلوبانک (سامان)", "BluBank", "toman"),
}


@dataclass(frozen=True)
class GeneratedBankSMS:
    bank_code: str
    bank_name: str
    sender: str
    raw_text: str


def _format_jalali_datetime(
    dt_utc: datetime,
    *,
    omit_year: bool = False,
    omit_seconds: bool = False,
    short_year: bool = False,
) -> tuple[str, str]:
    tehran = ensure_utc(dt_utc).astimezone(TEHRAN_TZ)
    jdt = jdatetime.datetime.fromgregorian(datetime=tehran.replace(tzinfo=None))

    if omit_year:
        date_str = f"{jdt.month:02d}/{jdt.day:02d}"
    elif short_year:
        date_str = f"{jdt.year % 100:02d}/{jdt.month:02d}/{jdt.day:02d}"
    else:
        date_str = f"{jdt.year:04d}/{jdt.month:02d}/{jdt.day:02d}"

    if omit_seconds:
        time_str = f"{jdt.hour:02d}:{jdt.minute:02d}"
    else:
        time_str = f"{jdt.hour:02d}:{jdt.minute:02d}:{jdt.second:02d}"

    return date_str, time_str


def generate_bank_sms(
    *,
    bank_code: str,
    amount_toman: int,
    last4: str | None = "4455",
    account_last4: str | None = None,
    scenario: SimulationScenario = SimulationScenario.DEPOSIT,
    sms_time: datetime | None = None,
    omit_year: bool = False,
    omit_seconds: bool = False,
    include_last4: bool = True,
) -> GeneratedBankSMS:
    """Generate a realistic Iranian bank SMS matching real bank templates (FR-31)."""
    code = bank_code.strip().lower()
    if code not in SIMULATED_BANKS:
        raise ValueError(f"بانک انتخاب‌شده پشتیبانی نمی‌شود: {bank_code}")

    info = SIMULATED_BANKS[code]
    effective_time = ensure_utc(sms_time) if sms_time else utc_now()
    date_str, time_str = _format_jalali_datetime(
        effective_time,
        omit_year=omit_year,
        omit_seconds=omit_seconds,
        short_year=(code == "mellat" and not omit_year),
    )

    amount_rial = amount_toman * 10
    balance_rial = amount_rial + 15_400_000
    balance_toman = amount_toman + 4_250_000
    tracking_no = str(secrets.randbelow(900_000) + 100_000)
    card_suffix = (last4 or "4455")[-4:]
    acct_suffix = (account_last4 or card_suffix)[-4:]

    if scenario == SimulationScenario.OTP:
        otp_code = str(secrets.randbelow(900_000) + 100_000)
        text = (
            f"{info.name}\n"
            f"رمز پویا: {otp_code}\n"
            f"مبلغ: {amount_rial:,} ریال\n"
            f"کارت: ****{card_suffix}\n"
            "این رمز محرمانه است."
        )
        return GeneratedBankSMS(code, info.name, info.sender, text)

    if scenario == SimulationScenario.PROMOTIONAL:
        text = (
            f"{info.name}\n"
            f"جشنواره ویژه! با واریز {amount_toman:,} تومان در قرعه کشی شرکت کنید.\n"
            "لغو 11"
        )
        return GeneratedBankSMS(code, info.name, info.sender, text)

    if scenario == SimulationScenario.WITHDRAWAL:
        text = (
            f"{info.name}\n"
            f"برداشت از حساب ***{acct_suffix}\n"
            f"مبلغ: {amount_rial:,} ریال\n"
            f"مانده: {balance_rial:,} ریال\n"
            f"{date_str} {time_str}"
        )
        return GeneratedBankSMS(code, info.name, info.sender, text)

    # Realistic DEPOSIT templates per bank
    if code == "melli":
        card_line = f"به کارت: 6037****{card_suffix}\n" if include_last4 else ""
        text = (
            "بانک ملی ایران\n"
            "انتقال وجه\n"
            f"واریز: {amount_rial:,} ریال\n"
            f"{card_line}"
            f"مانده: {balance_rial:,}\n"
            f"{date_str}-{time_str}\n"
            f"پیگیری: {tracking_no}"
        )
    elif code == "mellat":
        acct_line = f"واریز به حساب 123456{acct_suffix}\n" if include_last4 else "واریز به حساب\n"
        text = (
            "بانک ملت\n"
            f"{acct_line}"
            f"مبلغ: {amount_rial:,} ریال\n"
            f"مانده: {balance_rial:,} ریال\n"
            f"تاریخ: {date_str} ساعت: {time_str}"
        )
    elif code == "saderat":
        acct_line = f"حساب 0105***{acct_suffix}\n" if include_last4 else ""
        text = (
            "بانک صادرات ایران\n"
            f"{acct_line}"
            f"واریز مبلغ {amount_rial:,} ریال\n"
            f"مانده {balance_rial:,} ریال\n"
            f"{date_str} {time_str}\n"
            f"کد پیگیری: {tracking_no}"
        )
    elif code == "tejarat":
        acct_line = f"حساب 1234***{acct_suffix}\n" if include_last4 else ""
        text = (
            "بانک تجارت\n"
            f"{acct_line}"
            f"واریز: {amount_rial:,} ریال\n"
            f"تاریخ: {date_str} {time_str}\n"
            f"مانده: {balance_rial:,} ریال"
        )
    elif code == "sepah":
        card_line = f"واریز وجه به کارت ****{card_suffix}\n" if include_last4 else "واریز وجه\n"
        text = (
            "بانک سپه\n"
            f"{card_line}"
            f"مبلغ: {amount_rial:,} ریال\n"
            f"تاریخ: {date_str} - {time_str}\n"
            f"مانده: {balance_rial:,}"
        )
    elif code == "pasargad":
        acct_line = (
            f"واریز به سپرده 201-800-12345-{acct_suffix}\n" if include_last4 else "واریز به سپرده\n"
        )
        text = (
            "بانک پاسارگاد\n"
            f"{acct_line}"
            f"مبلغ: {amount_rial:,} ریال\n"
            f"مانده: {balance_rial:,} ریال\n"
            f"{date_str} {time_str}\n"
            f"رهگیری: {tracking_no}"
        )
    elif code == "saman":
        target = f"به کارت ***{card_suffix} " if include_last4 else ""
        text = (
            "بانک سامان\n"
            f"مبلغ {amount_rial:,} ریال {target}واریز شد.\n"
            f"مانده: {balance_rial:,} ریال\n"
            f"{date_str} {time_str}"
        )
    else:  # blubank (Toman!)
        target = f"به کارت ****{card_suffix} " if include_last4 else "به حساب شما "
        text = (
            "بلوبانک\n"
            f"مبلغ {amount_toman:,} تومان {target}واریز شد\n"
            f"موجودی: {balance_toman:,} تومان\n"
            f"{date_str} {time_str}"
        )

    return GeneratedBankSMS(code, info.name, info.sender, text)
