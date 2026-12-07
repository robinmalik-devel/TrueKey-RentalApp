from datetime import date

import factory
from django.contrib.gis.geos import Point
from django.utils import timezone

from apps.accounts.models import User
from apps.accounts.tests.factories import UserFactory
from apps.listings.models import Listing


class ListingFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Listing

    owner = factory.SubFactory(UserFactory, role=User.Role.OWNER)
    status = Listing.Status.LIVE
    verified_at = factory.LazyFunction(timezone.now)
    title = "2 BHK apartment in Koramangala"
    description = "Sunny flat near the park."
    property_type = Listing.PropertyType.APARTMENT
    bedrooms = 2
    bathrooms = 2
    area_sqft = 1100
    furnishing = Listing.Furnishing.SEMI
    rent = 30000
    deposit = 90000
    available_from = date(2027, 1, 1)
    address_line = "Flat 402, 5th Cross"
    locality = "Koramangala"
    city = "Bengaluru"
    pincode = "560034"
    location = Point(77.6245, 12.9352, srid=4326)  # (lng, lat)
    preferences = factory.LazyFunction(lambda: ["families", "couples"])
    safety_features = factory.LazyFunction(lambda: ["gated", "cctv"])
    amenities = factory.LazyFunction(lambda: ["lift", "parking"])
