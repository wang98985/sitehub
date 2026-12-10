"""模板上下文：平台配置与导航分类。"""
from django.core.cache import cache
from django.db import DatabaseError
from django.db.models import Count, Q
from django.utils import timezone

from .services import get_settings_map

NAV_CACHE_KEY = "core:nav_categories:v1"


def _nav_categories():
    data = cache.get(NAV_CACHE_KEY)
    if data is None:
        try:
            from apps.sites.models import Category, Site

            rows = (
                Category.objects.filter(is_visible=True)
                .annotate(
                    site_count=Count(
                        "sites", filter=Q(sites__status=Site.Status.ACTIVE)
                    )
                )
                .order_by("sort_order", "id")
                .values("name", "slug", "icon", "site_count")
            )
            data = list(rows)
        except (DatabaseError, Exception):
            data = []
        cache.set(NAV_CACHE_KEY, data, 300)
    return data


def csp_context(request):
    """向模板暴露 CSP nonce，供内联脚本使用。"""
    return {"CSP_NONCE": getattr(request, "csp_nonce", "")}


def site_context(request):
    settings_map = get_settings_map()
    return {
        "SITE_NAME": settings_map.get("site_name", "SiteHub"),
        "SITE_DESCRIPTION": settings_map.get("site_description", ""),
        "FOOTER_TEXT": settings_map.get("footer_text", ""),
        "ICP_NUMBER": settings_map.get("icp_number", ""),
        "SEO_KEYWORDS": settings_map.get("seo_keywords", ""),
        "ANNOUNCEMENT_ENABLED": settings_map.get("announcement_enabled", "1") == "1",
        "NAV_CATEGORIES": _nav_categories()[:7],
        "CURRENT_YEAR": timezone.localdate().year,
    }
