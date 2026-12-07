from django.conf import settings
from django.contrib.gis.db import models as gis_models
from django.contrib.postgres.fields import ArrayField
from django.contrib.postgres.indexes import GinIndex
from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models

from apps.core.models import SoftDeleteModel, SoftDeleteQuerySet


class Preference(models.TextChoices):
    """Who the owner is happy to rent to. Shown as explicit tags on the listing."""

    FAMILIES = "families", "Families"
    COUPLES = "couples", "Couples"
    BACHELORS = "bachelors", "Bachelors"
    WOMEN_ONLY = "women_only", "Women only"
    STUDENTS = "students", "Students"
    PETS = "pets", "Pets allowed"


class SafetyFeature(models.TextChoices):
    GATED = "gated", "Gated society"
    SECURITY_GUARD = "security_guard", "24x7 security"
    CCTV = "cctv", "CCTV"
    WELL_LIT = "well_lit", "Well-lit approach"
    FIRE_SAFETY = "fire_safety", "Fire safety"


class Amenity(models.TextChoices):
    PARKING = "parking", "Parking"
    LIFT = "lift", "Lift"
    POWER_BACKUP = "power_backup", "Power backup"
    WIFI = "wifi", "Wi-Fi"
    AC = "ac", "Air conditioning"
    GYM = "gym", "Gym"
    POOL = "pool", "Swimming pool"
    WATER_24X7 = "water_24x7", "24x7 water"


def _choice_array(choices):
    return ArrayField(
        models.CharField(max_length=20, choices=choices), default=list, blank=True
    )


class ListingQuerySet(SoftDeleteQuerySet):
    def live(self):
        return self.alive().filter(status=Listing.Status.LIVE)


class Listing(SoftDeleteModel):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        IN_REVIEW = "in_review", "In review"  # AI + human verification
        LIVE = "live", "Live"
        RENTED = "rented", "Rented"
        ARCHIVED = "archived", "Archived"

    class PropertyType(models.TextChoices):
        APARTMENT = "apartment", "Apartment"
        INDEPENDENT_HOUSE = "independent_house", "Independent house"
        VILLA = "villa", "Villa"
        STUDIO = "studio", "Studio"

    class Furnishing(models.TextChoices):
        UNFURNISHED = "unfurnished", "Unfurnished"
        SEMI = "semi", "Semi-furnished"
        FULL = "full", "Fully furnished"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="listings"
    )
    status = models.CharField(
        max_length=10, choices=Status.choices, default=Status.DRAFT, db_index=True
    )
    verified_at = models.DateTimeField(null=True, blank=True)

    title = models.CharField(max_length=120)
    description = models.TextField(blank=True)
    property_type = models.CharField(max_length=20, choices=PropertyType.choices)
    bedrooms = models.PositiveSmallIntegerField(validators=[MaxValueValidator(10)])
    bathrooms = models.PositiveSmallIntegerField(validators=[MaxValueValidator(10)])
    area_sqft = models.PositiveIntegerField(validators=[MinValueValidator(50)])
    furnishing = models.CharField(max_length=12, choices=Furnishing.choices)
    floor = models.SmallIntegerField(null=True, blank=True)
    total_floors = models.PositiveSmallIntegerField(null=True, blank=True)

    # Whole rupees per month.
    rent = models.PositiveIntegerField(db_index=True)
    deposit = models.PositiveIntegerField()
    maintenance = models.PositiveIntegerField(default=0)
    available_from = models.DateField()

    address_line = models.CharField(max_length=200)  # never shown publicly
    locality = models.CharField(max_length=80)
    city = models.CharField(max_length=60, db_index=True)
    pincode = models.CharField(
        max_length=6,
        validators=[RegexValidator(r"^[1-9]\d{5}$", "Enter a 6-digit PIN.")],
    )
    location = gis_models.PointField(geography=True, srid=4326)

    preferences = _choice_array(Preference.choices)
    safety_features = _choice_array(SafetyFeature.choices)
    amenities = _choice_array(Amenity.choices)

    objects = ListingQuerySet.as_manager()

    class Meta(SoftDeleteModel.Meta):
        indexes = (
            GinIndex(fields=["preferences"], name="listing_preferences_gin"),
            models.Index(
                fields=["city", "status", "rent"], name="listing_city_status_rent"
            ),
        )

    def __str__(self):
        return f"{self.title} ({self.locality}, {self.city})"
