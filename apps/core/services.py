"""核心业务服务：配置缓存与审计日志。"""
from django.core.cache import cache
from django.db import DatabaseError

from .models import AuditLog, Setting
from .utils import client_ip, hash_ip

SETTINGS_CACHE_KEY = "core:settings:v1"

DEFAULT_SETTINGS = {
    "site_name": "SiteHub 站点中枢",
    "site_description": "把分散的自有站点，收进一个统一入口。",
    "footer_text": "专注聚合自己的网站，做一个干净、快速的入口。",
    "icp_number": "",
    "seo_keywords": "站点导航,网站聚合,个人门户",
    "click_log_retention_days": "180",
    "announcement_enabled": "1",
}


def get_settings_map() -> dict:
    data = cache.get(SETTINGS_CACHE_KEY)
    if data is None:
        try:
            data = {**DEFAULT_SETTINGS}
            data.update(dict(Setting.objects.values_list("key", "value")))
        except (DatabaseError, Exception):
            data = dict(DEFAULT_SETTINGS)
        cache.set(SETTINGS_CACHE_KEY, data, 300)
    return data


def get_setting(key: str, default: str = "") -> str:
    return get_settings_map().get(key, default)


def set_settings(values: dict) -> None:
    for key, value in values.items():
        Setting.objects.update_or_create(
            key=key, defaults={"value": "" if value is None else str(value)}
        )
    cache.delete(SETTINGS_CACHE_KEY)


def log_action(
    request,
    action: str,
    target_type: str,
    target_id="",
    detail: dict | None = None,
) -> None:
    AuditLog.objects.create(
        actor=request.user if getattr(request, "user", None).is_authenticated else None,
        action=action,
        target_type=target_type,
        target_id=str(target_id or ""),
        detail=detail or {},
        ip_hash=hash_ip(client_ip(request)),
    )
