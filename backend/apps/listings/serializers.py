from math import asin, cos, radians, sin, sqrt
from typing import ClassVar

from django.contrib.gis.geos import Point
from django.utils import timezone
from rest_framework import serializers

from .cities import MAX_DISTANCE_KM, SUPPORTED_CITIES
from .models import Amenity, Listing, Preference, SafetyFeature


def haversine_km(lat1, lng1, lat2, lng2):
    lat1, lng1, lat2, lng2 = map(radians, (lat1, lng1, lat2, lng2))
    a = (
        sin((lat2 - lat1) / 2) ** 2
        + cos(lat1) * cos(lat2) * sin((lng2 - lng1) / 2) ** 2
    )
    return 2 * 6371 * asin(sqrt(a))


# Public coordinates are rounded to ~100 m so the exact building stays private
# until a visit is booked.
PUBLIC_COORD_DECIMALS = 3


class TagListField(serializers.ListField):
    """Serializes ["pets", ...] as [{"code": "pets", "label": "Pets allowed"}, ...]."""

    def __init__(self, choices, **kwargs):
        self.labels = dict(choices.choices)
        super().__init__(child=serializers.CharField(), **kwargs)

    def to_representation(self, data):
        return [{"code": c, "label": self.labels.get(c, c)} for c in data]


class ListingCardSerializer(serializers.ModelSerializer):
    """Compact shape for search results."""

    property_type = serializers.CharField(source="get_property_type_display")
    furnishing = serializers.CharField(source="get_furnishing_display")
    preferences = TagListField(Preference, read_only=True)
    is_verified = serializers.SerializerMethodField()
    distance_km = serializers.SerializerMethodField()

    class Meta:
        model = Listing
        fields = (
            "id",
            "title",
            "property_type",
            "bedrooms",
            "bathrooms",
            "area_sqft",
            "furnishing",
            "rent",
            "deposit",
            "locality",
            "city",
            "available_from",
            "preferences",
            "is_verified",
            "distance_km",
            "created_at",
        )

    def get_is_verified(self, obj):
        return obj.verified_at is not None

    def get_distance_km(self, obj):
        distance = getattr(obj, "distance", None)
        return round(distance.km, 1) if distance is not None else None


class ListingDetailSerializer(ListingCardSerializer):
    safety_features = TagListField(SafetyFeature, read_only=True)
    amenities = TagListField(Amenity, read_only=True)
    approx_location = serializers.SerializerMethodField()
    owner_name = serializers.SerializerMethodField()

    class Meta(ListingCardSerializer.Meta):
        fields = ListingCardSerializer.Meta.fields + (
            "description",
            "floor",
            "total_floors",
            "maintenance",
            "pincode",
            "safety_features",
            "amenities",
            "approx_location",
            "owner_name",
            "verified_at",
        )

    def get_approx_location(self, obj):
        return {
            "lat": round(obj.location.y, PUBLIC_COORD_DECIMALS),
            "lng": round(obj.location.x, PUBLIC_COORD_DECIMALS),
        }

    def get_owner_name(self, obj):
        return obj.owner.name.split(" ")[0] if obj.owner.name else "Owner"


class ListingSearchParams(serializers.Serializer):
    """Query-string filters for the listing search endpoint."""

    ORDERINGS: ClassVar[dict[str, tuple[str, ...]]] = {
        "newest": ("-created_at",),
        "rent_asc": ("rent", "-created_at"),
        "rent_desc": ("-rent", "-created_at"),
        "distance": ("distance", "-created_at"),
    }

    q = serializers.CharField(required=False, max_length=80)
    city = serializers.CharField(required=False, max_length=60)
    min_rent = serializers.IntegerField(required=False, min_value=0)
    max_rent = serializers.IntegerField(required=False, min_value=0)
    bedrooms = serializers.IntegerField(
        required=False, min_value=0, max_value=10, help_text="Minimum bedrooms."
    )
    property_type = serializers.ChoiceField(
        Listing.PropertyType.choices, required=False
    )
    furnishing = serializers.ChoiceField(Listing.Furnishing.choices, required=False)
    preferences = serializers.CharField(
        required=False, help_text="Comma-separated; listing must allow all of them."
    )
    lat = serializers.FloatField(required=False, min_value=-90, max_value=90)
    lng = serializers.FloatField(required=False, min_value=-180, max_value=180)
    radius_km = serializers.FloatField(
        required=False, min_value=0.5, max_value=50, default=5
    )
    ordering = serializers.ChoiceField(
        list(ORDERINGS), required=False, default="newest"
    )

    def validate_preferences(self, value):
        codes = [c.strip() for c in value.split(",") if c.strip()]
        unknown = set(codes) - set(Preference.values)
        if unknown:
            raise serializers.ValidationError(
                f"Unknown preferences: {', '.join(sorted(unknown))}"
            )
        return codes

    def validate(self, attrs):
        if ("lat" in attrs) != ("lng" in attrs):
            raise serializers.ValidationError("Send both lat and lng.")
        if attrs.get("ordering") == "distance" and "lat" not in attrs:
            raise serializers.ValidationError(
                {"ordering": "Distance ordering needs lat and lng."}
            )
        if (
            attrs.get("min_rent") is not None
            and attrs.get("max_rent") is not None
            and attrs["min_rent"] > attrs["max_rent"]
        ):
            raise serializers.ValidationError(
                {"max_rent": "Must be at least min_rent."}
            )
        return attrs


