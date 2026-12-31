"""High-security helpers for email validation, OTP verification, and login rate limiting."""

import hashlib
import hmac
import re
import secrets
from datetime import timedelta

from django.conf import settings
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.utils import timezone

# Standard, strict RFC-like email format requiring realistic local & domain parts.
STANDARD_EMAIL_RE = re.compile(
    r"^[A-Za-z0-9](?:[A-Za-z0-9._%+\-]{0,62}[A-Za-z0-9])?"
    r"@"
    r"(?:[A-Za-z0-9](?:[A-Za-z0-9\-]{0,61}[A-Za-z0-9])?\.)+"
    r"[A-Za-z]{2,24}$"
)

# Common disposable/temporary email providers blocked for organization reward integrity.
DISPOSABLE_EMAIL_DOMAINS = frozenset(
    {
        "mailinator.com",
        "guerrillamail.com",
        "guerrillamail.net",
        "10minutemail.com",
        "tempmail.com",
        "temp-mail.org",
        "throwaway.email",
        "yopmail.com",
        "trashmail.com",
        "sharklasers.com",
        "getnada.com",
        "fakeinbox.com",
        "dispostable.com",
        "maildrop.cc",
    }
)

# Recommended standard email provider examples displayed to users.
STANDARD_EMAIL_EXAMPLES = [
    "firstname.lastname@gmail.com",
    "your.name@outlook.com",
    "player.name@organization.org",
]

# Brute-force protection defaults
LOGIN_MAX_ATTEMPTS = 5
LOGIN_LOCKOUT_SECONDS = 15 * 60  # 15 minutes
OTP_TTL_MINUTES = 10
OTP_MAX_ATTEMPTS = 5
OTP_RESEND_COOLDOWN_SECONDS = 45


def validate_standard_email(raw_email: str) -> str:
    """Validate and normalize a standard email address suitable for verified login & org rewards."""
    email = (raw_email or "").strip().lower()
    if not email:
        return ""
    if len(email) > 254:
        raise ValidationError("Email address is too long (maximum 254 characters).")
    if ".." in email:
        raise ValidationError("Enter a valid standard email address (no consecutive dots).")
    if not STANDARD_EMAIL_RE.match(email):
        raise ValidationError(
            "Enter a proper, standard email format such as firstname.lastname@gmail.com or name@company.com."
        )
    local_part, domain = email.rsplit("@", 1)
    if local_part.startswith(".") or local_part.endswith("."):
        raise ValidationError("Email username cannot start or end with a dot.")
    if domain in DISPOSABLE_EMAIL_DOMAINS:
        raise ValidationError(
            "Temporary or disposable email addresses are not permitted for security & reward eligibility. "
            "Use a standard personal or organization email (e.g. Gmail, Outlook, Yahoo, or your org domain)."
        )
    return email


def get_client_ip(request) -> str:
    """Extract client IP safely (respecting X-Forwarded-For first hop when behind a proxy)."""
    if request is None:
        return "unknown"
    xff = request.META.get("HTTP_X_FORWARDED_FOR", "")
    if xff:
        return xff.split(",")[0].strip()[:64]
    return (request.META.get("REMOTE_ADDR") or "unknown")[:64]


def _rate_key(prefix: str, ip: str, identifier: str) -> str:
    raw = f"{prefix}:{ip}:{(identifier or '').strip().lower()}"
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32]
    return f"sec_{prefix}_{digest}"


def is_login_locked(ip: str, identifier: str) -> tuple[bool, int]:
    """Return (is_locked, remaining_seconds) for an IP + identifier pair."""
    lock_key = _rate_key("login_lock", ip, identifier)
    unlock_at = cache.get(lock_key)
    if unlock_at:
        remaining = int(unlock_at - timezone.now().timestamp())
        if remaining > 0:
            return True, remaining
        cache.delete(lock_key)
    return False, 0


def record_failed_login(ip: str, identifier: str) -> tuple[int, bool]:
    """Increment failed login counter; lock out after LOGIN_MAX_ATTEMPTS. Returns (attempts, locked)."""
    attempts_key = _rate_key("login_fail", ip, identifier)
    attempts = (cache.get(attempts_key) or 0) + 1
    cache.set(attempts_key, attempts, timeout=LOGIN_LOCKOUT_SECONDS)
    if attempts >= LOGIN_MAX_ATTEMPTS:
        lock_key = _rate_key("login_lock", ip, identifier)
        unlock_at = timezone.now().timestamp() + LOGIN_LOCKOUT_SECONDS
        cache.set(lock_key, unlock_at, timeout=LOGIN_LOCKOUT_SECONDS)
        return attempts, True
    return attempts, False


def clear_failed_logins(ip: str, identifier: str) -> None:
    cache.delete(_rate_key("login_fail", ip, identifier))
    cache.delete(_rate_key("login_lock", ip, identifier))


def generate_otp_code() -> str:
    """Cryptographically secure 6-digit OTP code."""
    return f"{secrets.randbelow(900000) + 100000:06d}"


def hash_otp_code(code: str, salt: str) -> str:
    """HMAC-SHA256 hash of an OTP code using SECRET_KEY and per-code salt."""
    key = settings.SECRET_KEY.encode("utf-8")
    msg = f"{salt}:{code.strip()}".encode("utf-8")
    return hmac.new(key, msg, hashlib.sha256).hexdigest()


def verify_otp_hash(code: str, salt: str, expected_hash: str) -> bool:
    actual = hash_otp_code(code, salt)
    return hmac.compare_digest(actual, expected_hash)


def mask_email(email: str | None) -> str:
    if not email or "@" not in email:
        return ""
    local, domain = email.split("@", 1)
    if len(local) <= 2:
        masked_local = local[0] + "*"
    else:
        masked_local = local[0] + ("*" * min(4, len(local) - 2)) + local[-1]
    return f"{masked_local}@{domain}"


def mask_phone(phone: str | None) -> str:
    if not phone:
        return ""
    if len(phone) <= 4:
        return "*" * len(phone)
    return ("*" * (len(phone) - 4)) + phone[-4:]


def otp_expiry_time():
    return timezone.now() + timedelta(minutes=OTP_TTL_MINUTES)
