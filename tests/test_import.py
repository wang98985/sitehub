from django.contrib.auth.models import Group, User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from apps.sites.models import Category, Site, Tag

CSV_HEADER = "站点名称,标识,站点地址,分类,标签,描述,状态,精选,排序\n"


class SiteImportTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.category = Category.objects.create(name="开发工具", slug="tools")
        admin_group = Group.objects.create(name="管理员")
        editor_group = Group.objects.create(name="运营")
        cls.admin = User.objects.create_user(
            "admin", password="admin12345", is_staff=True
        )
        cls.admin.groups.add(admin_group)
        cls.editor = User.objects.create_user(
            "editor", password="editor12345", is_staff=True
        )
        cls.editor.groups.add(editor_group)

    def _upload(self, rows):
        content = (CSV_HEADER + rows).encode("utf-8")
        return SimpleUploadedFile("sites.csv", content, content_type="text/csv")

    def test_import_valid_csv(self):
        self.client.force_login(self.admin)
        response = self.client.post(
            reverse("dashboard:site_import"),
            {
                "file": self._upload(
                    "导入站点,import-site,import.example.com,开发工具,常用|效率,描述,1,是,5\n"
                )
            },
        )
        self.assertEqual(response.status_code, 302)
        site = Site.objects.get(slug="import-site")
        self.assertEqual(site.url, "https://import.example.com")
        self.assertEqual(site.created_by, self.admin)
        self.assertTrue(site.is_featured)
        self.assertEqual(site.tags.count(), 2)
        self.assertTrue(Tag.objects.filter(name="常用").exists())

    def test_import_rejects_invalid_url_without_writing(self):
        self.client.force_login(self.admin)
        response = self.client.post(
            reverse("dashboard:site_import"),
            {
                "file": self._upload(
                    "非法站点,bad-site,http://127.0.0.1,开发工具,,,1,否,0\n"
                )
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Site.objects.filter(slug="bad-site").exists())

    def test_import_rejects_missing_category(self):
        self.client.force_login(self.admin)
        response = self.client.post(
            reverse("dashboard:site_import"),
            {
                "file": self._upload(
                    "无分类站点,no-category,https://no-category.example.com,不存在分类,,,1,否,0\n"
                )
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "不存在")
        self.assertFalse(Site.objects.filter(slug="no-category").exists())

    def test_editor_cannot_import(self):
        self.client.force_login(self.editor)
        response = self.client.post(
            reverse("dashboard:site_import"),
            {"file": self._upload("站点,site,https://site.example.com,开发工具,,,1,否,0\n")},
        )
        self.assertEqual(response.status_code, 403)

    def test_template_download(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("dashboard:site_import_template"))
        self.assertEqual(response.status_code, 200)
        self.assertIn("attachment", response["Content-Disposition"])
        self.assertIn("站点名称", response.content.decode("utf-8-sig"))
