import re
from typing import Any

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
VALID_ENGINES = {"custom_ml"}
VALID_SENTIMENTS = {"positive", "negative", "neutral"}
FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


class InputValidationError(ValueError):
    def __init__(self, message: str, field: str | None = None):
        super().__init__(message)
        self.message = message
        self.field = field


def validate_email(raw_email: str | None) -> str:
    email = (raw_email or "").strip().lower()
    if not email or len(email) > 255 or not EMAIL_RE.match(email):
        raise InputValidationError("Please enter a valid email address.", field="email")
    return email


def validate_full_name(raw_name: str | None) -> str:
    name = " ".join((raw_name or "").strip().split())
    if len(name) < 2 or len(name) > 120:
        raise InputValidationError("Full name must be between 2 and 120 characters.", field="full_name")
    return name


def validate_password(raw_password: str | None) -> str:
    password = raw_password or ""
    if len(password) < 8 or len(password) > 128:
        raise InputValidationError("Password must be between 8 and 128 characters.", field="password")
    if not any(ch.isalpha() for ch in password) or not any(ch.isdigit() for ch in password):
        raise InputValidationError("Password must include at least one letter and one number.", field="password")
    return password


def validate_engine_mode(raw_mode: str | None) -> str:
    mode = (raw_mode or "custom_ml").strip().lower()
    if mode not in VALID_ENGINES:
        raise InputValidationError(
            "Analysis engine must be 'custom_ml'.",
            field="engine",
        )
    return mode


def validate_review_payload(payload: dict[str, Any] | None, max_chars: int = 5000) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise InputValidationError("Request body must be a valid JSON object.")

    review_text = (payload.get("review_text") or "").strip()
    if not review_text:
        raise InputValidationError("Review text cannot be empty.", field="review_text")
    if len(review_text) < 3:
        raise InputValidationError("Review text must be at least 3 characters long.", field="review_text")
    if len(review_text) > max_chars:
        raise InputValidationError(
            f"Review text exceeds the maximum allowed length of {max_chars} characters.",
            field="review_text",
        )

    product_name = (payload.get("product_name") or "").strip() or None
    if product_name and len(product_name) > 150:
        raise InputValidationError("Product name cannot exceed 150 characters.", field="product_name")

    product_category = (payload.get("product_category") or "").strip() or None
    if product_category and len(product_category) > 100:
        raise InputValidationError("Product category cannot exceed 100 characters.", field="product_category")

    engine = validate_engine_mode(payload.get("engine"))

    return {
        "review_text": review_text,
        "product_name": product_name,
        "product_category": product_category,
        "engine": engine,
    }


def sanitize_csv_cell(value: Any) -> str:
    if value is None:
        return ""
    text = str(value)
    if text.startswith(FORMULA_PREFIXES):
        return f"'{text}"
    return text
