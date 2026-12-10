"""站点业务服务：点击记录与健康检查。"""
import ipaddress
import socket
import time
import urllib.error
import urllib.request
from urllib.parse import urlparse

from django.conf import settings
from django.core.cache import cache
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from apps.core.utils import client_ip, device_from_ua, hash_ip, is_bot

from .models import ClickDailyStat, ClickLog, HealthCheck, Site


def invalidate_public_cache() -> None:
    """站点/分类变更后清理前台缓存。"""
    cache.delete_many(["public:stats:v1", "core:nav_categories:v1"])


def record_click(site: Site, request) -> bool:
    """记录一次跳转点击。返回是否真正写入（去重/机器人会返回 False）。"""
    user_agent = request.META.get("HTTP_USER_AGENT", "")[:255]
    if is_bot(user_agent):
        return False

    ip_hash_value = hash_ip(client_ip(request))
    dedupe_key = f"click:{ip_hash_value}:{site.pk}"
    if cache.get(dedupe_key):
        return False
    cache.set(dedupe_key, 1, settings.CLICK_DEDUPE_SECONDS)

    today = timezone.localdate()
    referer = request.META.get("HTTP_REFERER", "")[:255]
    user = request.user if getattr(request, "user", None).is_authenticated else None

    with transaction.atomic():
        Site.objects.filter(pk=site.pk).update(click_count=F("click_count") + 1)
        stat, _ = ClickDailyStat.objects.get_or_create(date=today, site=site)
        ClickDailyStat.objects.filter(pk=stat.pk).update(clicks=F("clicks") + 1)
        ClickLog.objects.create(
            site=site,
            site_name_snapshot=site.name,
            user=user,
            ip_hash=ip_hash_value,
            user_agent=user_agent,
            referer=referer,
            device=device_from_ua(user_agent),
        )
    return True


def _resolve_public_host(host: str) -> None:
    try:
        infos = socket.getaddrinfo(host, None)
    except socket.gaierror as exc:
        raise ValueError(f"域名解析失败：{exc}") from exc
    for info in infos:
        raw_ip = info[4][0].split("%")[0]
        try:
            ip = ipaddress.ip_address(raw_ip)
        except ValueError:
            continue
        if (
            ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_reserved
            or ip.is_multicast
            or not ip.is_global
        ):
            raise ValueError("目标解析到内网或保留地址，已拒绝访问")


def validate_outbound_url(url: str) -> None:
    parsed = urlparse(url)
    if parsed.scheme.lower() not in {"http", "https"}:
        raise ValueError("仅支持 http/https")
    if not parsed.hostname:
        raise ValueError("缺少域名")
    if parsed.username or parsed.password:
        raise ValueError("地址不能包含凭据")
    _resolve_public_host(parsed.hostname)


class _SafeRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        validate_outbound_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def check_site(site: Site, timeout: int = 5) -> HealthCheck:
    """检查站点可用性，带 SSRF 防护。结果写入数据库。"""
    started = time.perf_counter()
    status_code = None
    error = ""
    is_ok = False

    try:
        validate_outbound_url(site.url)
        opener = urllib.request.build_opener(_SafeRedirectHandler())
        request = urllib.request.Request(
            site.url,
            headers={
                "User-Agent": "SiteHubBot/1.0 (+health-check)",
                "Accept": "text/html,application/xhtml+xml",
            },
        )
        with opener.open(request, timeout=timeout) as response:
            status_code = response.status
            response.read(1024)
        is_ok = 200 <= (status_code or 0) < 400
        if not is_ok:
            error = f"HTTP {status_code}"
    except urllib.error.HTTPError as exc:
        status_code = exc.code
        error = f"HTTP {exc.code}"
    except (urllib.error.URLError, TimeoutError, ValueError, OSError) as exc:
        error = str(exc)[:200]

    latency_ms = int((time.perf_counter() - started) * 1000)
    record = HealthCheck.objects.create(
        site=site,
        is_ok=is_ok,
        http_status=status_code,
        latency_ms=latency_ms,
        error=error[:200],
    )
    Site.objects.filter(pk=site.pk).update(
        health_status=Site.Health.OK if is_ok else Site.Health.ERROR,
        last_checked_at=timezone.now(),
    )
    return record
