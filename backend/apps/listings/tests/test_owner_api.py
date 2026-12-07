from datetime import timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.accounts.tests.factories import UserFactory
from apps.listings.models import Listing

from .factories import ListingFactory

pytestmark = pytest.mark.django_db

LIST_URL = reverse("my-listing-list")


def detail_url(listing):
    return reverse("my-listing-detail", args=[listing.id])


def action_url(listing, name):
    return reverse(f"my-listing-{name}", args=[listing.id])


def valid_payload(**overrides):
    payload = {
        "title": "2 BHK near Koramangala water tank",
        "description": "Bright flat, quiet lane.",
        "property_type": "apartment",
        "bedrooms": 2,
        "bathrooms": 2,
        "area_sqft": 1100,
        "furnishing": "semi",
        "floor": 3,
        "total_floors": 6,
        "rent": 32000,
        "deposit": 96000,
        "maintenance": 2500,
        "available_from": str(timezone.localdate() + timedelta(days=10)),
        "address_line": "Flat 302, 5th Cross",
        "locality": "Koramangala",
        "city": "bengaluru",
        "pincode": "560034",
        "location": {"lat": 12.9352, "lng": 77.6245},
        "preferences": ["families", "couples", "families"],
        "safety_features": ["gated"],
        "amenities": ["lift", "parking"],
    }
    payload.update(overrides)
    return payload


@pytest.fixture
def owner():
    return UserFactory(role=User.Role.OWNER)


@pytest.fixture
def client(api_client, owner):
    api_client.force_authenticate(owner)
    return api_client


class TestAccess:
    def test_requires_login(self, api_client):
        assert api_client.get(LIST_URL).status_code == 401

    def test_tenants_cannot_list(self, api_client):
        api_client.force_authenticate(UserFactory(role=User.Role.TENANT))
        resp = api_client.post(LIST_URL, valid_payload(), format="json")
        assert resp.status_code == 403
        assert "owner" in resp.data["detail"]

    def test_only_sees_own_listings(self, client, owner):
        mine = ListingFactory(owner=owner, status=Listing.Status.DRAFT)
        other = ListingFactory()
        ids = {r["id"] for r in client.get(LIST_URL).data["results"]}
        assert ids == {str(mine.id)}
        assert client.get(detail_url(other)).status_code == 404
        assert (
            client.patch(detail_url(other), {"rent": 1}, format="json").status_code
            == 404
        )


class TestCreate:
    def test_creates_draft_owned_by_caller(self, client, owner):
        resp = client.post(LIST_URL, valid_payload(), format="json")
        assert resp.status_code == 201, resp.data
        listing = Listing.objects.get(id=resp.data["id"])
        assert listing.owner == owner
        assert listing.status == Listing.Status.DRAFT
        assert listing.city == "Bengaluru"  # normalised
        assert listing.preferences == ["families", "couples"]  # deduped
        assert (round(listing.location.y, 4), round(listing.location.x, 4)) == (
            12.9352,
            77.6245,
        )
        assert (
            resp.data["address_line"] == "Flat 302, 5th Cross"
        )  # owner sees private fields

    def test_ignores_status_in_payload(self, client):
        resp = client.post(LIST_URL, valid_payload(status="live"), format="json")
        assert resp.data["status"] == "draft"

    def test_draft_not_public(self, client, api_client):
        client.post(LIST_URL, valid_payload(), format="json")
        api_client.force_authenticate(None)
        assert api_client.get(reverse("listing-list")).data["count"] == 0

    @pytest.mark.parametrize(
        ("overrides", "field"),
        [
            ({"city": "Shimla"}, "city"),
            (
                {"location": {"lat": 19.07, "lng": 72.87}},
                "location",
            ),  # Mumbai pin, Bengaluru city
            ({"location": "here"}, "location"),
            ({"preferences": []}, "preferences"),
            ({"preferences": ["aliens"]}, "preferences"),
            ({"deposit": 32000 * 13}, "deposit"),
            ({"floor": 9, "total_floors": 6}, "floor"),
            ({"property_type": "studio", "bedrooms": 2}, "bedrooms"),
            ({"available_from": "2020-01-01"}, "available_from"),
            ({"pincode": "12345"}, "pincode"),
            ({"rent": 50}, "rent"),
            ({"title": "Flat"}, "title"),
        ],
    )
    def test_validation(self, client, overrides, field):
        resp = client.post(LIST_URL, valid_payload(**overrides), format="json")
        assert resp.status_code == 400
        assert field in resp.data, resp.data


