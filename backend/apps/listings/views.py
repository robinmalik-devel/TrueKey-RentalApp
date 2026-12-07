from django.contrib.gis.db.models.functions import Distance
from django.contrib.gis.geos import Point
from django.contrib.gis.measure import D
from django.db.models import Q
from drf_spectacular.utils import extend_schema
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from .models import Amenity, Listing, Preference, SafetyFeature
from .serializers import (
    ListingCardSerializer,
    ListingDetailSerializer,
    ListingSearchParams,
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
        """Choices for the search filters: cities with live listings and tag labels."""
        cities = (
            Listing.objects.live()
            .order_by("city")
            .values_list("city", flat=True)
            .distinct()
        )
        return Response(
            {
                "cities": list(cities),
                "property_types": _choices(Listing.PropertyType),
                "furnishing": _choices(Listing.Furnishing),
                "preferences": _choices(Preference),
                "safety_features": _choices(SafetyFeature),
                "amenities": _choices(Amenity),
            }
        )
