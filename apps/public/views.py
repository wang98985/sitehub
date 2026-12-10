"""前台页面视图。"""
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db.models import Sum
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET

from apps.sites.models import Category, Site
from apps.sites.selectors import (
    active_sites,
    live_announcements,
    popular_tags,
    search_sites,
    visible_categories,
)
from apps.sites.services import record_click
from apps.sites.validators import validate_site_url

PAGE_SIZE = 24


def _page(request, queryset, per_page=PAGE_SIZE):
    paginator = Paginator(queryset, per_page)
    return paginator.get_page(request.GET.get("page"))


def _public_stats():
    data = cache.get("public:stats:v1")
    if data is None:
        data = {
            "site_count": Site.objects.filter(status=Site.Status.ACTIVE).count(),
            "category_count": Category.objects.filter(is_visible=True).count(),
            "total_clicks": Site.objects.filter(status=Site.Status.ACTIVE).aggregate(
                total=Sum("click_count")
            )["total"]
            or 0,
        }
        cache.set("public:stats:v1", data, 60)
    return data


@require_GET
def home(request):
    category_slug = (request.GET.get("category") or "").strip()
    sites = active_sites()
    selected_category = None
    if category_slug:
        selected_category = get_object_or_404(
            Category, slug=category_slug, is_visible=True
        )
        sites = sites.filter(category=selected_category)

    featured = active_sites().filter(is_featured=True)[:8]
    page_obj = _page(request, sites, 12)
    context = {
        "page_obj": page_obj,
        "featured_sites": featured,
        "categories": visible_categories(),
        "selected_category": selected_category,
        "announcements": live_announcements()[:3],
        "tags": popular_tags(10),
        "stats": _public_stats(),
    }
    return render(request, "public/home.html", context)


@require_GET
def category_detail(request, slug):
    category = get_object_or_404(Category, slug=slug, is_visible=True)
    sites = active_sites().filter(category=category)
    context = {
        "category": category,
        "page_obj": _page(request, sites),
        "categories": visible_categories(),
        "stats": _public_stats(),
    }
    return render(request, "public/category.html", context)


@require_GET
def search(request):
    keyword = (request.GET.get("q") or "").strip()
    results = search_sites(keyword)
    context = {
        "keyword": keyword,
        "page_obj": _page(request, results),
        "categories": visible_categories(),
        "total": results.count() if keyword else 0,
    }
    return render(request, "public/search.html", context)


@require_GET
def site_detail(request, slug):
    site = get_object_or_404(
        Site.objects.select_related("category").prefetch_related("tags"),
        slug=slug,
        status__in=[Site.Status.ACTIVE, Site.Status.MAINTENANCE],
    )
    related = (
        active_sites()
        .filter(category=site.category)
        .exclude(pk=site.pk)
        .order_by("-click_count")[:4]
    )
    context = {
        "site": site,
        "related_sites": related,
        "categories": visible_categories(),
    }
    return render(request, "public/site_detail.html", context)


@require_GET
def announcements(request):
    context = {
        "announcements": live_announcements(),
        "categories": visible_categories(),
    }
    return render(request, "public/announcements.html", context)


@require_GET
def about(request):
    return render(
        request,
        "public/about.html",
        {"categories": visible_categories(), "stats": _public_stats()},
    )


@require_GET
def go(request, slug):
    """记录点击并跳转到目标站点。"""
    site = get_object_or_404(
        Site, slug=slug, status__in=[Site.Status.ACTIVE, Site.Status.MAINTENANCE]
    )
    # 跳转前再次校验，防止通过脚本/Admin 写入非法地址造成开放重定向
    try:
        validate_site_url(site.url)
    except ValidationError as exc:
        raise Http404("站点地址无效") from exc
    record_click(site, request)
    response = redirect(site.url)
    response["X-Robots-Tag"] = "nofollow"
    return response


@require_GET
def robots_txt(request):
    lines = [
        "User-agent: *",
        "Disallow: /dashboard/",
        "Disallow: /api/",
        "Disallow: /go/",
        "Allow: /",
        "",
        f"Sitemap: {request.build_absolute_uri('/sitemap.xml')}",
    ]
    return HttpResponse("\n".join(lines), content_type="text/plain; charset=utf-8")
