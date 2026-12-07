from celery import shared_task
from django.conf import settings

from .sms import get_sms_backend


@shared_task(
    queue="notify", autoretry_for=(Exception,), retry_backoff=True, max_retries=3
)
def send_otp_sms(phone: str, code: str) -> None:
    minutes = settings.OTP_TTL_SECONDS // 60
    get_sms_backend().send(
        phone,
        f"{code} is your TrueKey login code. It expires in {minutes} minutes. "
        "Do not share it with anyone.",
    )
