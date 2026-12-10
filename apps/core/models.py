from django.db import models
from django.utils import timezone

from .utils import sanitize_html


class Setting(models.Model):
    """平台级键值配置。"""

    key = models.CharField("配置键", max_length=64, unique=True)
    value = models.TextField("配置值", blank=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        verbose_name = "系统设置"
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.key


class Announcement(models.Model):
    """前台公告。"""

    class Level(models.IntegerChoices):
        NORMAL = 0, "普通"
        IMPORTANT = 1, "重要"
        MAINTENANCE = 2, "维护"

    title = models.CharField("标题", max_length=120)
    content = models.TextField("内容")
    level = models.SmallIntegerField(
        "级别", choices=Level.choices, default=Level.NORMAL
    )
    is_active = models.BooleanField("启用", default=True)
    is_pinned = models.BooleanField("置顶", default=False)
    start_at = models.DateTimeField("生效时间", null=True, blank=True)
    end_at = models.DateTimeField("失效时间", null=True, blank=True)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)

    class Meta:
        verbose_name = "公告"
        verbose_name_plural = verbose_name
        ordering = ["-is_pinned", "-created_at"]

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        # 统一在写入时清洗富文本，覆盖 Django Admin、脚本等所有入口
        self.content = sanitize_html(self.content)
        super().save(*args, **kwargs)

    def is_live(self, now=None):
        now = now or timezone.now()
        if not self.is_active:
            return False
        if self.start_at and self.start_at > now:
            return False
        if self.end_at and self.end_at < now:
            return False
        return True


class AuditLog(models.Model):
    """后台操作审计。"""

    actor = models.ForeignKey(
        "auth.User",
        verbose_name="操作人",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_logs",
    )
    action = models.CharField("动作", max_length=30)
    target_type = models.CharField("对象类型", max_length=30)
    target_id = models.CharField("对象 ID", max_length=64, blank=True)
    detail = models.JSONField("详情", default=dict, blank=True)
    ip_hash = models.CharField("IP 哈希", max_length=64, blank=True)
    created_at = models.DateTimeField("操作时间", auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = "审计日志"
        verbose_name_plural = verbose_name
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["target_type", "target_id"]),
            models.Index(fields=["actor", "created_at"]),
        ]

    def __str__(self):
        return f"{self.actor} {self.action} {self.target_type}:{self.target_id}"