# --- Owner-facing -------------------------------------------------------------


class LatLngField(serializers.Field):
    """A PostGIS Point as {"lat": 12.97, "lng": 77.59}."""

    default_error_messages: ClassVar[dict[str, str]] = {
        "invalid": "Send the location as an object with numeric lat and lng."
    }

    def to_representation(self, value):
        return {"lat": value.y, "lng": value.x}

    def to_internal_value(self, data):
        try:
            lat, lng = float(data["lat"]), float(data["lng"])
        except (TypeError, KeyError, ValueError):
            self.fail("invalid")
        if not (-90 <= lat <= 90 and -180 <= lng <= 180):
            self.fail("invalid")
        return Point(lng, lat, srid=4326)


def tag_list(choices, **kwargs):
    return serializers.ListField(
        child=serializers.ChoiceField(choices.choices), required=False, **kwargs
    )


class OwnerListingSerializer(serializers.ModelSerializer):
    """What an owner sees and edits for their own listings, private fields included."""

    location = LatLngField()
    preferences = tag_list(
        Preference,
        allow_empty=False,
        error_messages={"empty": "Pick at least one type of tenant."},
    )
    safety_features = tag_list(SafetyFeature)
    amenities = tag_list(Amenity)
    is_editable = serializers.BooleanField(read_only=True)

    class Meta:
        model = Listing
        fields = (
            "id",
            "status",
            "is_editable",
            "review_note",
            "verified_at",
            "created_at",
            "updated_at",
            "title",
            "description",
            "property_type",
            "bedrooms",
            "bathrooms",
            "area_sqft",
            "furnishing",
            "floor",
            "total_floors",
            "rent",
            "deposit",
            "maintenance",
            "available_from",
            "address_line",
            "locality",
            "city",
            "pincode",
            "location",
            "preferences",
            "safety_features",
            "amenities",
        )
        read_only_fields = (
            "status",
            "review_note",
            "verified_at",
            "created_at",
            "updated_at",
        )
        extra_kwargs: ClassVar[dict[str, dict]] = {
            "rent": {"min_value": 1000, "max_value": 10_00_000},
            "title": {"min_length": 10},
        }

    def validate_city(self, value):
        match = next(
            (c for c in SUPPORTED_CITIES if c.lower() == value.strip().lower()), None
        )
        if match is None:
            raise serializers.ValidationError(
                f"We don't cover {value} yet. Choose one of: {', '.join(SUPPORTED_CITIES)}."
            )
        return match

    def validate_available_from(self, value):
        # Older drafts may keep a date that has since passed; new dates can't be in the past.
        unchanged = self.instance is not None and value == self.instance.available_from
        if value < timezone.localdate() and not unchanged:
            raise serializers.ValidationError("Pick today or a later date.")
        return value

    def _dedupe(self, values):
        return list(dict.fromkeys(values))

    def validate(self, attrs):
        for key in ("preferences", "safety_features", "amenities"):
            if key in attrs:
                attrs[key] = self._dedupe(attrs[key])

        def get(name):
            return attrs.get(name, getattr(self.instance, name, None))

        errors = {}
        rent, deposit = get("rent"), get("deposit")
        if rent and deposit is not None and deposit > rent * 12:
            errors["deposit"] = "Deposit can be at most 12 months' rent."
        floor, total = get("floor"), get("total_floors")
        if floor is not None and total is not None and floor > total:
            errors["floor"] = "Floor can't be above the building's top floor."
        is_studio = get("property_type") == Listing.PropertyType.STUDIO
        if is_studio and get("bedrooms") not in (0, 1):
            errors["bedrooms"] = "A studio has 0 or 1 bedroom."

        city, location = get("city"), get("location")
        if city in SUPPORTED_CITIES and location is not None:
            km = haversine_km(*SUPPORTED_CITIES[city], location.y, location.x)
            if km > MAX_DISTANCE_KM:
                errors["location"] = (
                    f"The pin is {km:.0f} km from {city}. Check the map."
                )

        if errors:
            raise serializers.ValidationError(errors)
        return attrs
