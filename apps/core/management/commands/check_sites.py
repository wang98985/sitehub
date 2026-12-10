"""批量执行站点健康检查。"""
from django.core.management.base import BaseCommand

from apps.sites.models import Site
from apps.sites.services import check_site


class Command(BaseCommand):
    help = "检查所有启用站点的 HTTP 可达性（带 SSRF 防护）"

    def handle(self, *args, **options):
        sites = Site.objects.filter(status=Site.Status.ACTIVE)
        ok_count = fail_count = 0
        for site in sites:
            record = check_site(site, timeout=5)
            if record.is_ok:
                ok_count += 1
                self.stdout.write(f"OK   {site.name} ({record.latency_ms}ms)")
            else:
                fail_count += 1
                self.stdout.write(
                    self.style.WARNING(
                        f"FAIL {site.name}: {record.error or record.http_status}"
                    )
                )
        self.stdout.write(
            self.style.SUCCESS(
                f"检查完成：正常 {ok_count} 个，异常 {fail_count} 个。"
            )
        )
