import pytest
from django.urls import reverse


@pytest.mark.django_db
def test_health_ok(api_client):
    resp = api_client.get(reverse("health"))
    assert resp.status_code == 200
    assert resp.data == {"status": "ok", "checks": {"database": "ok", "cache": "ok"}}


@pytest.mark.django_db
def test_health_reports_cache_failure(api_client, monkeypatch):
    from apps.core import views

    def boom(*a, **kw):
        raise ConnectionError("redis down")

    monkeypatch.setattr(views.cache, "set", boom)
    resp = api_client.get(reverse("health"))
    assert resp.status_code == 503
    assert resp.data["checks"]["cache"] == "error"
