from datetime import timedelta

from django.db.models import Count, Q, Sum
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.sites.models import Category, ClickDailyStat, Site, Tag
from apps.sites.selectors import live_announcements
from apps.sites.services import record_click

from .pagination import StandardPagination
from .permissions import IsDashboardAdmin
from .serializers import (
    AnnouncementSerializer,
    CategorySerializer,
    SiteSerializer,
    TagSerializer,
)


class SiteViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = SiteSerializer
    permission_classes = [AllowAny]
    pagination_class = StandardPagination
    lookup_field = "slug"

    def get_queryset(self):
        qs = (
            Site.objects.filter(status=Site.Status.ACTIVE)
            .select_related("category")
            .prefetch_related("tags")
        )
        params = self.request.query_params
        category = params.get("category")
        tag = params.get("tag")
        keyword = (params.get("q") or "").strip()
        featured = params.get("featured")
        sort = params.get("sort")

        if category:
            qs = qs.filter(category__slug=category)
        if tag:
            qs = qs.filter(tags__slug=tag)
        if keyword:
            qs = qs.filter(
                Q(name__icontains=keyword)
                | Q(description__icontains=keyword)
                | Q(detail__icontains=keyword)
                | Q(tags__name__icontains=keyword)
            ).distinct()
        if featured in {"1", "true", "True"}:
            qs = qs.filter(is_featured=True)
        if sort == "popular":
            qs = qs.order_by("-click_count")
        elif sort == "latest":
            qs = qs.order_by("-created_at")
        return qs

    @action(detail=False, methods=["get"], url_path="search")
    def search(self, request):
        keyword = (request.query_params.get("q") or "").strip()
        queryset = self.get_queryset()
        if keyword:
            queryset = queryset.filter(
                Q(name__icontains=keyword)
                | Q(description__icontains=keyword)
                | Q(tags__name__icontains=keyword)
            ).distinct()
        else:
            queryset = queryset.none()
        page = self.paginate_queryset(queryset)
        serializer = self.get_serializer(page, many=True)
        return self.get_paginated_response(serializer.data)


class CategoryViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = CategorySerializer
    permission_classes = [AllowAny]
    pagination_class = StandardPagination
    lookup_field = "slug"

    def get_queryset(self):
        return (
            Category.objects.filter(is_visible=True)
            .annotate(
                site_count=Count(
                    "sites", filter=Q(sites__status=Site.Status.ACTIVE)
                )
            )
            .order_by("sort_order", "id")
        )


class TagViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = TagSerializer
    permission_classes = [AllowAny]
    pagination_class = StandardPagination
    lookup_field = "slug"

    def get_queryset(self):
        return Tag.objects.annotate(
            site_count=Count("sites", filter=Q(sites__status=Site.Status.ACTIVE))
        ).order_by("-site_count", "name")


class AnnouncementViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = AnnouncementSerializer
    permission_classes = [AllowAny]
    pagination_class = StandardPagination

    def get_queryset(self):
        return live_announcements()


class ClickAPIView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "click"

    def post(self, request, slug):
        site = Site.objects.filter(
            slug=slug, status__in=[Site.Status.ACTIVE, Site.Status.MAINTENANCE]
        ).first()
        if not site:
            return Response(
                {"code": 1004, "message": "站点不存在"},
                status=status.HTTP_404_NOT_FOUND,
            )
        recorded = record_click(site, request)
        site.refresh_from_db(fields=["click_count"])
        return Response(
            {
                "code": 0,
                "message": "ok",
                "data": {"recorded": recorded, "click_count": site.click_count},
            }
        )


class AdminOverviewAPIView(APIView):
    permission_classes = [IsDashboardAdmin]

    def get(self, request):
        today = timezone.localdate()
        week_start = today - timedelta(days=6)
        data = {
            "sites": Site.objects.aggregate(
                total=Count("id"),
                active=Count("id", filter=Q(status=Site.Status.ACTIVE)),
                maintenance=Count(
                    "id", filter=Q(status=Site.Status.MAINTENANCE)
                ),
            ),
            "categories": Category.objects.count(),
            "tags": Tag.objects.count(),
            "today_clicks": ClickDailyStat.objects.filter(date=today).aggregate(
                total=Sum("clicks")
            )["total"]
            or 0,
            "week_clicks": ClickDailyStat.objects.filter(
                date__gte=week_start
            ).aggregate(total=Sum("clicks"))["total"]
            or 0,
        }
        return Response({"code": 0, "message": "ok", "data": data})


class AdminStatsAPIView(APIView):
    permission_classes = [IsDashboardAdmin]

    def get(self, request):
        try:
            days = int(request.query_params.get("range", 7))
        except (TypeError, ValueError):
            days = 7
        if days not in {7, 30, 90}:
            days = 7
        start = timezone.localdate() - timedelta(days=days - 1)
        rows = list(
            ClickDailyStat.objects.filter(date__gte=start)
            .values("date")
            .annotate(total=Sum("clicks"))
            .order_by("date")
        )
        top = list(
            ClickDailyStat.objects.filter(date__gte=start)
            .values("site__name")
            .annotate(total=Sum("clicks"))
            .order_by("-total")[:10]
        )
        return Response(
            {
                "code": 0,
                "message": "ok",
                "data": {
                    "range": days,
                    "daily": [
                        {"date": row["date"], "clicks": row["total"]} for row in rows
                    ],
                    "top_sites": [
                        {"name": row["site__name"], "clicks": row["total"]}
                        for row in top
                    ],
                },
            }
        )
