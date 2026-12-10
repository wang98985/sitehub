import os

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction


class Command(BaseCommand):
    help = "根据环境变量创建或更新管理员账号（用于 Render 首次部署）"

    @transaction.atomic
    def handle(self, *args, **options):
        username = os.environ.get("DJANGO_SUPERUSER_USERNAME", "").strip()
        password = os.environ.get("DJANGO_SUPERUSER_PASSWORD", "")
        email = os.environ.get("DJANGO_SUPERUSER_EMAIL", "").strip()

        if not username or not password:
            self.stdout.write("跳过管理员创建：未设置 DJANGO_SUPERUSER_USERNAME/PASSWORD")
            return

        user_model = get_user_model()
        user, created = user_model.objects.get_or_create(
            username=username, defaults={"email": email}
        )
        user.is_staff = True
        user.is_superuser = True
        if email and not user.email:
            user.email = email
        if created:
            user.set_password(password)
        user.save()

        action = "创建" if created else "更新"
        self.stdout.write(f"管理员{action}完成：{username}")
