import re

import pytest
from django.urls import reverse
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts import sms
from apps.accounts.models import User

from .factories import UserFactory

pytestmark = pytest.mark.django_db

PHONE = "+919876543210"


def request_code(client, phone=PHONE):
    return client.post(reverse("otp-request"), {"phone": phone}, format="json")


def last_code():
    return re.match(r"\d{6}", sms.outbox[-1][1]).group()


def verify(client, code, phone=PHONE):
    return client.post(
        reverse("otp-verify"), {"phone": phone, "code": code}, format="json"
    )


class TestOTPRequest:
    def test_sends_sms(self, api_client):
        resp = request_code(api_client)
        assert resp.status_code == 202
        assert resp.data == {"expires_in": 300, "resend_after": 60}
        assert sms.outbox[0][0] == PHONE

    @pytest.mark.parametrize(
        "raw", ["98765 43210", "+91-98765-43210", "919876543210", "09876543210"]
    )
    def test_normalizes_phone(self, api_client, raw):
        assert request_code(api_client, raw).status_code == 202
        assert sms.outbox[0][0] == PHONE

    @pytest.mark.parametrize("raw", ["12345", "+911234567890", "+14155550100", "abc"])
    def test_rejects_invalid_phone(self, api_client, raw):
        assert request_code(api_client, raw).status_code == 400
        assert sms.outbox == []

    def test_resend_cooldown(self, api_client):
        request_code(api_client)
        resp = request_code(api_client)
        assert resp.status_code == 429
        assert resp["Retry-After"] == "60"
        assert len(sms.outbox) == 1

    def test_hourly_cap_per_phone(self, api_client, settings):
        settings.OTP_RESEND_COOLDOWN_SECONDS = (
            0  # cache.add with timeout 0 expires at once
        )
        for _ in range(5):
            assert request_code(api_client).status_code == 202
        assert request_code(api_client).status_code == 429
        assert len(sms.outbox) == 5


class TestOTPVerify:
    def test_new_user_signup(self, api_client):
        request_code(api_client)
        resp = verify(api_client, last_code())
        assert resp.status_code == 200
        assert resp.data["is_new_user"] is True
        assert resp.data["user"]["phone"] == PHONE
        assert resp.data["user"]["role"] == "tenant"
        user = User.objects.get(phone=PHONE)
        assert not user.has_usable_password()
        assert user.last_login is not None

    def test_existing_user_login(self, api_client):
        UserFactory(phone=PHONE)
        request_code(api_client)
        resp = verify(api_client, last_code())
        assert resp.status_code == 200
        assert resp.data["is_new_user"] is False
        assert User.objects.count() == 1

    def test_wrong_code(self, api_client):
        request_code(api_client)
        wrong = "000000" if last_code() != "000000" else "111111"
        resp = verify(api_client, wrong)
        assert resp.status_code == 400
        assert not User.objects.exists()

    def test_no_code_requested(self, api_client):
        assert verify(api_client, "123456").status_code == 400

    def test_code_is_single_use(self, api_client):
        request_code(api_client)
        code = last_code()
        assert verify(api_client, code).status_code == 200
        assert verify(api_client, code).status_code == 400

    def test_locks_after_max_attempts(self, api_client):
        request_code(api_client)
        code = last_code()
        wrong = "000000" if code != "000000" else "111111"
        for _ in range(5):
            assert verify(api_client, wrong).status_code == 400
        resp = verify(api_client, code)  # right code, but too late
        assert resp.status_code == 400
        assert "Too many" in resp.data["code"][0]

    def test_code_for_other_phone_rejected(self, api_client):
        request_code(api_client)
        code = last_code()
        assert verify(api_client, code, phone="+919999999999").status_code == 400

    @pytest.mark.parametrize("status", [User.Status.SUSPENDED, User.Status.BANNED])
    def test_blocked_user_gets_no_tokens(self, api_client, status):
        UserFactory(phone=PHONE, status=status)
        request_code(api_client)
        resp = verify(api_client, last_code())
        assert resp.status_code == 403
        assert "access" not in resp.data


