"""Guarded settings for the disposable navigation regression proof."""
import os

if os.environ.get("T122_NAVIGATION_CONFIRM") != "1":
    raise RuntimeError("Explicit disposable navigation proof required")

from ietf.settings import *  # noqa: F403,F401
from ietf.settings_test import *  # noqa: F403,F401

SERVER_MODE = "test"
ALLOWED_HOSTS = ["testserver", "localhost", "127.0.0.1", "vesta.example"]
IDTRACKER_BASE_URL = "http://testserver"
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
BLOBDB_REPLICATION = {"ENABLED": False}
MEETING_MATERIALS_SERVE_LOCALLY = True
CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
STATIC_URL = "/static/"
DJANGO_VITE = {"default": {"dev_mode": False, "manifest_path": "/workspace/ietf/static/dist-neue/manifest.json"}}
