"""站点查询封装。"""
from django.db.models import Count, Q
from django.utils import timezone

from apps.core.models import Announcement

from .models import Category, Site, Tag


def active_sites():
    return (
        Site.objects.filter(status=Site.Status.ACTIVE)
        .select_related("category")
        .prefetch_related("tags")
    )


def visible_categories():
    return (
        Category.objects.filter(is_visible=True)
        .annotate(
            site_count=Count("sites", filter=Q(sites__status=Site.Status.ACTIVE))
        )
        .order_by("sort_order", "id")
    )


def live_announcements():
    now = timezone.now()
    return (
        Announcement.objects.filter(is_active=True)
        .filter(Q(start_at__isnull=True) | Q(start_at__lte=now))
        .filter(Q(end_at__isnull=True) | Q(end_at__gte=now))
        .order_by("-is_pinned", "-created_at")
    )


def popular_tags(limit=10):
    return (
        Tag.objects.annotate(
            site_count=Count("sites", filter=Q(sites__status=Site.Status.ACTIVE))
        )
        .filter(site_count__gt=0)
        .order_by("-site_count", "name")[:limit]
    )


def search_sites(keyword: str):
    keyword = (keyword or "").strip()
    if not keyword:
        return active_sites().none()
    return (
        active_sites()
        .filter(
            Q(name__icontains=keyword)
            | Q(description__icontains=keyword)
            | Q(detail__icontains=keyword)
            | Q(tags__name__icontains=keyword)
        )
        .distinct()
    )
