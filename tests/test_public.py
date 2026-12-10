import re

from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from apps.sites.models import Category, ClickLog, Site


class PublicSiteTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.category = Category.objects.create(name="工具", slug="tools")
        cls.site = Site.objects.create(
            name="测试站点",
            slug="test-site",
            url="https://example.com",
            category=cls.category,
            description="用于测试的站点",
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

    def test_home_ok(self):
        response = self.client.get(reverse("public:home"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "测试站点")
        self.assertNotContains(response, "隐藏站点")

    def test_category_filters_sites(self):
        response = self.client.get(reverse("public:category", args=["tools"]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "测试站点")

    def test_search_matches_name_and_description(self):
        response = self.client.get(reverse("public:search"), {"q": "测试"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "site/test-site")
        self.assertContains(response, "测试")

    def test_site_detail_ok(self):
        response = self.client.get(reverse("public:site_detail", args=["test-site"]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "访问站点")

    def test_hidden_site_detail_404(self):
        response = self.client.get(reverse("public:site_detail", args=["hidden-site"]))
        self.assertEqual(response.status_code, 404)

    def test_go_redirects_and_logs_click(self):
        response = self.client.get(reverse("public:go", args=["test-site"]))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "https://example.com")
        self.assertEqual(ClickLog.objects.count(), 1)
        self.site.refresh_from_db()
        self.assertEqual(self.site.click_count, 1)

    def test_go_deduplicates_rapid_clicks(self):
        self.client.get(reverse("public:go", args=["test-site"]))
        self.client.get(reverse("public:go", args=["test-site"]))
        self.assertEqual(ClickLog.objects.count(), 1)

    def test_go_hidden_site_404(self):
        response = self.client.get(reverse("public:go", args=["hidden-site"]))
        self.assertEqual(response.status_code, 404)

    def test_robots_and_sitemap(self):
        self.assertEqual(self.client.get("/robots.txt").status_code, 200)
        sitemap = self.client.get("/sitemap.xml")
        self.assertEqual(sitemap.status_code, 200)
        self.assertContains(sitemap, "test-site")

    def test_go_rejects_invalid_stored_url(self):
        Site.objects.create(
            name="非法站点",
            slug="bad-url",
            url="javascript:alert(1)",
            category=self.category,
            status=Site.Status.ACTIVE,
        )
        response = self.client.get(reverse("public:go", args=["bad-url"]))
        self.assertEqual(response.status_code, 404)

    def test_detail_html_is_sanitized_on_save(self):
        site = Site.objects.create(
            name="XSS 站点",
            slug="xss-site",
            url="https://xss.example.com",
            category=self.category,
            detail='<p>正常</p><script>alert(1)</script>',
        )
        self.assertNotIn("<script>", site.detail)
        self.assertIn("<p>正常</p>", site.detail)

    def test_csp_uses_matching_nonce(self):
        response = self.client.get(reverse("public:home"))
        csp = response["Content-Security-Policy"]
        match = re.search(r"'nonce-([^']+)'", csp)
        self.assertIsNotNone(match)
        self.assertIn(f'nonce="{match.group(1)}"', response.content.decode())
