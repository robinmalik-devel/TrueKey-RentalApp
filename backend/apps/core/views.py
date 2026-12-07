import logging

from django.core.cache import cache
from django.db import connection
from drf_spectacular.utils import extend_schema
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

logger = logging.getLogger(__name__)


class HealthView(APIView):
    """Liveness plus dependency check for load balancers and uptime monitors."""

    authentication_classes = ()
    permission_classes = (AllowAny,)

    @extend_schema(exclude=True)
    def get(self, request):
        checks = {"database": self._check(self._db), "cache": self._check(self._cache)}
        healthy = all(v == "ok" for v in checks.values())
        return Response(
            {"status": "ok" if healthy else "degraded", "checks": checks},
            status=200 if healthy else 503,
        )

    @staticmethod
    def _check(fn):
        try:
            fn()
            return "ok"
        except Exception:
            logger.exception("Health check failed: %s", fn.__name__)
            return "error"

    @staticmethod
    def _db():
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")

    @staticmethod
    def _cache():
        cache.set("health:ping", "1", timeout=5)
        if cache.get("health:ping") != "1":
            raise RuntimeError("cache round-trip failed")
