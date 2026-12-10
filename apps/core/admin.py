from django.contrib import admin

from .models import Announcement, AuditLog, Setting


@admin.register(Setting)
class SettingAdmin(admin.ModelAdmin):
    list_display = ("key", "value", "updated_at")
    search_fields = ("key",)


@admin.register(Announcement)
class AnnouncementAdmin(admin.ModelAdmin):
    list_display = ("title", "level", "is_active", "is_pinned", "start_at", "end_at")
    list_filter = ("level", "is_active", "is_pinned")
    search_fields = ("title", "content")


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ("actor", "action", "target_type", "target_id", "created_at")
    list_filter = ("action", "target_type")
    search_fields = ("actor__username", "target_id")
    readonly_fields = (
        "actor",
        "action",
        "target_type",
        "target_id",
        "detail",
        "ip_hash",
        "created_at",
    )
