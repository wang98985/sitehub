"""后台权限装饰器。"""
from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied

EDITOR_GROUP = "运营"
ADMIN_GROUP = "管理员"


def is_editor(user) -> bool:
    return bool(
        user.is_authenticated
        and (
            user.is_superuser
            or user.is_staff
            or user.groups.filter(name=EDITOR_GROUP).exists()
        )
    )


def is_admin(user) -> bool:
    return bool(
        user.is_authenticated
        and (user.is_superuser or user.groups.filter(name=ADMIN_GROUP).exists())
    )


def _role_required(check, message):
    def decorator(view):
        @login_required
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            if not check(request.user):
                raise PermissionDenied(message)
            return view(request, *args, **kwargs)

        return wrapper

    return decorator


editor_required = _role_required(is_editor, "需要运营或管理员权限。")
admin_required = _role_required(is_admin, "需要管理员权限。")
