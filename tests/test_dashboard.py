from django.contrib.auth.models import Group, User
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from apps.core.models import Setting
from apps.sites.models import Category, Site


class DashboardPermissionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.category = Category.objects.create(name="工具", slug="tools")
        cls.site = Site.objects.create(
            name="已有站点",
            slug="existing-site",
            url="https://example.com",
            category=cls.category,
            status=Site.Status.ACTIVE,
        )
        editor_group = Group.objects.create(name="运营")
        admin_group = Group.objects.create(name="管理员")

        cls.editor = User.objects.create_user(
            "editor", password="editor12345", is_staff=True
        )
        cls.editor.groups.add(editor_group)

        cls.admin = User.objects.create_user(
            "manager", password="manager12345", is_staff=True
        )
        cls.admin.groups.add(admin_group)

        cls.superuser = User.objects.create_superuser(
            "root", "root@example.com", "root12345"
        )

    def setUp(self):
        cache.clear()

    def test_anonymous_redirected_to_login(self):
        response = self.client.get(reverse("dashboard:overview"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/dashboard/login/", response["Location"])

    def test_editor_can_access_site_list(self):
        self.client.force_login(self.editor)
        response = self.client.get(reverse("dashboard:site_list"))
        self.assertEqual(response.status_code, 200)

    def test_editor_cannot_access_user_management(self):
        self.client.force_login(self.editor)
        response = self.client.get(reverse("dashboard:user_list"))
        self.assertEqual(response.status_code, 403)

    def test_editor_cannot_delete_site(self):
        self.client.force_login(self.editor)
        response = self.client.post(
            reverse("dashboard:site_delete", args=[self.site.pk])
        )
        self.assertEqual(response.status_code, 403)
        self.assertTrue(Site.objects.filter(pk=self.site.pk).exists())

    def test_admin_can_delete_site(self):
        self.client.force_login(self.admin)
        response = self.client.post(
            reverse("dashboard:site_delete", args=[self.site.pk])
        )
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Site.objects.filter(pk=self.site.pk).exists())

    def test_admin_can_create_site(self):
        self.client.force_login(self.admin)
        response = self.client.post(
            reverse("dashboard:site_create"),
            {
                "name": "新站点",
                "slug": "new-site",
                "url": "https://new.example.com",
                "category": self.category.pk,
                "status": Site.Status.ACTIVE,
                "sort_order": 10,
                "open_in_new_tab": "on",
            },
        )
        self.assertEqual(response.status_code, 302)
        site = Site.objects.get(slug="new-site")
        self.assertEqual(site.url, "https://new.example.com")
        self.assertEqual(site.created_by, self.admin)

    def test_site_form_adds_https_scheme(self):
        self.client.force_login(self.admin)
        response = self.client.post(
            reverse("dashboard:site_create"),
            {
                "name": "无协议站点",
                "slug": "no-scheme",
                "url": "no-scheme.example.com",
                "category": self.category.pk,
                "status": Site.Status.ACTIVE,
                "sort_order": 0,
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            Site.objects.get(slug="no-scheme").url,
            "https://no-scheme.example.com",
        )

    def test_category_with_sites_cannot_be_deleted(self):
        self.client.force_login(self.admin)
        response = self.client.post(
            reverse("dashboard:category_delete", args=[self.category.pk])
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Category.objects.filter(pk=self.category.pk).exists())

    def test_settings_save(self):
        self.client.force_login(self.admin)
        response = self.client.post(
            reverse("dashboard:settings"),
            {
                "site_name": "我的站点中枢",
                "site_description": "统一入口",
                "footer_text": "页脚",
                "icp_number": "",
                "seo_keywords": "导航",
                "click_log_retention_days": 30,
                "announcement_enabled": "on",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Setting.objects.get(key="site_name").value, "我的站点中枢")

    def test_editor_can_access_analytics(self):
        self.client.force_login(self.editor)
        self.assertEqual(
            self.client.get(reverse("dashboard:analytics")).status_code, 200
        )

    def test_editor_cannot_export_csv(self):
        self.client.force_login(self.editor)
        response = self.client.get(reverse("dashboard:analytics_export"))
        self.assertEqual(response.status_code, 403)