class TestEditAndDelete:
    def test_edit_draft(self, client, owner):
        listing = ListingFactory(owner=owner, status=Listing.Status.DRAFT)
        resp = client.patch(detail_url(listing), {"rent": 35000}, format="json")
        assert resp.status_code == 200
        listing.refresh_from_db()
        assert listing.rent == 35000

    def test_cross_field_check_uses_saved_values(self, client, owner):
        listing = ListingFactory(owner=owner, status=Listing.Status.DRAFT, rent=10000)
        resp = client.patch(detail_url(listing), {"deposit": 200000}, format="json")
        assert resp.status_code == 400
        assert "deposit" in resp.data

    @pytest.mark.parametrize("status", ["in_review", "live"])
    def test_cannot_edit_outside_draft(self, client, owner, status):
        listing = ListingFactory(owner=owner, status=status)
        resp = client.patch(detail_url(listing), {"rent": 1000}, format="json")
        assert resp.status_code == 400
        listing.refresh_from_db()
        assert listing.rent != 1000

    def test_delete_draft_is_soft(self, client, owner):
        listing = ListingFactory(owner=owner, status=Listing.Status.DRAFT)
        assert client.delete(detail_url(listing)).status_code == 204
        listing.refresh_from_db()
        assert listing.deleted_at is not None
        assert client.get(LIST_URL).data["results"] == []

    def test_cannot_delete_live(self, client, owner):
        listing = ListingFactory(owner=owner, status=Listing.Status.LIVE)
        assert client.delete(detail_url(listing)).status_code == 400

    def test_put_not_allowed(self, client, owner):
        listing = ListingFactory(owner=owner, status=Listing.Status.DRAFT)
        assert (
            client.put(detail_url(listing), valid_payload(), format="json").status_code
            == 405
        )


class TestStatusFlow:
    def test_submit_withdraw_resubmit(self, client, owner):
        listing = ListingFactory(
            owner=owner, status=Listing.Status.DRAFT, review_note="Old"
        )
        resp = client.post(action_url(listing, "submit"))
        assert resp.status_code == 200
        assert resp.data["status"] == "in_review"
        assert resp.data["review_note"] == ""
        assert client.post(action_url(listing, "submit")).status_code == 400
        assert client.post(action_url(listing, "withdraw")).data["status"] == "draft"

    def test_approve_publishes(self, client, owner, api_client):
        listing = ListingFactory(
            owner=owner, status=Listing.Status.IN_REVIEW, verified_at=None
        )
        listing.approve()
        listing.refresh_from_db()
        assert listing.status == Listing.Status.LIVE
        assert listing.verified_at is not None

    def test_send_back_keeps_note(self, owner):
        listing = ListingFactory(owner=owner, status=Listing.Status.IN_REVIEW)
        listing.send_back(note="Pin is on the wrong street.")
        listing.refresh_from_db()
        assert (listing.status, listing.review_note) == (
            "draft",
            "Pin is on the wrong street.",
        )

    def test_archive_live(self, client, owner):
        listing = ListingFactory(owner=owner, status=Listing.Status.LIVE)
        assert client.post(action_url(listing, "archive")).data["status"] == "archived"
        assert client.post(action_url(listing, "archive")).status_code == 400


class TestAdminActions:
    @pytest.fixture
    def admin_client(self, client):
        from django.test import Client

        staff = User.objects.create_superuser(phone="+919999900000", password="x" * 12)
        c = Client()
        c.force_login(staff)
        return c

    def _run(self, admin_client, action, listings):
        return admin_client.post(
            reverse("admin:listings_listing_changelist"),
            {"action": action, "_selected_action": [str(x.id) for x in listings]},
            follow=True,
        )

    def test_approve_action(self, admin_client, owner):
        in_review = ListingFactory(
            owner=owner, status=Listing.Status.IN_REVIEW, verified_at=None
        )
        draft = ListingFactory(owner=owner, status=Listing.Status.DRAFT)
        resp = self._run(admin_client, "approve", [in_review, draft])
        assert resp.status_code == 200
        in_review.refresh_from_db()
        draft.refresh_from_db()
        assert in_review.status == Listing.Status.LIVE
        assert draft.status == Listing.Status.DRAFT
        text = resp.content.decode()
        assert "Published 1 listing(s)." in text
        assert "Skipped 1" in text


def test_filters_lists_supported_cities(api_client):
    data = api_client.get(reverse("listing-filters")).data
    names = [c["name"] for c in data["supported_cities"]]
    assert "Bengaluru" in names
    assert {"lat", "lng"} <= set(data["supported_cities"][0])
