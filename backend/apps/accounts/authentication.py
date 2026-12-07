from django.utils.translation import gettext_lazy as _
from rest_framework_simplejwt.authentication import (
    JWTAuthentication as BaseJWTAuthentication,
)
from rest_framework_simplejwt.exceptions import AuthenticationFailed


def user_can_authenticate(user):
    """SimpleJWT USER_AUTHENTICATION_RULE: used when refreshing tokens."""
    return user is not None and user.can_log_in


class JWTAuthentication(BaseJWTAuthentication):
    """Also rejects access tokens of users suspended or banned after login."""

    def get_user(self, validated_token):
        user = super().get_user(validated_token)
        if not user.can_log_in:
            raise AuthenticationFailed(_("Account is disabled."), code="user_inactive")
        return user
