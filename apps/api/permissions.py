"""API 权限。"""
from rest_framework.permissions import BasePermission

ADMIN_GROUP = "管理员"


class IsDashboardAdmin(BasePermission):
    """仅允许后台管理员（不是普通 is_staff 运营）。"""

    message = "需要管理员权限。"

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and (
                user.is_superuser
                or user.groups.filter(name=ADMIN_GROUP).exists()
            )
        )
