"""按保留期清理点击日志。"""
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.core.services import get_setting
from apps.sites.models import ClickLog


class Command(BaseCommand):
    help = "删除超过保留期的点击日志"

    def handle(self, *args, **options):
        raw = get_setting("click_log_retention_days", "180")
        try:
            days = max(7, int(raw))
        except (TypeError, ValueError):
            days = 180
        cutoff = timezone.now() - timedelta(days=days)
        qs = ClickLog.objects.filter(created_at__lt=cutoff)
        total = qs.count()
        qs.delete()
        self.stdout.write(
            self.style.SUCCESS(f"已清理 {total} 条早于 {cutoff:%Y-%m-%d} 的点击日志。")
        )
