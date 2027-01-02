"""Adapt Datatracker's normal test settings to the owned PostgreSQL socket."""

from ietf.settings import DATABASES as reconstruction_databases
from ietf.settings_test import *  # noqa: F403,F401


if not DATATRACKER_DISPOSABLE_RECONSTRUCTION or reconstruction_databases["default"]["HOST"] != "/socket":  # noqa: F405
    raise RuntimeError("Editor regressions require the disposable reconstruction socket")

DATABASES = {
    "default": {
        **reconstruction_databases["default"],
        "TEST": {"NAME": "test_reconstruction_editor"},
    },
}
ALLOWED_HOSTS = ["testserver", "127.0.0.1"]
CACHES = {
    **CACHES,  # noqa: F405
    "agenda": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "LOCATION": "reconstruction-test-agenda"},
}
