"""Pluggable SMS sending. Pick the class with settings.SMS_BACKEND."""

import logging

from django.conf import settings
from django.utils.module_loading import import_string

logger = logging.getLogger(__name__)


class BaseSMSBackend:
    def send(self, phone: str, message: str) -> None:
        raise NotImplementedError


class ConsoleSMSBackend(BaseSMSBackend):
    """Dev only: writes the message (including OTPs) to the log."""

    def send(self, phone, message):
        logger.warning("SMS to %s: %s", phone, message)


outbox: list[tuple[str, str]] = []


class LocmemSMSBackend(BaseSMSBackend):
    """Tests: collects messages in sms.outbox."""

    def send(self, phone, message):
        outbox.append((phone, message))


def get_sms_backend() -> BaseSMSBackend:
    return import_string(settings.SMS_BACKEND)()
