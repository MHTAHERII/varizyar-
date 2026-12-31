import logging
import re

from app.core.validators import normalize_digits

# Matches 16-digit PANs with optional spaces or dashes (including Persian/Arabic numerals)
_PAN_PATTERN = re.compile(r"(?<!\d)(?:[0-9۰-۹٠-٩]{4}[\s\-]?){3}([0-9۰-۹٠-٩]{4})(?!\d)")
_TOKEN_PATTERN = re.compile(r"\b(vy_live_|vy_dev_|whsec_)[A-Za-z0-9_\-]{8,}\b")
_BEARER_PATTERN = re.compile(r"(Bearer\s+)[A-Za-z0-9\-._~+/]+=*", re.IGNORECASE)


def redact_sensitive_text(text: str) -> str:
    """Mask 16-digit card numbers and secret tokens before logging (NFR-02)."""
    masked = _PAN_PATTERN.sub(
        lambda m: f"****-****-****-{normalize_digits(m.group(1))}",
        text,
    )
    masked = _TOKEN_PATTERN.sub(lambda m: f"{m.group(1)}***REDACTED***", masked)
    masked = _BEARER_PATTERN.sub(r"\1***REDACTED***", masked)
    return masked


class SensitiveDataFilter(logging.Filter):
    """Logging filter preventing card PANs and secrets from leaking into logs."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = redact_sensitive_text(record.msg)
        if record.args:
            if isinstance(record.args, dict):
                record.args = {
                    k: redact_sensitive_text(v) if isinstance(v, str) else v
                    for k, v in record.args.items()
                }
            elif isinstance(record.args, tuple):
                record.args = tuple(
                    redact_sensitive_text(arg) if isinstance(arg, str) else arg
                    for arg in record.args
                )
        return True


def configure_logging(level: int = logging.INFO) -> None:
    """Configure application logging with mandatory PAN/secret masking."""
    root = logging.getLogger()
    root.setLevel(level)
    if not root.handlers:
        handler = logging.StreamHandler()
        formatter = logging.Formatter("%(asctime)s %(levelname)s [%(name)s] %(message)s")
        handler.setFormatter(formatter)
        root.addHandler(handler)

    mask_filter = SensitiveDataFilter()
    for handler in root.handlers:
        if not any(isinstance(f, SensitiveDataFilter) for f in handler.filters):
            handler.addFilter(mask_filter)
