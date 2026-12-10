"""生成演示数据，方便本地验收。"""
import random
from datetime import timedelta

from django.contrib.auth.models import Group, User
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone
from django.utils.text import slugify

from apps.core.models import Announcement, Setting
from apps.core.services import DEFAULT_SETTINGS
from apps.sites.models import Category, ClickDailyStat, ClickLog, Site, Tag

CATEGORIES = [
    ("开发工具", "tools", "bi-terminal", "日常开发、部署与调试工具", 10),
    ("学习文档", "docs", "bi-book", "教程、文档与知识库", 20),
    ("设计灵感", "design", "bi-palette", "设计参考与素材", 30),
    ("效率协作", "productivity", "bi-lightning-charge", "提升效率的站点与服务", 40),
    ("社区资讯", "community", "bi-people", "技术社区与资讯", 50),
    ("资源素材", "assets", "bi-collection", "图片、图标与素材", 60),
]

TAGS = ["常用", "开源", "文档", "设计", "效率", "社区", "AI", "免费"]

TAG_SLUGS = {
    "常用": "common",
    "开源": "opensource",
    "文档": "docs",
    "设计": "design",
    "效率": "productivity",
    "社区": "community",
    "AI": "ai",
    "免费": "free",
}

SITES = [
    ("Python 官方文档", "python-docs", "https://docs.python.org/zh-cn/3/", "docs", "Python 官方中文文档与教程。", ["文档", "常用"], 1, True),
    ("GitHub", "github", "https://github.com", "tools", "代码托管与开源协作平台。", ["开源", "常用"], 1, True),
    ("MDN Web Docs", "mdn", "https://developer.mozilla.org/zh-CN/", "docs", "Web 技术权威文档。", ["文档", "常用"], 1, False),
    ("Figma", "figma", "https://www.figma.com", "design", "在线协作设计工具。", ["设计", "效率"], 1, True),
    ("Notion", "notion", "https://www.notion.so", "productivity", "文档、知识库与项目管理。", ["效率", "常用"], 1, True),
    ("Dribbble", "dribbble", "https://dribbble.com", "design", "设计师作品与灵感社区。", ["设计", "社区"], 1, False),
    ("Unsplash", "unsplash", "https://unsplash.com", "assets", "高质量免费图片素材。", ["免费", "设计"], 1, False),
    ("Bilibili", "bilibili", "https://www.bilibili.com", "community", "视频社区与学习资源。", ["社区", "常用"], 1, False),
    ("V2EX", "v2ex", "https://www.v2ex.com", "community", "程序员与创意工作者社区。", ["社区"], 1, False),
    ("少数派", "sspai", "https://sspai.com", "community", "效率工具与数字生活内容。", ["效率", "社区"], 2, False),
    ("掘金", "juejin", "https://juejin.cn", "community", "开发者技术社区与专栏。", ["社区", "文档"], 1, False),
    ("Cloudflare", "cloudflare", "https://www.cloudflare.com", "tools", "DNS、CDN 与网站安全服务。", ["常用", "免费"], 1, False),
    ("内部测试站", "internal-demo", "https://example.com", "tools", "用于验证隐藏状态的示例站点。", ["常用"], 0, False),
]

REFERERS = [
    "",
    "https://www.google.com/",
    "https://www.baidu.com/",
    "https://www.zhihu.com/",
    "https://weibo.com/",
]


