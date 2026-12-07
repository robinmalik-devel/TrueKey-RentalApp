import pytest
from django.core.cache import cache
from rest_framework.test import APIClient

from apps.accounts import sms


@pytest.fixture(autouse=True)
def _clean_state():
    cache.clear()
    sms.outbox.clear()
    yield


@pytest.fixture
def api_client():
    return APIClient()
