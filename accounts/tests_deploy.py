"""PD4 deployment tests: production settings read from environment variables."""
import os
import subprocess
import sys

from django.conf import settings
from django.test import Client, TestCase, override_settings
from django.urls import reverse


def read_settings(expr, **env_changes):
    """Evaluate an expression against settings loaded in a fresh process with the given environment."""
    env = {**os.environ, "SECRET_KEY": "x" * 50, "DEBUG": "False", **env_changes}
    code = (
        "import os; os.environ['DJANGO_SETTINGS_MODULE']='config.settings'; "
        f"from django.conf import settings; print(repr({expr}))"
    )
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, cwd=settings.BASE_DIR, env=env)
    if result.returncode != 0:
        raise AssertionError(result.stderr)
    return eval(result.stdout.strip())


class ProductionSettingsTests(TestCase):
    def test_render_hostname_is_allowed_and_trusted_for_csrf(self):
        env = {"RENDER_EXTERNAL_HOSTNAME": "dila-dila.onrender.com", "ALLOWED_HOSTS": "", "CSRF_TRUSTED_ORIGINS": ""}
        self.assertIn("dila-dila.onrender.com", read_settings("settings.ALLOWED_HOSTS", **env))
        self.assertIn("https://dila-dila.onrender.com", read_settings("settings.CSRF_TRUSTED_ORIGINS", **env))

    def test_extra_hosts_and_origins_come_from_environment(self):
        env = {"ALLOWED_HOSTS": "a.example.com, b.example.com", "CSRF_TRUSTED_ORIGINS": "https://a.example.com"}
        self.assertEqual(read_settings("settings.ALLOWED_HOSTS", **env), ["a.example.com", "b.example.com"])
        self.assertEqual(read_settings("settings.CSRF_TRUSTED_ORIGINS", **env), ["https://a.example.com"])

    def test_use_https_turns_on_redirect_secure_cookies_and_hsts(self):
        self.assertTrue(read_settings("settings.SECURE_SSL_REDIRECT", USE_HTTPS="True"))
        self.assertTrue(read_settings("settings.SESSION_COOKIE_SECURE", USE_HTTPS="True"))
        self.assertTrue(read_settings("settings.CSRF_COOKIE_SECURE", USE_HTTPS="True"))
        self.assertGreaterEqual(read_settings("settings.SECURE_HSTS_SECONDS", USE_HTTPS="True"), 31536000)
        self.assertEqual(
            read_settings("settings.SECURE_PROXY_SSL_HEADER", USE_HTTPS="True"), ("HTTP_X_FORWARDED_PROTO", "https")
        )

    def test_https_settings_are_off_by_default_for_local_development(self):
        self.assertFalse(read_settings("getattr(settings, 'SECURE_SSL_REDIRECT', False)", USE_HTTPS="False"))
        self.assertFalse(read_settings("settings.SESSION_COOKIE_SECURE", USE_HTTPS="False", SECURE_COOKIES="False"))

    def test_debug_is_off_unless_env_says_true(self):
        self.assertFalse(read_settings("settings.DEBUG", DEBUG="False"))
        self.assertFalse(read_settings("settings.DEBUG", DEBUG=""))

    def test_whitenoise_and_static_root_are_configured(self):
        self.assertIn("whitenoise.middleware.WhiteNoiseMiddleware", settings.MIDDLEWARE)
        self.assertLess(
            settings.MIDDLEWARE.index("django.middleware.security.SecurityMiddleware"),
            settings.MIDDLEWARE.index("whitenoise.middleware.WhiteNoiseMiddleware"),
        )
        self.assertEqual(settings.STATIC_ROOT.name, "staticfiles")

    @override_settings(SECURE_SSL_REDIRECT=True, SECURE_PROXY_SSL_HEADER=("HTTP_X_FORWARDED_PROTO", "https"),
                       ALLOWED_HOSTS=["testserver"])
    def test_http_is_redirected_to_https_but_proxied_https_is_served(self):
        url = reverse("accounts:login")
        plain = Client().get(url)
        self.assertEqual(plain.status_code, 301)
        self.assertTrue(plain["Location"].startswith("https://"))
        proxied = Client().get(url, HTTP_X_FORWARDED_PROTO="https")
        self.assertEqual(proxied.status_code, 200)

    def test_gunicorn_wsgi_entry_point_loads(self):
        from config.wsgi import application
        self.assertTrue(callable(application))
