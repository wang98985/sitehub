from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib.sitemaps.views import sitemap
from django.urls import include, path
from django.views.generic import RedirectView

from apps.public import views as public_views
from apps.public.sitemaps import CategorySitemap, SiteSitemap

sitemaps = {"sites": SiteSitemap, "categories": CategorySitemap}

admin.site.site_header = "SiteHub 管理"
admin.site.site_title = "SiteHub"
admin.site.index_title = "平台数据管理"

urlpatterns = [
    path("django-admin/", admin.site.urls),
    path("", include("apps.public.urls")),
    path("dashboard/", include("apps.dashboard.urls")),
    path("api/v1/", include("apps.api.urls")),
    path("sitemap.xml", sitemap, {"sitemaps": sitemaps}, name="sitemap"),
    path("robots.txt", public_views.robots_txt, name="robots"),
    path(
        "favicon.ico",
        RedirectView.as_view(
            url=f"{settings.STATIC_URL}img/favicon.svg", permanent=True
        ),
    ),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
