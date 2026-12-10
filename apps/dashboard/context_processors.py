"""后台模板角色上下文。"""
from .decorators import ADMIN_GROUP, EDITOR_GROUP, is_admin, is_editor


def role_context(request):
    user = getattr(request, "user", None)
    return {
        "IS_ADMIN": bool(user and user.is_authenticated and is_admin(user)),
        "IS_EDITOR": bool(user and user.is_authenticated and is_editor(user)),
        "EDITOR_GROUP_NAME": EDITOR_GROUP,
        "ADMIN_GROUP_NAME": ADMIN_GROUP,
    }
