from django.contrib.gis import admin

from .models import Listing


@admin.register(Listing)
class ListingAdmin(admin.GISModelAdmin):
    list_display = (
        "title",
        "city",
        "locality",
        "rent",
        "bedrooms",
        "status",
        "created_at",
    )
    list_filter = ("status", "city", "property_type", "furnishing")
    search_fields = ("title", "locality", "city", "owner__phone")
    raw_id_fields = ("owner",)
    readonly_fields = ("created_at", "updated_at")
