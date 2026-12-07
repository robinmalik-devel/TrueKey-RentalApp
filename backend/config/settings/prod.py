from .base import *
from .base import env

DEBUG = False
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")  # Nginx terminates TLS
SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
CSRF_TRUSTED_ORIGINS = env.list("CSRF_TRUSTED_ORIGINS")
SECURE_HSTS_SECONDS = 60 * 60 * 24 * 30
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
if OTP_DEV_ECHO_CODE:
    from django.core.exceptions import ImproperlyConfigured

    raise ImproperlyConfigured("OTP_DEV_ECHO_CODE must be off in production.")

if SMS_BACKEND.endswith("ConsoleSMSBackend"):
    from django.core.exceptions import ImproperlyConfigured

    raise ImproperlyConfigured(
        "ConsoleSMSBackend logs OTPs; set SMS_BACKEND to a real provider."
    )
