from .base import *

DEBUG = True
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "0.0.0.0"]
CORS_ALLOWED_ORIGINS = ["http://localhost:5173"]  # Vite dev server
OTP_DEV_ECHO_CODE = True
# Testing login locally hits the per-IP OTP limits quickly; keep them loose here.
REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"] = {"otp_request": "300/hour", "otp_verify": "600/hour"}