class Command(BaseCommand):
    help = "生成演示账号、分类、标签、站点、公告与点击数据"

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset-passwords",
            action="store_true",
            help="重置 admin/editor 的演示密码",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        self.stdout.write("初始化角色与演示账号…")
        editor_group, _ = Group.objects.get_or_create(name="运营")
        admin_group, _ = Group.objects.get_or_create(name="管理员")
        admin, admin_created = User.objects.get_or_create(
            username="admin",
            defaults={"email": "admin@example.com", "is_staff": True, "is_superuser": True},
        )
        if admin_created or options["reset_passwords"]:
            admin.is_staff = True
            admin.is_superuser = True
            admin.set_password("admin12345")
            admin.save()
        admin.groups.add(admin_group)

        editor, editor_created = User.objects.get_or_create(
            username="editor",
            defaults={"email": "editor@example.com", "is_staff": True},
        )
        if editor_created or options["reset_passwords"]:
            editor.is_staff = True
            editor.set_password("editor12345")
            editor.save()
        editor.groups.add(editor_group)

        self.stdout.write("初始化平台设置…")
        for key, value in DEFAULT_SETTINGS.items():
            Setting.objects.get_or_create(key=key, defaults={"value": value})

        self.stdout.write("初始化分类与标签…")
        category_map = {}
        for name, slug, icon, description, order in CATEGORIES:
            category, _ = Category.objects.get_or_create(
                slug=slug,
                defaults={
                    "name": name,
                    "icon": icon,
                    "description": description,
                    "sort_order": order,
                },
            )
            category_map[slug] = category

        tag_map = {}
        for name in TAGS:
            tag, _ = Tag.objects.get_or_create(
                name=name,
                defaults={"slug": TAG_SLUGS.get(name) or slugify(name) or f"tag-{len(tag_map) + 1}"},
            )
            tag_map[name] = tag

        if Site.objects.exists():
            self.stdout.write(
                self.style.WARNING("已存在站点数据，跳过站点与点击数据初始化。")
            )
        else:
            self.stdout.write("初始化站点…")
            site_map = {}
            for index, (name, slug, url, category_slug, desc, tags, status, featured) in enumerate(SITES):
                site = Site.objects.create(
                    name=name,
                    slug=slug,
                    url=url,
                    category=category_map[category_slug],
                    description=desc,
                    detail=f"<p>{desc}</p><p>这是演示站点，请在后台替换成你自己的网站。</p>",
                    status=status,
                    is_featured=featured,
                    sort_order=index * 10,
                    seo_title=f"{name} - 演示站点",
                    seo_description=desc,
                )
                site.tags.set([tag_map[t] for t in tags if t in tag_map])
                site_map[slug] = site

            self.stdout.write("生成最近 14 天点击数据…")
            rng = random.Random(20261210)
            now = timezone.now()
            logs = []
            daily = {}
            for site in site_map.values():
                if site.status == Site.Status.HIDDEN:
                    continue
                total = 0
                for days_ago in range(14):
                    clicks = rng.randint(3, 12)
                    if days_ago == 0:
                        clicks = max(1, clicks // 2)
                    total += clicks
                    base_day = timezone.localdate(now) - timedelta(days=days_ago)
                    daily[(base_day, site.pk)] = clicks
                    for _ in range(clicks):
                        created = now - timedelta(
                            days=days_ago,
                            hours=rng.randint(0, 10),
                            minutes=rng.randint(0, 59),
                        )
                        device = rng.choices(
                            ["desktop", "mobile", "tablet"],
                            weights=[6, 3, 1],
                        )[0]
                        logs.append(
                            ClickLog(
                                site=site,
                                site_name_snapshot=site.name,
                                ip_hash=f"{rng.getrandbits(256):064x}",
                                user_agent="SeedBot/1.0",
                                referer=rng.choice(REFERERS),
                                device=device,
                                created_at=created,
                            )
                        )
                Site.objects.filter(pk=site.pk).update(click_count=total)

            ClickLog.objects.bulk_create(logs, batch_size=500)
            ClickDailyStat.objects.bulk_create(
                [
                    ClickDailyStat(date=date, site_id=site_id, clicks=clicks)
                    for (date, site_id), clicks in daily.items()
                ],
                batch_size=500,
            )

            self.stdout.write("初始化公告…")
            Announcement.objects.get_or_create(
                title="SiteHub 演示站已上线",
                defaults={
                    "content": "<p>这是一个跳板型统一门户示例。你可以在后台维护站点、分类与公告。</p>",
                    "level": Announcement.Level.NORMAL,
                    "is_pinned": True,
                },
            )
            Announcement.objects.get_or_create(
                title="部分站点维护提醒",
                defaults={
                    "content": "<p>「少数派」正在维护中，前台会显示维护状态。</p>",
                    "level": Announcement.Level.MAINTENANCE,
                },
            )

            self.stdout.write(
                self.style.SUCCESS(
                    f"完成：{len(site_map)} 个站点，{len(logs)} 条点击日志。"
                )
            )

        self.stdout.write("")
        self.stdout.write(self.style.SUCCESS("演示账号："))
        self.stdout.write("  管理员  admin  / admin12345")
        self.stdout.write("  运营    editor / editor12345")
        self.stdout.write("请登录后立即修改密码，并替换演示站点。")
