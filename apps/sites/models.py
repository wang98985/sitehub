from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils import timezone

from apps.core.utils import sanitize_html

from .validators import validate_logo_size, validate_site_url, validate_slug


class Category(models.Model):
    name = models.CharField("分类名称", max_length=50)
    slug = models.SlugField("标识", max_length=50, unique=True, validators=[validate_slug])
    icon = models.CharField(
        "图标", max_length=100, blank=True, default="bi-grid", help_text="Bootstrap Icons 类名"
    )
    description = models.CharField("描述", max_length=200, blank=True)
    sort_order = models.IntegerField("排序", default=0)
    is_visible = models.BooleanField("前台可见", default=True)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        verbose_name = "分类"
        verbose_name_plural = verbose_name
        ordering = ["sort_order", "id"]

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("public:category", args=[self.slug])


class Tag(models.Model):
    name = models.CharField("标签名", max_length=30, unique=True)
    slug = models.SlugField("标识", max_length=30, unique=True, validators=[validate_slug])
    created_at = models.DateTimeField("创建时间", auto_now_add=True)

    class Meta:
        verbose_name = "标签"
        verbose_name_plural = verbose_name
        ordering = ["name"]

    def __str__(self):
        return self.name


class Site(models.Model):
    class Status(models.IntegerChoices):
        HIDDEN = 0, "隐藏"
        ACTIVE = 1, "正常"
        MAINTENANCE = 2, "维护中"

    class Health(models.IntegerChoices):
        UNKNOWN = 0, "未知"
        OK = 1, "正常"
        ERROR = 2, "异常"

    name = models.CharField("站点名称", max_length=100)
    slug = models.SlugField("标识", max_length=100, unique=True, validators=[validate_slug])
    url = models.CharField(
        "站点地址", max_length=500, unique=True, validators=[validate_site_url]
    )
    logo = models.ImageField(
        "Logo", upload_to="logos/%Y/%m/", blank=True, validators=[validate_logo_size]
    )
    description = models.CharField("一句话描述", max_length=300, blank=True)
    detail = models.TextField("详细介绍", blank=True)
    category = models.ForeignKey(
        Category,
        verbose_name="分类",
        on_delete=models.PROTECT,
        related_name="sites",
    )
    tags = models.ManyToManyField(Tag, verbose_name="标签", blank=True, related_name="sites")
    status = models.SmallIntegerField(
        "状态", choices=Status.choices, default=Status.ACTIVE
    )
    is_featured = models.BooleanField("精选", default=False)
    open_in_new_tab = models.BooleanField("新窗口打开", default=False)
    sort_order = models.IntegerField("排序", default=0)
    click_count = models.BigIntegerField("累计点击", default=0)
    health_status = models.SmallIntegerField(
        "健康状态", choices=Health.choices, default=Health.UNKNOWN
    )
    last_checked_at = models.DateTimeField("最近检查", null=True, blank=True)
    seo_title = models.CharField("SEO 标题", max_length=150, blank=True)
    seo_description = models.CharField("SEO 描述", max_length=300, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="创建人",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_sites",
    )
    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        verbose_name = "站点"
        verbose_name_plural = verbose_name
        ordering = ["sort_order", "-click_count", "id"]
        indexes = [
            models.Index(fields=["category", "status", "sort_order"]),
            models.Index(fields=["is_featured", "status"]),
            models.Index(fields=["-click_count"]),
        ]

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("public:site_detail", args=[self.slug])

    def get_go_url(self):
        return reverse("public:go", args=[self.slug])

    @property
    def is_active(self):
        return self.status == self.Status.ACTIVE

    def save(self, *args, **kwargs):
        # 统一在写入时清洗富文本，覆盖 Django Admin、脚本等所有入口
        self.detail = sanitize_html(self.detail)
        super().save(*args, **kwargs)


class ClickLog(models.Model):
    site = models.ForeignKey(
        Site,
        verbose_name="站点",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="clicks",
    )
    site_name_snapshot = models.CharField("站点名称快照", max_length=100)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="用户",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="site_clicks",
    )
    ip_hash = models.CharField("IP 哈希", max_length=64, blank=True)
    user_agent = models.CharField("UA", max_length=255, blank=True)
    referer = models.CharField("来源", max_length=255, blank=True)
    device = models.CharField("设备", max_length=20, blank=True)
    created_at = models.DateTimeField("点击时间", default=timezone.now, db_index=True)

    class Meta:
        verbose_name = "点击日志"
        verbose_name_plural = verbose_name
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["site", "created_at"]),
        ]

    def __str__(self):
        return f"{self.site_name_snapshot} @ {self.created_at:%Y-%m-%d %H:%M}"


class ClickDailyStat(models.Model):
    date = models.DateField("日期", db_index=True)
    site = models.ForeignKey(
        Site, verbose_name="站点", on_delete=models.CASCADE, related_name="daily_stats"
    )
    clicks = models.PositiveIntegerField("点击数", default=0)

    class Meta:
        verbose_name = "每日点击统计"
        verbose_name_plural = verbose_name
        constraints = [
            models.UniqueConstraint(fields=["date", "site"], name="uniq_daily_site")
        ]
        ordering = ["-date"]

    def __str__(self):
        return f"{self.date} {self.site_id}: {self.clicks}"


class HealthCheck(models.Model):
    site = models.ForeignKey(
        Site, verbose_name="站点", on_delete=models.CASCADE, related_name="health_checks"
    )
    is_ok = models.BooleanField("是否正常")
    http_status = models.SmallIntegerField("HTTP 状态", null=True, blank=True)
    latency_ms = models.IntegerField("耗时(ms)", null=True, blank=True)
    error = models.CharField("错误", max_length=200, blank=True)
    checked_at = models.DateTimeField("检查时间", auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = "健康检查"
        verbose_name_plural = verbose_name
        ordering = ["-checked_at"]
        indexes = [models.Index(fields=["site", "checked_at"])]

    def __str__(self):
        return f"{self.site_id} {'OK' if self.is_ok else 'FAIL'}"
