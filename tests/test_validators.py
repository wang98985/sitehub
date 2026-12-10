from django.core.exceptions import ValidationError
from django.test import RequestFactory, SimpleTestCase, override_settings

from apps.core.utils import client_ip, csv_safe
from apps.sites.validators import validate_logo_size, validate_site_url, validate_slug


class UrlValidatorTests(SimpleTestCase):
    def test_accepts_public_https(self):
        validate_site_url("https://example.com/path?a=1")
        validate_site_url("http://sub.example.com")

    def test_rejects_non_http_scheme(self):
        with self.assertRaises(ValidationError):
            validate_site_url("javascript:alert(1)")
        with self.assertRaises(ValidationError):
            validate_site_url("ftp://example.com")

    def test_rejects_private_and_loopback(self):
        for url in (
            "http://127.0.0.1",
            "http://localhost",
            "http://192.168.1.10",
            "http://10.0.0.5",
            "http://[::1]",
        ):
            with self.assertRaises(ValidationError, msg=url):
                validate_site_url(url)

    def test_rejects_credentials(self):
        with self.assertRaises(ValidationError):
            validate_site_url("https://user:pass@example.com")

    def test_rejects_empty(self):
        with self.assertRaises(ValidationError):
            validate_site_url("")


class SlugValidatorTests(SimpleTestCase):
    def test_accepts_normal_slug(self):
        validate_slug("my-site-01")

    def test_rejects_reserved(self):
        with self.assertRaises(ValidationError):
            validate_slug("admin")

    def test_rejects_uppercase_and_spaces(self):
        for value in ("MySite", "my site", "我的站点"):
            with self.assertRaises(ValidationError, msg=value):
                validate_slug(value)


class LogoValidatorTests(SimpleTestCase):
    def test_accepts_small_logo(self):
        validate_logo_size(type("File", (), {"size": 1024})())

    def test_rejects_oversized_logo(self):
        with self.assertRaises(ValidationError):
            validate_logo_size(type("File", (), {"size": 3 * 1024 * 1024})())


class CsvSafeTests(SimpleTestCase):
    def test_prefixes_formula_characters(self):
        for value in ("=1+1", "+x", "-x", "@x", "\tx", "\rx"):
            self.assertEqual(csv_safe(value), "'" + value, msg=value)

    def test_keeps_normal_values(self):
        self.assertEqual(csv_safe("正常站点"), "正常站点")
        self.assertEqual(csv_safe(123), "123")
        self.assertEqual(csv_safe(None), "")


class ClientIpTests(SimpleTestCase):
    def setUp(self):
        self.request = RequestFactory().get("/")
        self.request.META["REMOTE_ADDR"] = "1.2.3.4"
        self.request.META["HTTP_X_FORWARDED_FOR"] = "9.9.9.9, 5.6.7.8"

    @override_settings(TRUST_X_FORWARDED_FOR=False)
    def test_ignores_forwarded_header_by_default(self):
        self.assertEqual(client_ip(self.request), "1.2.3.4")

    @override_settings(TRUST_X_FORWARDED_FOR=True)
    def test_uses_rightmost_address_when_trusted(self):
        self.assertEqual(client_ip(self.request), "5.6.7.8")
