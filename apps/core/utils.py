"""通用工具函数。"""
import hashlib
import re

import nh3
from django.conf import settings

ALLOWED_TAGS = {
    "p",
    "br",
    "strong",
    "em",
    "u",
    "s",
    "ul",
    "ol",
    "li",
    "blockquote",
    "code",
    "pre",
    "h2",
    "h3",
    "h4",
    "a",
    "img",
    "span",
    "hr",
}
ALLOWED_ATTRIBUTES = {
    # rel 由 nh3 通过 link_rel 自动注入（noopener noreferrer）
    "a": {"href", "title", "target"},
    "img": {"src", "alt", "title", "width", "height", "loading"},
    "span": {"class"},
    "code": {"class"},
}
ALLOWED_PROTOCOLS = {"http", "https", "mailto"}

BOT_PATTERN = re.compile(
    r"(bot|spider|crawl|slurp|bingpreview|facebookexternalhit|headless|phantom)",
    re.I,
)
MOBILE_PATTERN = re.compile(r"(mobile|android|iphone|ipad|ipod|windows phone)", re.I)
TABLET_PATTERN = re.compile(r"(ipad|tablet|kindle|playbook)", re.I)


def sanitize_html(value: str) -> str:
    """清洗富文本，避免存储型 XSS。"""
    return nh3.clean(
        value or "",
        tags=ALLOWED_TAGS,
        clean_content_tags={"script", "style"},
        attributes=ALLOWED_ATTRIBUTES,
        url_schemes=ALLOWED_PROTOCOLS,
    )


def client_ip(request) -> str:
    """获取客户端 IP。

    默认只信任 REMOTE_ADDR；部署在反向代理后时，打开
    TRUST_X_FORWARDED_FOR 并取最右侧地址（由可信代理追加）。
    """
    if getattr(settings, "TRUST_X_FORWARDED_FOR", False):
        real_ip = (request.META.get("HTTP_X_REAL_IP") or "").strip()
        if real_ip:
            return real_ip
        forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
        parts = [part.strip() for part in forwarded.split(",") if part.strip()]
        if parts:
            return parts[-1]
    return request.META.get("REMOTE_ADDR", "") or "0.0.0.0"


def csv_safe(value) -> str:
    """防止 CSV 公式注入：以公式字符开头的单元格加单引号前缀。"""
    text = "" if value is None else str(value)
    if text and text[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + text
    return text


def hash_ip(ip: str) -> str:
    salt = getattr(settings, "CLICK_IP_SALT", "")
    return hashlib.sha256(f"{salt}{ip}".encode()).hexdigest()


def device_from_ua(user_agent: str) -> str:
    ua = user_agent or ""
    if BOT_PATTERN.search(ua):
        return "bot"
    if TABLET_PATTERN.search(ua):
        return "tablet"
    if MOBILE_PATTERN.search(ua):
        return "mobile"
    return "desktop"


def is_bot(user_agent: str) -> bool:
    return bool(BOT_PATTERN.search(user_agent or ""))
