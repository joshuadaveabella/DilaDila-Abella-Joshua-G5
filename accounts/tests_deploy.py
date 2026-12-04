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


class MediaStorageSettingsTests(TestCase):
    ENV = {
        "SUPABASE_STORAGE_BUCKET": "dila-media",
        "SUPABASE_PROJECT_REF": "abcdefgh",
        "SUPABASE_S3_ACCESS_KEY": "key",
        "SUPABASE_S3_SECRET_KEY": "secret",
        "SUPABASE_S3_REGION": "ap-southeast-1",
    }

    def test_local_disk_is_used_when_no_bucket_is_configured(self):
        backend = read_settings("settings.STORAGES['default']['BACKEND']", SUPABASE_STORAGE_BUCKET="")
        self.assertEqual(backend, "django.core.files.storage.FileSystemStorage")

    def test_supabase_bucket_settings_select_s3_storage(self):
        storage = read_settings("settings.STORAGES['default']", **self.ENV)
        self.assertEqual(storage["BACKEND"], "storages.backends.s3.S3Storage")
        options = storage["OPTIONS"]
        self.assertEqual(options["bucket_name"], "dila-media")
        self.assertEqual(options["endpoint_url"], "https://abcdefgh.storage.supabase.co/storage/v1/s3")
        self.assertEqual(options["custom_domain"], "abcdefgh.supabase.co/storage/v1/object/public/dila-media")
        self.assertFalse(options["querystring_auth"])

    def test_missing_storage_credentials_stop_the_app_with_a_clear_message(self):
        env = {**self.ENV, "SUPABASE_S3_SECRET_KEY": ""}
        with self.assertRaises(AssertionError) as ctx:
            read_settings("settings.DEBUG", **env)
        self.assertIn("SUPABASE_S3_SECRET_KEY", str(ctx.exception))

    def test_uploaded_file_gets_a_public_supabase_url(self):
        from django.core.files.storage import storages as django_storages
        from django.test import override_settings as os_
        options = read_settings("settings.STORAGES['default']", **self.ENV)
        with os_(STORAGES={**settings.STORAGES, "default": options}):
            storage = django_storages.create_storage(options)
            self.assertEqual(
                storage.url("phrase_audio/abc.mp3"),
                "https://abcdefgh.supabase.co/storage/v1/object/public/dila-media/phrase_audio/abc.mp3",
            )
