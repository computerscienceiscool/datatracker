"""Opt-in configuration for the disposable T158 browser walkthrough only."""
import os
from pathlib import Path

if os.environ.get("T158_BROWSER_CONFIRM_ISOLATED") != "1":
    raise RuntimeError("This configuration is only for the disposable T158 browser runner")

# Base attributes must exist before settings_test starts its coverage manager.
from ietf.settings import *  # noqa: F403
from ietf.settings_test import *  # noqa: F403

DEBUG = True  # Serve static assets in this isolated test process.
SERVER_MODE = "test"
_browser_host = os.environ.get("T158_BROWSER_HOST", "127.0.0.1")
_browser_port = int(os.environ.get("T158_BROWSER_PORT", "18081"))
ALLOWED_HOSTS = ["localhost", "127.0.0.1", _browser_host]
IDTRACKER_BASE_URL = f"http://{_browser_host}:{_browser_port}"
STATIC_URL = "/static/"
_assets = Path(os.environ.get("T158_ASSET_ROOT", Path(__file__).parent / "static"))
STATICFILES_DIRS = [str(_assets / "dist-neue"), str(_assets / "dist")]
if os.environ.get("T158_BROWSER_ASSET_OVERLAY"):
    STATICFILES_DIRS.insert(0, os.environ["T158_BROWSER_ASSET_OVERLAY"])
DJANGO_VITE = {"default": {"dev_mode": False, "manifest_path": str(_assets / "dist-neue" / "manifest.json")}}
CSRF_COOKIE_SECURE = False
SESSION_COOKIE_SECURE = False
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
CELERY_TASK_ALWAYS_EAGER = True
BLOBDB_REPLICATION = {"ENABLED": False}
CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
