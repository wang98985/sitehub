"""站点相关校验器。"""
import ipaddress
import re
from urllib.parse import urlparse

from django.core.exceptions import ValidationError

SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,99}$")

RESERVED_SLUGS = {
    "admin",
    "api",
    "dashboard",
    "go",
    "static",
    "media",
    "login",
    "logout",
    "search",
    "category",
    "site",
    "about",
    "new",
    "edit",
}


def validate_slug(value: str) -> None:
    value = (value or "").strip()
    if value != value.lower():
        raise ValidationError("标识仅允许小写字母。")
    if value in RESERVED_SLUGS:
        raise ValidationError("该标识为系统保留字，请更换。")
    if not SLUG_RE.match(value):
        raise ValidationError("标识仅允许小写字母、数字和连字符，长度 2-100。")


def _reject_private_host(host: str) -> None:
    host = (host or "").lower().rstrip(".")
    if not host:
        raise ValidationError("缺少域名。")
    if host in {"localhost", "localhost.localdomain"} or host.endswith(
        (".local", ".internal", ".lan")
    ):
        raise ValidationError("不允许使用内网或本地域名。")
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return
    if (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_reserved
        or ip.is_multicast
        or not ip.is_global
    ):
        raise ValidationError("不允许使用内网、回环或保留 IP 地址。")


def validate_site_url(value: str) -> None:
    value = (value or "").strip()
    if not value:
        raise ValidationError("请填写站点地址。")
    if len(value) > 500:
        raise ValidationError("站点地址过长（最多 500 字符）。")
    try:
        parsed = urlparse(value)
    except ValueError as exc:
        raise ValidationError("站点地址格式不正确。") from exc

    if parsed.scheme.lower() not in {"http", "https"}:
        raise ValidationError("仅支持 http 或 https 地址。")
    if not parsed.hostname:
        raise ValidationError("站点地址缺少域名。")
    if parsed.username or parsed.password:
        raise ValidationError("站点地址不能包含用户名或密码。")
    try:
        _ = parsed.port
    except ValueError as exc:
        raise ValidationError("站点端口不合法。") from exc
    _reject_private_host(parsed.hostname)


def validate_public_http_url(value: str) -> str:
    """供健康检查等方式复用，返回规范化后的 URL。"""
    value = (value or "").strip()
    validate_site_url(value)
    return value


MAX_LOGO_BYTES = 2 * 1024 * 1024


def validate_logo_size(value) -> None:
    """限制 Logo 上传体积，避免占满磁盘。"""
    if value and getattr(value, "size", 0) > MAX_LOGO_BYTES:
        raise ValidationError("Logo 图片不能超过 2MB。")
