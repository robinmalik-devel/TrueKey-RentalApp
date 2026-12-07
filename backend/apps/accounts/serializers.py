import re

from django.conf import settings
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from .models import User, indian_mobile


def normalize_phone(raw: str) -> str:
    """Accept '98765 43210', '+91-98765-43210', '919876543210' and return '+919876543210'."""
    digits = re.sub(r"[\s\-()]", "", raw)
    if digits.startswith("+"):
        phone = digits
    elif len(digits) == 12 and digits.startswith("91"):
        phone = "+" + digits
    elif len(digits) == 11 and digits.startswith("0"):
        phone = "+91" + digits[1:]
    else:
        phone = "+91" + digits
    try:
        indian_mobile(phone)
    except DjangoValidationError as exc:
        raise serializers.ValidationError(exc.messages) from exc
    return phone


class PhoneField(serializers.CharField):
    def to_internal_value(self, data):
        return normalize_phone(super().to_internal_value(data))


class OTPRequestSerializer(serializers.Serializer):
    phone = PhoneField(max_length=20)


class OTPVerifySerializer(serializers.Serializer):
    phone = PhoneField(max_length=20)
    code = serializers.RegexField(rf"^\d{{{settings.OTP_LENGTH}}}$")


class MeSerializer(serializers.ModelSerializer):
    SELF_SERVICE_ROLES = (User.Role.TENANT, User.Role.OWNER)

    class Meta:
        model = User
        fields = ("id", "phone", "name", "role", "status", "trust_level", "created_at")
        read_only_fields = ("id", "phone", "status", "trust_level", "created_at")

    def validate_role(self, value):
        if value not in self.SELF_SERVICE_ROLES:
            raise serializers.ValidationError("Choose tenant or owner.")
        if self.instance and self.instance.role not in self.SELF_SERVICE_ROLES:
            raise serializers.ValidationError(
                "Staff roles can only be changed by an admin."
            )
        return value


class TokenPairSerializer(serializers.Serializer):
    """Response shape of OTP verify, for the API schema."""

    access = serializers.CharField()
    refresh = serializers.CharField()
    is_new_user = serializers.BooleanField()
    user = MeSerializer()
