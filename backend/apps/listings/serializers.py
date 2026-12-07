from typing import ClassVar

from rest_framework import serializers

from .models import Amenity, Listing, Preference, SafetyFeature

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
