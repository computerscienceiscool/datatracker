"""Explicit local-only settings for the main Datatracker's editor helper.

The normal settings module retains its existing fail-closed integration.
Use this module only with the loopback-published local editor on port 3000.
"""
from pathlib import Path

from ietf.settings import *  # noqa: F403,F401

GRID_EDITOR_BASE_URL = "http://127.0.0.1:3000"
GRID_EDITOR_AUTHORIZATION_MODE = "material-managers"
GRID_EDITOR_BOOTSTRAP_SECRET_REFERENCE = "local-main-editor"
GRID_EDITOR_BOOTSTRAP_SECRET_RESOLVER = "ietf.local_editor_settings.resolve_bootstrap"

# Serve integration JavaScript from its existing source when the development
# static build predates it; retain built assets as the first lookup locations.
STATICFILES_DIRS = (*STATICFILES_DIRS, ("ietf", str(Path(__file__).resolve().parent / "static")))


def resolve_bootstrap(reference):
    if reference != "local-main-editor":
        return None
    credential = Path(__file__).resolve().parents[1] / ".local-grid-editor" / "bootstrap-token"
    try:
        return credential.read_text().strip()
    except OSError:
        return None
