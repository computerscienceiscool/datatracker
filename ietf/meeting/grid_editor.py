"""Server-side adapter for the Grid Editor document lifecycle API.

This module deliberately keeps the Grid Editor bootstrap credential in the
Datatracker process.  Callers receive document and snapshot identifiers only;
they never receive a lifecycle capability or the bootstrap credential.
"""

from dataclasses import dataclass
from urllib.parse import urljoin, urlsplit

import requests

from django.conf import settings
from django.utils.module_loading import import_string


class GridEditorError(Exception):
    """A safe-to-display failure from the Grid Editor integration."""

    def __init__(self, message, *, http_status=None):
        super().__init__(message)
        self.http_status = http_status


class GridEditorConfigurationError(GridEditorError):
    pass


class GridEditorConflictError(GridEditorError):
    pass


class GridEditorRemoteError(GridEditorError):
    pass


@dataclass(frozen=True)
class GridEditorDocument:
    document_id: str
    editor_url: str
    http_status: int
    capability_expires_at: str


@dataclass(frozen=True)
class GridEditorSnapshot:
    snapshot_id: str
    snapshot_url: str
    http_status: int
    capability_expires_at: str


@dataclass(frozen=True)
class GridEditorBrowserHandoff:
    handoff_url: str
    expires_at: str
    http_status: int


def _setting(name, default=None):
    return getattr(settings, name, default)


def grid_editor_origin(url):
    """Return the browser's HTTP(S) origin for an editor URL."""
    parsed = urlsplit(url)
    if parsed.scheme not in ("https", "http") or not parsed.hostname or parsed.username is not None:
        raise ValueError("Grid Editor URL must have an HTTP(S) origin.")
    hostname = parsed.hostname
    if ":" in hostname:
        hostname = f"[{hostname}]"
    port = parsed.port
    if port is not None and port != (443 if parsed.scheme == "https" else 80):
        hostname = f"{hostname}:{port}"
    return f"{parsed.scheme}://{hostname}"


def validate_embed_handoff_url(handoff_url, base_url):
    # Intent: Deliver embedded launches only to the configured editor's
    # compact view. The Datatracker page trusts that same origin for renewal.
    # Source: DI-bonub; DI-mukuf.
    try:
        valid = (
            grid_editor_origin(handoff_url) == grid_editor_origin(base_url)
            and urlsplit(handoff_url).path == "/embed"
            and not urlsplit(handoff_url).fragment
        )
    except (ValueError, TypeError) as exc:
        raise GridEditorRemoteError("Grid Editor returned an invalid embedded handoff URL.") from exc
    if not valid:
        raise GridEditorRemoteError("Grid Editor returned an invalid embedded handoff URL.")


def _bootstrap_credential():
    """Resolve, but never log or return, the configured bootstrap credential."""
    reference = _setting("GRID_EDITOR_BOOTSTRAP_SECRET_REFERENCE")
    resolver_path = _setting("GRID_EDITOR_BOOTSTRAP_SECRET_RESOLVER")
    if not reference or not resolver_path:
        raise GridEditorConfigurationError("Grid Editor secret-manager configuration is missing.")
    resolver = import_string(resolver_path)
    credential = resolver(reference)
    if not isinstance(credential, str) or not credential:
        raise GridEditorConfigurationError("Grid Editor secret-manager lookup did not return a credential.")
    return credential


