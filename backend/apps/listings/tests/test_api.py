from io import StringIO

import pytest
from django.contrib.gis.geos import Point
from django.core.management import call_command
from django.urls import reverse

from apps.listings.models import Listing

from .factories import ListingFactory

pytestmark = pytest.mark.django_db

LIST_URL = reverse("listing-list")


def search(client, **params):
    resp = client.get(LIST_URL, params)
    assert resp.status_code == 200, resp.data
    return resp.data


def titles(data):
    return {r["title"] for r in data["results"]}


class TestVisibility:
    def test_anonymous_can_browse(self, api_client):
        ListingFactory()
        assert search(api_client)["count"] == 1

    @pytest.mark.parametrize(
        "status",
        [
            Listing.Status.DRAFT,
            Listing.Status.IN_REVIEW,
            Listing.Status.RENTED,
            Listing.Status.ARCHIVED,
        ],
    )
    def test_only_live_listings_are_public(self, api_client, status):
        listing = ListingFactory(status=status)
        assert search(api_client)["count"] == 0
        assert (
            api_client.get(reverse("listing-detail", args=[listing.id])).status_code
            == 404
        )

    def test_soft_deleted_hidden(self, api_client):
        listing = ListingFactory()
        listing.soft_delete()
        assert search(api_client)["count"] == 0


class TestFilters:
    def test_city_case_insensitive(self, api_client):
        ListingFactory(title="blr")
        ListingFactory(title="pune", city="Pune")
        assert titles(search(api_client, city="bengaluru")) == {"blr"}

    def test_rent_range(self, api_client):
        for rent in (10000, 25000, 50000):
            ListingFactory(title=str(rent), rent=rent)
        assert titles(search(api_client, min_rent=20000, max_rent=40000)) == {"25000"}

    def test_min_bedrooms(self, api_client):
        for n in (1, 2, 3):
            ListingFactory(title=f"{n}bhk", bedrooms=n)
        assert titles(search(api_client, bedrooms=2)) == {"2bhk", "3bhk"}

    def test_preferences_must_all_match(self, api_client):
        ListingFactory(title="fam", preferences=["families"])
        ListingFactory(title="pets", preferences=["couples", "pets"])
        assert titles(search(api_client, preferences="couples,pets")) == {"pets"}
        assert titles(search(api_client, preferences="pets")) == {"pets"}

    def test_text_search(self, api_client):
        ListingFactory(title="Sunny flat", locality="Indiranagar")
        ListingFactory(title="Quiet home", locality="Jayanagar")
        assert titles(search(api_client, q="indira")) == {"Sunny flat"}

    def test_near_with_distance(self, api_client):
        ListingFactory(
            title="close", location=Point(77.6300, 12.9352, srid=4326)
        )  # ~0.6 km
        ListingFactory(
            title="far", location=Point(77.7500, 12.9698, srid=4326)
        )  # ~14 km
        data = search(
            api_client, lat=12.9352, lng=77.6245, radius_km=3, ordering="distance"
        )
        assert titles(data) == {"close"}
        assert 0.4 < data["results"][0]["distance_km"] < 0.8

    def test_ordering_by_rent(self, api_client):
        for rent in (30000, 10000, 20000):
            ListingFactory(rent=rent)
        rents = [r["rent"] for r in search(api_client, ordering="rent_asc")["results"]]
        assert rents == [10000, 20000, 30000]

    @pytest.mark.parametrize(
        "params",
        [
            {"min_rent": 5000, "max_rent": 100},
            {"preferences": "pets,aliens"},
            {"lat": 12.9},
            {"ordering": "distance"},
            {"bedrooms": "lots"},
            {"furnishing": "spaceship"},
        ],
    )
    def test_invalid_params_rejected(self, api_client, params):
        assert api_client.get(LIST_URL, params).status_code == 400


class TestDetail:
    def test_hides_private_fields(self, api_client):
        listing = ListingFactory(
            owner__name="Priya Nair", location=Point(77.62471, 12.93524, srid=4326)
        )
        data = api_client.get(reverse("listing-detail", args=[listing.id])).data
        assert "address_line" not in data
        assert data["owner_name"] == "Priya"
        assert "phone" not in str(data)
        assert data["approx_location"] == {"lat": 12.935, "lng": 77.625}  # rounded

    def test_tags_have_labels(self, api_client):
        listing = ListingFactory(preferences=["pets"])
        data = api_client.get(reverse("listing-detail", args=[listing.id])).data
        assert data["preferences"] == [{"code": "pets", "label": "Pets allowed"}]


def test_filter_options_lists_live_cities(api_client):
    ListingFactory(city="Pune")
    ListingFactory(city="Bengaluru")
    ListingFactory(city="Mumbai", status=Listing.Status.DRAFT)
    data = api_client.get(reverse("listing-filters")).data
    assert data["cities"] == ["Bengaluru", "Pune"]
    assert {"code": "women_only", "label": "Women only"} in data["preferences"]


def test_seed_command(settings):
    settings.DEBUG = True
    call_command("seed_listings", count=10, stdout=StringIO())
    assert Listing.objects.count() == 10
    call_command("seed_listings", count=5, reset=True, stdout=StringIO())
    assert Listing.objects.count() == 5
