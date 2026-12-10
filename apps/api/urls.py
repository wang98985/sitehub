from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    AdminOverviewAPIView,
    AdminStatsAPIView,
    AnnouncementViewSet,
    CategoryViewSet,
    ClickAPIView,
    SiteViewSet,
    TagViewSet,
)

router = DefaultRouter()
router.register("sites", SiteViewSet, basename="site")
router.register("categories", CategoryViewSet, basename="category")
router.register("tags", TagViewSet, basename="tag")
router.register("announcements", AnnouncementViewSet, basename="announcement")

urlpatterns = [
    path("sites/<slug:slug>/click/", ClickAPIView.as_view(), name="site-click"),
    path("admin/overview/", AdminOverviewAPIView.as_view(), name="admin-overview"),
    path("admin/stats/", AdminStatsAPIView.as_view(), name="admin-stats"),
    path("", include(router.urls)),
]