class TestTokens:
    def test_refresh(self, api_client):
        user = UserFactory()
        refresh = RefreshToken.for_user(user)
        resp = api_client.post(
            reverse("token-refresh"), {"refresh": str(refresh)}, format="json"
        )
        assert resp.status_code == 200
        assert "access" in resp.data

    def test_refresh_rejected_after_ban(self, api_client):
        user = UserFactory()
        refresh = RefreshToken.for_user(user)
        user.status = User.Status.BANNED
        user.save()
        resp = api_client.post(
            reverse("token-refresh"), {"refresh": str(refresh)}, format="json"
        )
        assert resp.status_code == 401

    def test_access_token_rejected_after_suspension(self, api_client):
        user = UserFactory()
        access = RefreshToken.for_user(user).access_token
        user.status = User.Status.SUSPENDED
        user.save()
        api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
        assert api_client.get(reverse("me")).status_code == 401


class TestMe:
    @pytest.fixture
    def user(self):
        return UserFactory(name="")

    @pytest.fixture
    def client(self, api_client, user):
        api_client.force_authenticate(user)
        return api_client

    def test_requires_auth(self, api_client):
        assert api_client.get(reverse("me")).status_code == 401

    def test_get(self, client, user):
        resp = client.get(reverse("me"))
        assert resp.status_code == 200
        assert resp.data["phone"] == user.phone

    def test_patch_name_and_role(self, client, user):
        resp = client.patch(
            reverse("me"), {"name": "Asha", "role": "owner"}, format="json"
        )
        assert resp.status_code == 200
        user.refresh_from_db()
        assert (user.name, user.role) == ("Asha", "owner")

    @pytest.mark.parametrize("role", ["verifier", "admin"])
    def test_cannot_self_promote(self, client, user, role):
        assert (
            client.patch(reverse("me"), {"role": role}, format="json").status_code
            == 400
        )
        user.refresh_from_db()
        assert user.role == "tenant"

    def test_read_only_fields_ignored(self, client, user):
        client.patch(
            reverse("me"),
            {"phone": "+919111111111", "status": "banned", "trust_level": 5},
            format="json",
        )
        user.refresh_from_db()
        assert (user.phone, user.status, user.trust_level) != (
            "+919111111111",
            "banned",
            5,
        )

    def test_put_not_allowed(self, client):
        assert (
            client.put(reverse("me"), {"name": "x"}, format="json").status_code == 405
        )


class TestLogoutAndRotation:
    def _login(self, client):
        request_code(client)
        return verify(client, last_code()).data

    def test_logout_blacklists_refresh_token(self, api_client):
        tokens = self._login(api_client)
        resp = api_client.post(
            reverse("logout"), {"refresh": tokens["refresh"]}, format="json"
        )
        assert resp.status_code == 200
        resp = api_client.post(
            reverse("token-refresh"), {"refresh": tokens["refresh"]}, format="json"
        )
        assert resp.status_code == 401

    def test_refresh_rotates_and_old_token_dies(self, api_client):
        tokens = self._login(api_client)
        first = api_client.post(
            reverse("token-refresh"), {"refresh": tokens["refresh"]}, format="json"
        )
        assert first.status_code == 200
        assert first.data["refresh"] != tokens["refresh"]
        replay = api_client.post(
            reverse("token-refresh"), {"refresh": tokens["refresh"]}, format="json"
        )
        assert replay.status_code == 401


class TestDevEcho:
    def test_code_not_echoed_by_default(self, api_client):
        assert "dev_code" not in request_code(api_client).data

    def test_code_echoed_when_enabled(self, api_client, settings):
        settings.OTP_DEV_ECHO_CODE = True
        resp = request_code(api_client)
        assert resp.data["dev_code"] == last_code()