class GridEditorClient:
    """Minimal server-only client for Grid Editor's documented lifecycle API."""

    def __init__(self, base_url, bootstrap_credential, timeout):
        self.base_url = base_url.rstrip("/") + "/"
        self.bootstrap_credential = bootstrap_credential
        self.timeout = timeout

    def _url(self, path):
        return urljoin(self.base_url, path.lstrip("/"))

    def _request(self, method, path, *, headers=None, json=None, params=None):
        try:
            response = requests.request(
                method,
                self._url(path),
                headers=headers,
                json=json,
                params=params,
                timeout=self.timeout,
            )
        except requests.RequestException as exc:
            raise GridEditorRemoteError("Grid Editor could not be reached.") from exc
        return response

    @staticmethod
    def _json(response):
        try:
            return response.json()
        except ValueError as exc:
            raise GridEditorRemoteError("Grid Editor returned an invalid response.") from exc

    def _lifecycle_headers(self, participant_id, capability):
        session_response = self._request(
            "POST",
            "/api/document-lifecycle/session",
            headers={"X-Grid-Access-Token": self.bootstrap_credential},
            json={"participant_id": participant_id},
        )
        if session_response.status_code != 200:
            raise GridEditorRemoteError(
                "Grid Editor rejected the lifecycle session request.",
                http_status=session_response.status_code,
            )
        session = self._json(session_response)
        try:
            token = session["capabilities"][capability]
            expires_at = session["expires_at"]
        except (KeyError, TypeError) as exc:
            raise GridEditorRemoteError("Grid Editor returned an incomplete lifecycle session.") from exc
        return ({
            "Authorization": f"Bearer {token}",
            "X-Grid-Participant-ID": participant_id,
        }, expires_at)

    def create_document(self, *, participant_id, title, content, content_format, idempotency_key):
        headers, expires_at = self._lifecycle_headers(participant_id, "document_create")
        headers["Idempotency-Key"] = idempotency_key
        response = self._request(
            "POST",
            "/api/documents",
            headers=headers,
            json={
                "title": title,
                "format": content_format,
                "content": content,
                "description": "Imported Datatracker meeting minutes",
                "tags": ["minutes", "datatracker"],
                "collections": [],
            },
        )
        if response.status_code == 409:
            raise GridEditorConflictError("Grid Editor reported an import-key conflict.", http_status=409)
        if response.status_code not in (200, 201):
            raise GridEditorRemoteError(
                "Grid Editor rejected the minutes import.",
                http_status=response.status_code,
            )
        payload = self._json(response)
        try:
            return GridEditorDocument(
                payload["document_id"],
                payload["editor_url"],
                response.status_code,
                expires_at,
            )
        except (KeyError, TypeError) as exc:
            raise GridEditorRemoteError("Grid Editor returned an incomplete document record.") from exc

    def create_snapshot(self, *, participant_id, document_id, label):
        headers, expires_at = self._lifecycle_headers(participant_id, "snapshot")
        response = self._request(
            "POST",
            f"/api/documents/{document_id}/snapshots",
            headers=headers,
            json={"label": label},
        )
        if response.status_code != 201:
            raise GridEditorRemoteError(
                "Grid Editor rejected the review snapshot request.",
                http_status=response.status_code,
            )
        payload = self._json(response)
        try:
            return GridEditorSnapshot(
                payload["snapshot"]["snapshot_id"],
                payload["snapshot_url"],
                response.status_code,
                expires_at,
            )
        except (KeyError, TypeError) as exc:
            raise GridEditorRemoteError("Grid Editor returned an incomplete review snapshot.") from exc

    def create_browser_handoff(
        self, *, participant_id, document_id, expires_in_seconds, view="", display_name=""
    ):
        """Create the documented one-time browser handoff server-to-server.

        The bootstrap credential is accepted by this endpoint only in the
        request header.  Its returned URL contains Grid Editor's one-time
        opaque handoff value, never the bootstrap credential.
        """
        payload = {
            "document_id": document_id,
            "participant_id": participant_id,
            "expires_in_seconds": expires_in_seconds,
        }
        if view:
            if view != "embed":
                raise GridEditorConfigurationError("Unsupported Grid Editor browser view.")
            payload["view"] = view
            if display_name:
                # Intent: Show the authenticated host's name in presence
                # without adding it to the launch URL. Source: DI-lifir.
                payload["display_name"] = display_name
        response = self._request(
            "POST",
            "/api/browser-handoffs",
            headers={"X-Grid-Access-Token": self.bootstrap_credential},
            json=payload,
        )
        if response.status_code != 201:
            raise GridEditorRemoteError(
                "Grid Editor rejected the browser handoff request.",
                http_status=response.status_code,
            )
        payload = self._json(response)
        try:
            returned_document_id = payload["document_id"]
            returned_participant_id = payload["participant_id"]
            handoff_url = payload["handoff_url"]
            expires_at = payload["expires_at"]
        except (KeyError, TypeError) as exc:
            raise GridEditorRemoteError("Grid Editor returned an incomplete browser handoff.") from exc
        if returned_document_id != document_id or returned_participant_id != participant_id:
            raise GridEditorRemoteError("Grid Editor returned a browser handoff for a different subject.")
        if not isinstance(handoff_url, str) or not handoff_url:
            raise GridEditorRemoteError("Grid Editor returned an invalid browser handoff URL.")
        if view == "embed":
            validate_embed_handoff_url(handoff_url, self.base_url)
        return GridEditorBrowserHandoff(handoff_url, expires_at, response.status_code)

    def export_snapshot(self, *, participant_id, snapshot_id, export_format):
        headers, expires_at = self._lifecycle_headers(participant_id, "document_read")
        response = self._request(
            "GET",
            f"/api/snapshots/{snapshot_id}/export",
            headers=headers,
            params={"format": export_format},
        )
        if response.status_code != 200:
            raise GridEditorRemoteError(
                "Grid Editor could not export that review snapshot.",
                http_status=response.status_code,
            )
        return (
            response.content,
            response.headers.get("Content-Type", "text/plain; charset=utf-8"),
            response.status_code,
            expires_at,
        )


def get_grid_editor_client():
    base_url = _setting("GRID_EDITOR_BASE_URL")
    if not base_url:
        raise GridEditorConfigurationError("Grid Editor base URL is not configured.")
    return GridEditorClient(
        base_url=base_url,
        bootstrap_credential=_bootstrap_credential(),
        timeout=_setting("GRID_EDITOR_REQUEST_TIMEOUT", 10),
    )


def participant_id_for(user):
    if not getattr(user, "is_authenticated", False):
        raise GridEditorConfigurationError("An authenticated Datatracker user is required.")
    return f"datatracker-{user.pk}"


def datatracker_browser_handoff(*, user, document_id, view=""):
    """Configured Datatracker provider for Grid Editor's DI-sokor handoff."""
    expiry = _setting("GRID_EDITOR_BROWSER_HANDOFF_EXPIRY_SECONDS", 120)
    if not isinstance(expiry, int) or not 1 <= expiry <= 300:
        raise GridEditorConfigurationError("Grid Editor browser handoff expiry must be 1 through 300 seconds.")
    participant_id = participant_id_for(user)
    display_name = getattr(getattr(user, "person", None), "name", "") if view == "embed" else ""
    handoff = get_grid_editor_client().create_browser_handoff(
        participant_id=participant_id,
        document_id=document_id,
        expires_in_seconds=expiry,
        view=view,
        display_name=display_name,
    )
    return handoff.handoff_url
