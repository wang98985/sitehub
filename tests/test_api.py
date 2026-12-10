from django.contrib.auth.models import Group, User
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from apps.sites.models import Category, ClickLog, Site


class PublicApiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.category = Category.objects.create(name="工具", slug="tools")
        cls.active = Site.objects.create(
            name="公开站点",
            slug="public-site",
            url="https://example.com",
            category=cls.category,
            status=Site.Status.ACTIVE,
        )
        cls.hidden = Site.objects.create(
            name="隐藏站点",
            slug="hidden-site",
            url="https://example.org",
            category=cls.category,
            status=Site.Status.HIDDEN,
        )

    def setUp(self):
        cache.clear()

    def test_site_list_only_active(self):
        response = self.client.get("/api/v1/sites/")
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["code"], 0)
        names = [item["name"] for item in payload["data"]]
        self.assertIn("公开站点", names)
        self.assertNotIn("隐藏站点", names)
        self.assertEqual(payload["pagination"]["total"], 1)

    def test_site_search(self):
        response = self.client.get("/api/v1/sites/", {"q": "公开"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()["data"]), 1)

    def test_click_api_records_click(self):
        response = self.client.post(
            reverse("site-click", args=["public-site"])
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["data"]["recorded"])
        self.assertEqual(ClickLog.objects.count(), 1)

    def test_click_api_deduplicates(self):
        self.client.post(reverse("site-click", args=["public-site"]))
        second = self.client.post(reverse("site-click", args=["public-site"]))
        self.assertFalse(second.json()["data"]["recorded"])

    def test_admin_api_requires_staff(self):
        response = self.client.get("/api/v1/admin/overview/")
        self.assertIn(response.status_code, (401, 403))

    def test_admin_api_allows_admin_group(self):
        group = Group.objects.create(name="管理员")
        user = User.objects.create_user("manager", password="pass12345", is_staff=True)
        user.groups.add(group)
        self.client.force_login(user)
        response = self.client.get("/api/v1/admin/overview/")
        self.assertEqual(response.status_code, 200)

    def test_admin_api_denies_plain_staff(self):
        user = User.objects.create_user("staffer", password="pass12345", is_staff=True)
        self.client.force_login(user)
        response = self.client.get("/api/v1/admin/overview/")
        self.assertEqual(response.status_code, 403)
