"""Developer profile for a disposable Datatracker checkout."""

import os as _os
from pathlib import Path as _Path
from urllib.parse import urlsplit as _urlsplit


def _required(key):
    value = _os.environ.get(key)
    if not value or not value.strip():
        raise RuntimeError(f"Set {key} for this disposable runtime")
    return value


SECRET_KEY = _required("DT_FIXTURE_DJANGO_SECRET")
SERVER_MODE = "test"
DEBUG = True
DATATRACKER_DISPOSABLE_RECONSTRUCTION = True
IDTRACKER_BASE_URL = _required("DT_ORIGIN")
_origin = _urlsplit(IDTRACKER_BASE_URL)
if (_origin.scheme != "http" or _origin.hostname != "127.0.0.1"
        or _origin.netloc != f"127.0.0.1:{_origin.port}"
        or not _origin.port or _origin.path or _origin.query or _origin.fragment):
    raise RuntimeError("DT_ORIGIN must be an explicit HTTP 127.0.0.1 origin and port")
ALLOWED_HOSTS = ["127.0.0.1"]
PDFIZER_URL_PREFIX = IDTRACKER_BASE_URL + "/doc/pdf"
DATATRACKER_SITE_NAME = _required("DT_SITE_NAME")

_root = _Path(_required("DT_DATA_ROOT"))
_socket = _Path(_required("DT_DB_SOCKET"))
if not _root.is_absolute() or _root.resolve() == _Path("/") or not _socket.is_absolute():
    raise RuntimeError("Use an absolute disposable assets root and PostgreSQL socket directory")
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "HOST": str(_socket),
        "PORT": str(int(_required("DT_DB_PORT"))),
        "NAME": _required("DT_DB_NAME"),
        "USER": _required("DT_DB_USER"),
        "PASSWORD": _os.environ.get("DT_DB_PASSWORD", ""),
        "OPTIONS": {"options": "-c statement_timeout=15000 -c lock_timeout=5000 -c timezone=UTC",
                    "connect_timeout": 5},
    },
}
BLOBDB_DATABASE = "default"
DATABASE_ROUTERS = []
if _blob_name := _os.environ.get("DT_BLOB_DB_NAME"):
    if _blob_name == DATABASES["default"]["NAME"]:
        raise RuntimeError("DT_BLOB_DB_NAME must name a separate disposable database")
    DATABASES["blobdb"] = {**DATABASES["default"], "NAME": _blob_name}
    BLOBDB_DATABASE = "blobdb"
    DATABASE_ROUTERS = ["ietf.blobdb.routers.BlobdbStorageRouter"]
BLOBDB_REPLICATION = {"ENABLED": False}
TEST_CODE_COVERAGE_CHECKER = None
CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
ADMINS = []
TIME_ZONE = "UTC"
GRID_EDITOR_BASE_URL = None


def resolve_reconstruction_editor_credential(reference):
    if reference == "disposable-editor-proof":
        return _Path("/input/editor-token").read_text().strip()
    return None


CELERY_BROKER_URL = "memory://"
CELERY_RESULT_BACKEND = "cache+memory://"
CELERY_TASK_ALWAYS_EAGER = False

IDSUBMIT_IDNITS_BINARY = "/usr/local/bin/idnits"
IDSUBMIT_IDNITS3_BINARY = "/usr/local/bin/idnits3"
IDSUBMIT_STAGING_PATH = str(_root / "www6s/staging") + "/"
AGENDA_PATH = str(_root / "www6s/proceedings") + "/"
MEDIA_ROOT = str(_root / "media") + "/"
PHOTOS_DIRNAME = "photo"
PHOTOS_DIR = MEDIA_ROOT + PHOTOS_DIRNAME
INTERNET_DRAFT_PATH = str(_root / "ietf-ftp/internet-drafts") + "/"
IDSUBMIT_REPOSITORY_PATH = INTERNET_DRAFT_PATH
INTERNET_DRAFT_ARCHIVE_DIR = str(_root / "collection/draft-archive")
SUBMIT_YANG_CATALOG_MODEL_DIR = str(_root / "ietf-ftp/yang/catalogmod") + "/"
SUBMIT_YANG_DRAFT_MODEL_DIR = str(_root / "ietf-ftp/yang/draftmod") + "/"
SUBMIT_YANG_IANA_MODEL_DIR = str(_root / "ietf-ftp/yang/ianamod") + "/"
SUBMIT_YANG_RFC_MODEL_DIR = str(_root / "ietf-ftp/yang/rfcmod") + "/"
STATIC_ROOT = str(_root / "collected-static")
STATIC_URL = "/static/"

DATATRACKER_REGISTRATION_URL = ""
DATATRACKER_STATUS_URL = ""
DATATRACKER_MAILING_LIST_URL = ""
DATATRACKER_SUPPORT_URL = ""
DATATRACKER_PRIVACY_URL = ""
DATATRACKER_RELEASE_NOTES_URL = ""
CHAT_URL_PATTERN = ""
CHAT_ARCHIVE_URL_PATTERN = ""
