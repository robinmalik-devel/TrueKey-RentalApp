from rest_framework.routers import SimpleRouter

from .views import ListingViewSet, OwnerListingViewSet

router = SimpleRouter()
router.register("listings", ListingViewSet, basename="listing")
router.register("my/listings", OwnerListingViewSet, basename="my-listing")

urlpatterns = router.urls
