from django.contrib import messages
from django.contrib.gis import admin

from .models import InvalidTransition, Listing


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
    readonly_fields = ("created_at", "updated_at", "verified_at")
    actions = ("approve", "send_back")

    def _apply(self, request, queryset, change, done):
        moved, skipped = 0, 0
        for listing in queryset:
            try:
                change(listing)
                moved += 1
            except InvalidTransition:
                skipped += 1
        if moved:
            self.message_user(request, f"{done} {moved} listing(s).", messages.SUCCESS)
        if skipped:
            self.message_user(
                request, f"Skipped {skipped} that were not in review.", messages.WARNING
            )

    @admin.action(description="Approve and publish selected listings")
    def approve(self, request, queryset):
        self._apply(request, queryset, lambda listing: listing.approve(), "Published")

    @admin.action(description="Send selected listings back to the owner")
    def send_back(self, request, queryset):
        # Write the reason in each listing's review note first; the owner sees it.
        self._apply(
            request,
            queryset,
            lambda listing: listing.send_back(note=listing.review_note),
            "Sent back",
        )
