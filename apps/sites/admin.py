from django.contrib import admin

from .models import Category, ClickDailyStat, ClickLog, HealthCheck, Site, Tag


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "sort_order", "is_visible")
    list_editable = ("sort_order", "is_visible")
    search_fields = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Tag)
class TagAdmin(admin.ModelAdmin):
    list_display = ("name", "slug")
    search_fields = ("name",)


@admin.register(Site)
class SiteAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "category",
        "status",
        "is_featured",
        "click_count",
        "health_status",
        "sort_order",
    )
    list_filter = ("status", "is_featured", "health_status", "category")
    search_fields = ("name", "url", "description")
    prepopulated_fields = {"slug": ("name",)}
    filter_horizontal = ("tags",)


@admin.register(ClickLog)
class ClickLogAdmin(admin.ModelAdmin):
    list_display = ("site_name_snapshot", "device", "referer", "created_at")
    list_filter = ("device", "created_at")
    search_fields = ("site_name_snapshot",)
    readonly_fields = [f.name for f in ClickLog._meta.fields]


@admin.register(ClickDailyStat)
class ClickDailyStatAdmin(admin.ModelAdmin):
    list_display = ("date", "site", "clicks")
    list_filter = ("date",)


@admin.register(HealthCheck)
class HealthCheckAdmin(admin.ModelAdmin):
    list_display = ("site", "is_ok", "http_status", "latency_ms", "checked_at")
    list_filter = ("is_ok",)
