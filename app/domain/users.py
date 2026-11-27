"""用户字段契约。预约校验仍唯一复用booking领域模块。"""
import re

from email_validator import EmailNotValidError, validate_email
from werkzeug.security import generate_password_hash

from app.domain.booking import RuleViolation


def normalize_profile(email, phone):
    try:
        normalized = validate_email(email.strip(), check_deliverability=False).normalized.lower()
    except (EmailNotValidError, AttributeError):
        raise RuleViolation("INVALID_EMAIL") from None
    if not isinstance(phone, str) or re.fullmatch(r"1[3-9][0-9]{9}", phone.strip()) is None:
        raise RuleViolation("INVALID_PHONE")
    return normalized, phone.strip()


def registration_values(username, password, email, phone):
    if not isinstance(username, str) or re.fullmatch(r"[A-Za-z0-9_]{3,20}", username.strip()) is None:
        raise RuleViolation("INVALID_USERNAME")
    if (not isinstance(password, str) or not 8 <= len(password) <= 32
            or re.search(r"[A-Za-z]", password) is None or re.search(r"[0-9]", password) is None):
        raise RuleViolation("INVALID_PASSWORD")
    normalized_email, normalized_phone = normalize_profile(email, phone)
    return dict(username=username.strip().lower(), email=normalized_email, phone=normalized_phone,
                password_hash=generate_password_hash(password))
