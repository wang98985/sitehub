from django.contrib.sitemaps import Sitemap
from django.urls import reverse

from apps.sites.models import Category, Site


class SiteSitemap(Sitemap):
    changefreq = "weekly"
    priority = 0.8

    def items(self):
        return Site.objects.filter(status=Site.Status.ACTIVE)

    def lastmod(self, obj):
        return obj.updated_at

    def location(self, obj):
        return reverse("public:site_detail", args=[obj.slug])


class CategorySitemap(Sitemap):
    changefreq = "weekly"
    priority = 0.6

    def items(self):
        return Category.objects.filter(is_visible=True)

    def location(self, obj):
        return reverse("public:category", args=[obj.slug])
