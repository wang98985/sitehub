"""安全响应头中间件。"""
import secrets

from django.conf import settings

# 公共页面使用 nonce 收紧脚本来源；内联样式仍放行（模板中大量 style 属性）
STRICT_CSP = (
    "default-src 'self'; "
    "img-src 'self' data: https:; "
    "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
    "font-src 'self' data: https://cdn.jsdelivr.net; "
    "script-src 'self' 'nonce-{nonce}' https://cdn.jsdelivr.net; "
    "connect-src 'self'; "
    "frame-ancestors 'none'; "
    "object-src 'none'; "
    "base-uri 'self'; "
    "form-action 'self'"
)

# Django Admin 与 DRF 浏览页包含大量内联脚本，单独放宽，避免功能不可用
RELAXED_CSP = (
    "default-src 'self'; "
    "img-src 'self' data:; "
    "style-src 'self' 'unsafe-inline'; "
    "font-src 'self' data:; "
    "script-src 'self' 'unsafe-inline'; "
    "frame-ancestors 'none'; "
    "object-src 'none'; "
    "base-uri 'self'; "
    "form-action 'self'"
)


class SecurityHeadersMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.csp_nonce = secrets.token_urlsafe(16)
        response = self.get_response(request)

        response.setdefault("X-Content-Type-Options", "nosniff")
        response.setdefault("X-Frame-Options", "DENY")
        response.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.setdefault(
            "Permissions-Policy", "geolocation=(), microphone=(), camera=()"
        )

        path = request.path or ""
        if path.startswith(("/django-admin/", "/api/")):
            response.setdefault("Content-Security-Policy", RELAXED_CSP)
        else:
            response.setdefault(
                "Content-Security-Policy",
                STRICT_CSP.format(nonce=request.csp_nonce),
            )

        if path.startswith("/dashboard/") or path.startswith("/api/"):
            response.setdefault("X-Robots-Tag", "noindex, nofollow")

        if not settings.DEBUG and path.startswith("/go/"):
            response.setdefault("Cache-Control", "no-store")

        return response
