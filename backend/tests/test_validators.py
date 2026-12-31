import pytest

from app.core.validators import (
    detect_bank_from_card,
    is_valid_luhn,
    mask_card_number,
    normalize_digits,
    normalize_mobile,
    validate_iranian_card,
    validate_last4,
    validate_webhook_url,
)

VALID_MELLI_CARD = "6037991122334455"
VALID_MELLAT_CARD = "6104337788991121"


def test_normalize_digits_persian_and_arabic():
    assert normalize_digits("۰۱۲۳۴۵۶۷۸۹") == "0123456789"
    assert normalize_digits("٠١٢٣٤٥٦٧٨٩") == "0123456789"
    assert normalize_digits("۵۰۰٬۱۳۷ تومان") == "500٬137 تومان"


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("09123456789", "09123456789"),
        ("۰۹۱۲۳۴۵۶۷۸۹", "09123456789"),
        ("+989123456789", "09123456789"),
        ("0098 912-345-6789", "09123456789"),
        ("989123456789", "09123456789"),
    ],
)
def test_normalize_mobile_valid(raw: str, expected: str):
    assert normalize_mobile(raw) == expected


@pytest.mark.parametrize("raw", ["08123456789", "0912345", "abcdefghijk", ""])
def test_normalize_mobile_invalid(raw: str):
    with pytest.raises(ValueError):
        normalize_mobile(raw)


def test_luhn_and_card_validation():
    assert is_valid_luhn(VALID_MELLI_CARD) is True
    assert is_valid_luhn(VALID_MELLAT_CARD) is True
    assert is_valid_luhn("6037991122334454") is False

    assert validate_iranian_card("۶۰۳۷-۹۹۱۱-۲۲۳۳-۴۴۵۵") == VALID_MELLI_CARD
    with pytest.raises(ValueError):
        validate_iranian_card("6037-9911-2233-4454")
    with pytest.raises(ValueError):
        validate_iranian_card("1234")


def test_bank_detection_and_masking():
    assert detect_bank_from_card(VALID_MELLI_CARD) == "ملی"
    assert detect_bank_from_card(VALID_MELLAT_CARD) == "ملت"
    assert mask_card_number(VALID_MELLI_CARD) == "****-****-****-4455"


def test_validate_last4():
    assert validate_last4("۴۳۲۱") == "4321"
    with pytest.raises(ValueError):
        validate_last4("123")


def test_validate_webhook_url():
    assert validate_webhook_url("https://shop.example.ir/wc-api/varizyar") == (
        "https://shop.example.ir/wc-api/varizyar"
    )
    assert validate_webhook_url("http://localhost:8080/wc-api/varizyar", require_https=False)
    with pytest.raises(ValueError):
        validate_webhook_url("http://shop.example.ir/webhook", require_https=True)
    with pytest.raises(ValueError):
        validate_webhook_url("ftp://shop.example.ir/webhook")
