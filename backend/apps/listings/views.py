from django.contrib.gis.db.models.functions import Distance
from django.contrib.gis.geos import Point
from django.contrib.gis.measure import D
from django.db.models import Q
from drf_spectacular.utils import extend_schema
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny, BasePermission, IsAuthenticated
from rest_framework.response import Response

from apps.accounts.models import User

from .cities import SUPPORTED_CITIES
from .models import Amenity, InvalidTransition, Listing, Preference, SafetyFeature
from .serializers import (
    ListingCardSerializer,
    ListingDetailSerializer,
    ListingSearchParams,
    OwnerListingSerializer,
)


class ListingPagination(PageNumberPagination):
    # Page numbers, not cursors: search results sort by rent and distance,
    # which are not unique enough for cursor pagination.
    page_size = 12
    max_page_size = 48
    page_size_query_param = "page_size"


def _choices(enum):
    return [{"code": code, "label": label} for code, label in enum.choices]


class ListingViewSet(viewsets.ReadOnlyModelViewSet):
    """Public search over live listings. Anyone can browse; no login needed."""

    permission_classes = (AllowAny,)
    pagination_class = ListingPagination

    def get_serializer_class(self):
        return (
            ListingDetailSerializer
            if self.action == "retrieve"
            else ListingCardSerializer
        )

    def get_queryset(self):
        qs = Listing.objects.live().select_related("owner")
        if self.action != "list":
            return qs

        params = ListingSearchParams(data=self.request.query_params)
        params.is_valid(raise_exception=True)
        p = params.validated_data

        if q := p.get("q"):
            qs = qs.filter(Q(title__icontains=q) | Q(locality__icontains=q))
        if city := p.get("city"):
            qs = qs.filter(city__iexact=city)
        if (min_rent := p.get("min_rent")) is not None:
            qs = qs.filter(rent__gte=min_rent)
        if (max_rent := p.get("max_rent")) is not None:
            qs = qs.filter(rent__lte=max_rent)
        if (bedrooms := p.get("bedrooms")) is not None:
            qs = qs.filter(bedrooms__gte=bedrooms)
        if property_type := p.get("property_type"):
            qs = qs.filter(property_type=property_type)
        if furnishing := p.get("furnishing"):
            qs = qs.filter(furnishing=furnishing)
        if preferences := p.get("preferences"):
            qs = qs.filter(preferences__contains=preferences)
        if "lat" in p:
            point = Point(p["lng"], p["lat"], srid=4326)
            qs = qs.filter(location__dwithin=(point, D(km=p["radius_km"]))).annotate(
                distance=Distance("location", point)
            )
        return qs.order_by(*ListingSearchParams.ORDERINGS[p["ordering"]])

    @extend_schema(parameters=[ListingSearchParams])
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)

    @action(detail=False, url_path="filters", url_name="filters", pagination_class=None)
    def filter_options(self, request):
        """Choices for search and the listing form: cities and labels for every tag."""
        cities = (
            Listing.objects.live()
            .order_by("city")
            .values_list("city", flat=True)
            .distinct()
        )
        return Response(
            {
                "cities": list(cities),
                "supported_cities": [
                    {"name": name, "lat": lat, "lng": lng}
                    for name, (lat, lng) in SUPPORTED_CITIES.items()
                ],
                "property_types": _choices(Listing.PropertyType),
                "furnishing": _choices(Listing.Furnishing),
                "preferences": _choices(Preference),
                "safety_features": _choices(SafetyFeature),
                "amenities": _choices(Amenity),
            }
        )


class IsOwnerRole(BasePermission):
    message = (
        "Only owner accounts can list properties. Switch your role to owner first."
    )

    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role == User.Role.OWNER


class OwnerListingViewSet(viewsets.ModelViewSet):
    """An owner's own listings, in every status.

    Drafts can be edited and deleted. Submitting sends a draft for review;
    withdrawing brings it back. Live listings can be archived.
    """

    serializer_class = OwnerListingSerializer
    permission_classes = (IsAuthenticated, IsOwnerRole)
    http_method_names = ("get", "post", "patch", "delete", "head", "options")

    def get_queryset(self):
        return Listing.objects.alive().filter(owner=self.request.user)

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user, status=Listing.Status.DRAFT)

    def perform_update(self, serializer):
        if not serializer.instance.is_editable:
            raise ValidationError(
                {"detail": "Only drafts can be edited. Withdraw it from review first."}
            )
        serializer.save()

    def perform_destroy(self, instance):
        if instance.status != Listing.Status.DRAFT:
            raise ValidationError(
                {
                    "detail": "Only drafts can be deleted. Archive a live listing instead."
                }
            )
        instance.soft_delete()

    def _transition(self, method_name):
        listing = self.get_object()
        try:
            getattr(listing, method_name)()
        except InvalidTransition as exc:
            raise ValidationError({"detail": str(exc)}) from exc
        return Response(self.get_serializer(listing).data)

    @extend_schema(request=None)
    @action(detail=True, methods=["post"])
    def submit(self, request, pk=None):
        """Send a draft for verification."""
        return self._transition("submit")

    @extend_schema(request=None)
    @action(detail=True, methods=["post"])
    def withdraw(self, request, pk=None):
        """Pull a listing out of review and back to draft."""
        return self._transition("withdraw")

    @extend_schema(request=None)
    @action(detail=True, methods=["post"])
    def archive(self, request, pk=None):
        """Take a live or rented listing off the site."""
        return self._transition("archive")
