from rest_framework import serializers

from apps.core.models import Announcement
from apps.sites.models import Category, Site, Tag


class CategorySerializer(serializers.ModelSerializer):
    site_count = serializers.SerializerMethodField()

    class Meta:
        model = Category
        fields = ["id", "name", "slug", "icon", "description", "sort_order", "site_count"]

    def get_site_count(self, obj):
        annotated = getattr(obj, "site_count", None)
        if annotated is not None:
            return annotated
        return obj.sites.filter(status=Site.Status.ACTIVE).count()


class TagSerializer(serializers.ModelSerializer):
    site_count = serializers.SerializerMethodField()

    class Meta:
        model = Tag
        fields = ["id", "name", "slug", "site_count"]

    def get_site_count(self, obj):
        annotated = getattr(obj, "site_count", None)
        if annotated is not None:
            return annotated
        return obj.sites.filter(status=Site.Status.ACTIVE).count()


class SiteSerializer(serializers.ModelSerializer):
    category = CategorySerializer(read_only=True)
    tags = serializers.SlugRelatedField(many=True, read_only=True, slug_field="name")
    logo = serializers.SerializerMethodField()
    status_display = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = Site
        fields = [
            "id",
            "name",
            "slug",
            "url",
            "logo",
            "description",
            "detail",
            "category",
            "tags",
            "status",
            "status_display",
            "is_featured",
            "open_in_new_tab",
            "click_count",
            "health_status",
            "updated_at",
        ]

    def get_logo(self, obj):
        if not obj.logo:
            return ""
        request = self.context.get("request")
        url = obj.logo.url
        return request.build_absolute_uri(url) if request else url


class AnnouncementSerializer(serializers.ModelSerializer):
    level_display = serializers.CharField(source="get_level_display", read_only=True)

    class Meta:
        model = Announcement
        fields = [
            "id",
            "title",
            "content",
            "level",
            "level_display",
            "is_pinned",
            "start_at",
            "end_at",
            "created_at",
        ]
