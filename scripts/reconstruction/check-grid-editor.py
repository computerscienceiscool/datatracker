"""Exercise the native Datatracker lifecycle views with a real disposable editor."""

import hashlib
import json
import os
from urllib.parse import parse_qs, urlsplit

import requests
from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import Client, override_settings
from django.urls import reverse

from ietf.doc.models import Document
from ietf.group.models import Role
from ietf.meeting.models import GridEditorMinutesMapping
from ietf.person.models import Email, Person
from ietf.settings_local import resolve_reconstruction_editor_credential


EDITOR_ORIGIN = "http://127.0.0.1:3000"
EXPECTED_MD = "86a9020e0f54d21ac6d20fb1f391c82ec401247697a11549d89656d219fef21b"
USERNAME = "zz-reconstruction-editor-manager@example.test"


def require_status(response, expected, operation):
    if response.status_code != expected:
        raise AssertionError(f"{operation}: expected HTTP {expected}, received {response.status_code}")


def run(phase):
    assert settings.DATATRACKER_DISPOSABLE_RECONSTRUCTION
    assert settings.SERVER_MODE == "test"
    minutes = Document.objects.get(name="minutes-mcp-503-cswg-workshop-status-202612032300")
    user_model = get_user_model()

    def route(action, **kwargs):
        return reverse(f"ietf.meeting.grid_editor_views.{action}", kwargs={"minutes_id": minutes.pk, **kwargs})

    client = Client()
    if phase == "initial":
        anonymous = Client()
        require_status(anonymous.get(route("collaborative_minutes")), 302, "Anonymous workspace")
        ordinary = user_model.objects.create_user("zz-reconstruction-editor-participant@example.test")
        outsider = Client()
        outsider.force_login(ordinary)
        require_status(outsider.post(route("import_minutes")), 403, "Unauthorized import")
        manager = user_model.objects.create_user(USERNAME)
        person = Person.objects.create(name="Fictional Reconstruction Manager", user=manager)
        email = Email.objects.create(address=USERNAME, person=person, active=True, origin="test")
        Role.objects.create(group=minutes.group, name_id="delegate", person=person, email=email)
        client.force_login(manager)
        workspace = client.get(route("collaborative_minutes"))
        require_status(workspace, 200, "Manager workspace")
        first = client.post(route("import_minutes"))
        retry = client.post(route("import_minutes"))
        require_status(first, 201, "Native import")
        require_status(retry, 200, "Repeat import")
        assert first.json() == retry.json()
        mapping = GridEditorMinutesMapping.objects.get(meeting_minutes=minutes)
        require_status(outsider.get(route("open_minutes")), 403, "Unauthorized open")
        require_status(outsider.post(route("freeze_review_snapshot")), 403, "Unauthorized freeze")
        require_status(outsider.get(route("list_review_snapshots")), 403, "Unauthorized list")
        opened = client.get(route("open_minutes"), {"view": "embed"})
        require_status(opened, 302, "Safe handoff")
        location = urlsplit(opened["Location"])
        assert f"{location.scheme}://{location.netloc}" == EDITOR_ORIGIN and location.path == "/embed"
        query = parse_qs(location.query)
        assert "access_token" not in query and query.get("doc") == [mapping.grid_editor_document_id]
        bootstrap = resolve_reconstruction_editor_credential("disposable-editor-proof")
        assert bootstrap and bootstrap not in opened["Location"] and bootstrap.encode() not in workspace.content
        handoff = {"handoff": query["handoff"][0], "participant_id": query["participant_id"][0]}
        exchange = f"{EDITOR_ORIGIN}/api/local/documents/{mapping.grid_editor_document_id}/browser-handoff"
        consumed = requests.post(exchange, json=handoff, timeout=10)
        require_status(consumed, 200, "Handoff exchange")
        assert bootstrap.encode() not in consumed.content and consumed.json()["document_id"] == mapping.grid_editor_document_id
        assert requests.post(exchange, json=handoff, timeout=10).status_code >= 400
        frozen = client.post(route("freeze_review_snapshot"), {"label": "Disposable reviewed minutes"})
        require_status(frozen, 201, "Review snapshot")
        snapshot = frozen.json()["snapshot_id"]
        require_status(outsider.get(route("export_review_snapshot", snapshot_id=snapshot)), 403, "Unauthorized export")
    elif phase == "restart":
        client.force_login(user_model.objects.get(username=USERNAME))
        snapshot = GridEditorMinutesMapping.objects.get(meeting_minutes=minutes).current_review_snapshot_id
        assert snapshot
    else:
        raise ValueError("Unknown editor proof phase")
    listing = client.get(route("list_review_snapshots"))
    require_status(listing, 200, "Review list")
    assert snapshot in listing.content.decode()
    exported = client.get(route("export_review_snapshot", snapshot_id=snapshot))
    require_status(exported, 200, "Reviewed Markdown export")
    digest = hashlib.sha256(exported.content).hexdigest()
    assert digest == EXPECTED_MD, "Reviewed Markdown export differs from the input minutes"
    print(json.dumps({"phase": phase, "reviewed_export_bytes": len(exported.content),
                      "reviewed_export_sha256": digest, "selected_snapshot_persisted": True}))


with override_settings(ALLOWED_HOSTS=["testserver"],
                       GRID_EDITOR_BASE_URL=EDITOR_ORIGIN,
                       GRID_EDITOR_AUTHORIZATION_MODE="material-managers",
                       GRID_EDITOR_BOOTSTRAP_SECRET_REFERENCE="disposable-editor-proof",
                       GRID_EDITOR_BOOTSTRAP_SECRET_RESOLVER="ietf.settings_local.resolve_reconstruction_editor_credential"):
    run(os.environ["DT_EDITOR_PROOF_PHASE"])
