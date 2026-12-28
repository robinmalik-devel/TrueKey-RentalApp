"""One-time login codes, stored hashed in the cache (Redis).

Keys per phone:
  otp:code:<phone>      HMAC of the current code, expires after OTP_TTL_SECONDS
  otp:attempts:<phone>  wrong guesses against the current code
  otp:cooldown:<phone>  present while a resend is not allowed
  otp:hourly:<phone>    codes sent in the current hour
"""

import hashlib
import hmac
import secrets

from django.conf import settings
from django.core.cache import cache

from .tasks import send_otp_sms


class OTPError(Exception):
    pass


class OTPThrottled(OTPError):
    def __init__(self, wait: int):
        super().__init__(f"Try again in {wait} seconds.")
        self.wait = wait


class OTPInvalid(OTPError):
    """Wrong, expired or never requested."""


class OTPAttemptsExceeded(OTPError):
    pass


def _key(kind: str, phone: str) -> str:
    return f"otp:{kind}:{phone}"


def _hash(phone: str, code: str) -> str:
    return hmac.new(
        settings.SECRET_KEY.encode(), f"{phone}:{code}".encode(), hashlib.sha256
    ).hexdigest()


def request_otp(phone: str) -> str:
    """Generate a code for `phone`, queue the SMS and return the code.

    Raises OTPThrottled. Callers must not expose the code outside dev.
    """
    cooldown = settings.OTP_RESEND_COOLDOWN_SECONDS
    if not cache.add(_key("cooldown", phone), 1, timeout=cooldown):
        raise OTPThrottled(cooldown)

    hourly_key = _key("hourly", phone)
    cache.add(hourly_key, 0, timeout=60 * 60)
    if cache.incr(hourly_key) > settings.OTP_MAX_REQUESTS_PER_HOUR:
        raise OTPThrottled(60 * 60)

    code = f"{secrets.randbelow(10**settings.OTP_LENGTH):0{settings.OTP_LENGTH}d}"
    cache.set(_key("code", phone), _hash(phone, code), timeout=settings.OTP_TTL_SECONDS)
    cache.delete(_key("attempts", phone))
    send_otp_sms.delay(phone, code)
    return code


def verify_otp(phone: str, code: str) -> None:
    """Consume the code if it matches. Raises OTPInvalid or OTPAttemptsExceeded."""
    code_key = _key("code", phone)
    stored = cache.get(code_key)
    if stored is None:
        raise OTPInvalid

    attempts_key = _key("attempts", phone)
    cache.add(attempts_key, 0, timeout=settings.OTP_TTL_SECONDS)
    if cache.incr(attempts_key) > settings.OTP_MAX_ATTEMPTS:
        cache.delete_many([code_key, attempts_key])
        raise OTPAttemptsExceeded

    if not hmac.compare_digest(stored, _hash(phone, code)):
        raise OTPInvalid

    # delete() reports whether the key existed, so a code works only once
    # even if two verify requests race.
    if not cache.delete(code_key):
        raise OTPInvalid
    cache.delete(attempts_key)
