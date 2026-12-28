from django.conf import settings
from django.contrib.auth.models import update_last_login
from django.db import IntegrityError, transaction
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import generics, serializers, status
from rest_framework.exceptions import PermissionDenied, Throttled, ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from . import otp
from .models import User
from .serializers import (
    MeSerializer,
    OTPRequestSerializer,
    OTPVerifySerializer,
    TokenPairSerializer,
)


class PublicAuthView(APIView):
    authentication_classes = ()
    permission_classes = (AllowAny,)
    throttle_classes = (ScopedRateThrottle,)


class OTPRequestView(PublicAuthView):
    """Send a login code by SMS. Responds the same whether or not the number has an account."""

    throttle_scope = "otp_request"

    @extend_schema(
        request=OTPRequestSerializer,
        responses={
            202: inline_serializer(
                "OTPRequested",
                {
                    "expires_in": serializers.IntegerField(),
                    "resend_after": serializers.IntegerField(),
                },
            )
        },
    )
    def post(self, request):
        serializer = OTPRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            code = otp.request_otp(serializer.validated_data["phone"])
        except otp.OTPThrottled as exc:
            raise Throttled(wait=exc.wait) from exc
        body = {
            "expires_in": settings.OTP_TTL_SECONDS,
            "resend_after": settings.OTP_RESEND_COOLDOWN_SECONDS,
        }
        if settings.OTP_DEV_ECHO_CODE:
            body["dev_code"] = code
        return Response(body, status=status.HTTP_202_ACCEPTED)


class OTPVerifyView(PublicAuthView):
    """Exchange a phone number and code for JWTs. Creates the account on first login."""

    throttle_scope = "otp_verify"

    @extend_schema(request=OTPVerifySerializer, responses={200: TokenPairSerializer})
    def post(self, request):
        serializer = OTPVerifySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        phone = serializer.validated_data["phone"]

        try:
            otp.verify_otp(phone, serializer.validated_data["code"])
        except otp.OTPAttemptsExceeded as exc:
            raise ValidationError(
                {"code": ["Too many wrong attempts. Request a new code."]},
                code="otp_locked",
            ) from exc
        except otp.OTPInvalid as exc:
            raise ValidationError(
                {"code": ["Invalid or expired code."]}, code="otp_invalid"
            ) from exc

        user, is_new = self._get_or_create_user(phone)
        if not user.can_log_in:
            raise PermissionDenied("This account is disabled. Contact support.")

        refresh = RefreshToken.for_user(user)
        update_last_login(None, user)
        return Response(
            {
                "access": str(refresh.access_token),
                "refresh": str(refresh),
                "is_new_user": is_new,
                "user": MeSerializer(user).data,
            }
        )

    @staticmethod
    def _get_or_create_user(phone):
        try:
            return User.objects.get(phone=phone), False
        except User.DoesNotExist:
            pass
        try:
            with transaction.atomic():
                return User.objects.create_user(phone=phone), True
        except IntegrityError:  # created by a concurrent request
            return User.objects.get(phone=phone), False


class MeView(generics.RetrieveUpdateAPIView):
    """The logged-in user's profile. PATCH name, and role (tenant or owner)."""

    serializer_class = MeSerializer
    http_method_names = ("get", "patch", "head", "options")

    def get_object(self):
        return self.request.user
