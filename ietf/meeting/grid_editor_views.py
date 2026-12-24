"""Datatracker-owned actions for collaborative meeting minutes.

The views below authorize in Datatracker before making any Grid Editor request.
They intentionally never pass a Grid Editor capability or bootstrap credential
to a browser response.
"""

import os
import uuid
from urllib.parse import parse_qs, urlsplit

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import HttpResponse, HttpResponseBadRequest, HttpResponseForbidden, HttpResponseRedirect, JsonResponse
from django.shortcuts import get_object_or_404, render
from django.utils import timezone
from django.utils.cache import patch_cache_control
from django.utils.dateparse import parse_datetime
from django.utils.module_loading import import_string
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST

from ietf.doc.models import Document
from ietf.ietfauth.utils import has_role
from ietf.group.utils import can_manage_materials
from ietf.meeting.grid_editor import (
    GridEditorConfigurationError,
    GridEditorConflictError,
    GridEditorError,
    GridEditorRemoteError,
    get_grid_editor_client,
    grid_editor_origin,
    participant_id_for,
    validate_embed_handoff_url,
)
from ietf.meeting.models import (
    GridEditorMinutesImport,
    GridEditorLifecycleAudit,
    GridEditorMinutesMapping,
    GridEditorReviewSnapshot,
)
from ietf.meeting.utils import material_content
from ietf.person.models import Person


MAX_GRID_EDITOR_IMPORT_BYTES = 512 * 1024


def _roles_for(action):
    configuration = getattr(settings, "GRID_EDITOR_AUTHORIZED_ROLES", {})
    if not isinstance(configuration, dict):
        return ()
    roles = configuration.get(action, ())
    return tuple(roles) if isinstance(roles, (list, tuple, set)) else ()


def _is_authorized(user, roles, minutes):
    # Intent: Use the same ownership for collaborative access and source
    # selection, including minutes shared by sessions. Source: DI-vogun.
    presentations = minutes.presentations.all()
    if minutes.group_id is None or not presentations:
        return False
    meeting_id = presentations[0].session.meeting_id
    if any(
        presentation.session.group_id != minutes.group_id
        or presentation.session.meeting_id != meeting_id
        for presentation in presentations
    ):
        return False
    mode = getattr(settings, "GRID_EDITOR_AUTHORIZATION_MODE", "roles")
    if mode == "material-managers":
        # Reuse the owning group's existing policy, including area delegates;
        # enabling the editor must not assign new roles or assume a WG type.
        return can_manage_materials(user, minutes.group)
    if mode != "roles":
        return False
    return (
        "Secretariat" in roles and has_role(user, "Secretariat")
    ) or has_role(user, roles, group_id=minutes.group_id)


def _forbidden_if_unauthorized(request, action, minutes_id):
    roles = _roles_for(action)
    mode = getattr(settings, "GRID_EDITOR_AUTHORIZATION_MODE", "roles")
    if mode == "material-managers" or (mode == "roles" and roles and has_role(request.user, roles)):
        minutes = _minutes_document(minutes_id)
        if _is_authorized(request.user, roles, minutes):
            return None, minutes
    return HttpResponseForbidden("You are not authorized to use collaborative minutes."), None


def _minutes_document(minutes_id):
    return get_object_or_404(
        Document.objects.prefetch_related("presentations__session__meeting"),
        pk=minutes_id,
        type_id="minutes",
    )


def _person_for(user):
    try:
        return user.person
    except Person.DoesNotExist:
        return None


def _mapping_payload(mapping):
    # Do not add Grid Editor lifecycle session data to this response.
    return {
        "meeting_minutes_id": mapping.meeting_minutes_id,
        "grid_editor_document_id": mapping.grid_editor_document_id,
        "editor_url": mapping.grid_editor_url,
        "current_review_snapshot_id": mapping.current_review_snapshot_id or None,
    }


def _browser_handoff_url(mapping, user, *, view=""):
    """Get a deployment-provided one-time browser handoff, if one exists.

    Returning the ordinary editor URL here would bypass the required
    actor/document-bound handoff and could tempt deployments to append the
    bootstrap credential to a browser URL.  The provider is deliberately an
    external, jointly deployed interface until that contract exists.
    """
    provider_path = getattr(settings, "GRID_EDITOR_BROWSER_HANDOFF_PROVIDER", None)
    if not provider_path:
        raise GridEditorConfigurationError("Grid Editor browser handoff is not configured.")
    provider = import_string(provider_path)
    if view == "embed":
        handoff_url = provider(user=user, document_id=mapping.grid_editor_document_id, view=view)
    else:
        handoff_url = provider(user=user, document_id=mapping.grid_editor_document_id)
    if not isinstance(handoff_url, str) or not handoff_url:
        raise GridEditorConfigurationError("Grid Editor browser handoff did not return a URL.")
    # Explicitly reject the legacy URL form that would put the long-lived
    # bootstrap credential in browser history and request diagnostics.
    if "access_token" in parse_qs(urlsplit(handoff_url).query):
        raise GridEditorConfigurationError("Grid Editor browser handoff returned an unsafe URL.")
    if view == "embed":
        validate_embed_handoff_url(handoff_url, settings.GRID_EDITOR_BASE_URL)
    return handoff_url


def collaboration_permissions(user, minutes):
    if not user.is_authenticated or not getattr(settings, "GRID_EDITOR_BASE_URL", None):
        return {}
    # Intent: UI visibility uses the same per-action ownership and role
    # checks as the endpoints. Source: DI-vogun; DI-mukuf.
    mode = getattr(settings, "GRID_EDITOR_AUTHORIZATION_MODE", "roles")
    if mode == "material-managers":
        allowed = _is_authorized(user, (), minutes)
        return dict.fromkeys(("import", "open", "list", "freeze", "export"), allowed)
    if mode != "roles":
        return {}
    return {
        action: bool(roles) and _is_authorized(user, roles, minutes)
        for action in ("import", "open", "list", "freeze", "export")
        if (roles := _roles_for(action))
    }


@login_required
@never_cache
@require_GET
def collaborative_minutes(request, minutes_id):
    minutes = _minutes_document(minutes_id)
    permissions = collaboration_permissions(request.user, minutes)
    if not any(permissions.values()):
        return HttpResponseForbidden("You are not authorized to use collaborative minutes.")
    try:
        editor_origin = grid_editor_origin(settings.GRID_EDITOR_BASE_URL)
    except (ValueError, TypeError):
        return _error_response(GridEditorConfigurationError("Grid Editor base URL is invalid."))

    mapping = GridEditorMinutesMapping.objects.filter(meeting_minutes=minutes).first()
    review_snapshots = ()
    if mapping and permissions.get("list"):
        review_snapshots = mapping.review_snapshots.all()
    elif mapping and permissions.get("export") and mapping.current_review_snapshot_id:
        review_snapshots = mapping.review_snapshots.filter(grid_editor_snapshot_id=mapping.current_review_snapshot_id)

    return render(request, "meeting/grid_editor_workspace.html", {
        "minutes": minutes,
        "session": minutes.presentations.all()[0].session,
        "permissions": permissions,
        "mapping": mapping,
        "review_snapshots": review_snapshots,
        "editor_origin": editor_origin,
    })


def _minutes_source(document):
    presentation = document.presentations.first()
    if presentation is None:
        raise ValueError("Minutes must be assigned to a session before import.")
    contents = material_content(document, presentation.session.meeting)
    if contents is None:
        raise ValueError("The minutes source file is unavailable.")
    if len(contents) > MAX_GRID_EDITOR_IMPORT_BYTES:
        raise ValueError("Minutes exceed Grid Editor's 512 KiB import limit.")
    try:
        text = contents.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError("Minutes must be UTF-8 text or Markdown.") from exc
    extension = os.path.splitext(document.uploaded_filename)[1].lower()
    if extension in (".md", ".markdown"):
        return text, "markdown"
    if extension in (".txt", ""):
        return text, "text"
    raise ValueError("Only text and Markdown meeting minutes can be imported.")


def _error_response(error):
    if isinstance(error, GridEditorConfigurationError):
        return JsonResponse({"detail": str(error)}, status=503)
    if isinstance(error, GridEditorConflictError):
        return JsonResponse({"detail": str(error)}, status=409)
    return JsonResponse({"detail": "Grid Editor is unavailable."}, status=502)


def _error_status(error):
    if error.http_status:
        return error.http_status
    if isinstance(error, GridEditorConfigurationError):
        return 503
    if isinstance(error, GridEditorConflictError):
        return 409
    return 502


def _audit(*, minutes, action, user, mapping=None, http_status=None,
           capability_expires_at=None, failure_category="", document_id="", snapshot_id=""):
    """Write sanitized lifecycle evidence without serializing remote payloads."""
    parsed_expiry = parse_datetime(capability_expires_at) if capability_expires_at else None
    GridEditorLifecycleAudit.objects.create(
        meeting_minutes=minutes,
        mapping=mapping,
        action=action,
        http_status=http_status,
        capability_expires_at=parsed_expiry,
        failure_category=failure_category,
        grid_editor_document_id=document_id,
        grid_editor_snapshot_id=snapshot_id,
        actor=_person_for(user),
    )


@login_required
@require_POST
def import_minutes(request, minutes_id):
    denied, minutes = _forbidden_if_unauthorized(request, "import", minutes_id)
    if denied:
        return denied
    try:
        content, content_format = _minutes_source(minutes)
    except ValueError as error:
        return HttpResponseBadRequest(str(error))

    with transaction.atomic():
        existing = GridEditorMinutesMapping.objects.select_for_update().filter(meeting_minutes=minutes).first()
        if existing:
            _audit(
                minutes=minutes,
                mapping=existing,
                action="import",
                user=request.user,
                http_status=200,
                document_id=existing.grid_editor_document_id,
            )
            return JsonResponse(_mapping_payload(existing), status=200)
        import_record, _ = GridEditorMinutesImport.objects.select_for_update().get_or_create(
            meeting_minutes=minutes,
            defaults={
                "request_key": f"datatracker-minutes-{minutes.pk}-{uuid.uuid4()}",
                "created_by": _person_for(request.user),
            },
        )
        import_record.attempt_count += 1
        import_record.state = GridEditorMinutesImport.PENDING
        import_record.last_error = ""
        import_record.save(update_fields=("attempt_count", "state", "last_error", "updated_at"))

    try:
        remote_document = get_grid_editor_client().create_document(
            participant_id=participant_id_for(request.user),
            title=minutes.title,
            content=content,
            content_format=content_format,
            idempotency_key=import_record.request_key,
        )
    except GridEditorError as error:
        GridEditorMinutesImport.objects.filter(pk=import_record.pk).update(
            state=GridEditorMinutesImport.FAILED,
            last_error=error.__class__.__name__,
        )
        _audit(
            minutes=minutes,
            action="import",
            user=request.user,
            http_status=_error_status(error),
            failure_category=error.__class__.__name__,
        )
        return _error_response(error)

    with transaction.atomic():
        mapping, created = GridEditorMinutesMapping.objects.get_or_create(
            meeting_minutes=minutes,
            defaults={
                "grid_editor_document_id": remote_document.document_id,
                "grid_editor_url": remote_document.editor_url,
                "import_request_key": import_record.request_key,
                "created_by": _person_for(request.user),
            },
        )
        GridEditorMinutesImport.objects.filter(pk=import_record.pk).update(
            state=GridEditorMinutesImport.COMPLETE,
            last_error="",
        )
    _audit(
        minutes=minutes,
        mapping=mapping,
        action="import",
        user=request.user,
        http_status=remote_document.http_status,
        capability_expires_at=remote_document.capability_expires_at,
        document_id=mapping.grid_editor_document_id,
    )
    return JsonResponse(_mapping_payload(mapping), status=201 if created else 200)


@login_required
@require_GET
def open_minutes(request, minutes_id):
    view = request.GET.get("view", "")
    if view not in ("", "embed"):
        return HttpResponseBadRequest("Unsupported Grid Editor browser view.")
    denied, minutes = _forbidden_if_unauthorized(request, "open", minutes_id)
    if denied:
        return denied
    mapping = get_object_or_404(
        GridEditorMinutesMapping,
        meeting_minutes=minutes,
    )
    try:
        handoff_url = _browser_handoff_url(mapping, request.user, view=view)
    except GridEditorError as error:
        _audit(
            minutes=mapping.meeting_minutes,
            mapping=mapping,
            action="open",
            user=request.user,
            http_status=_error_status(error),
            failure_category=error.__class__.__name__,
            document_id=mapping.grid_editor_document_id,
        )
        return _error_response(error)
    _audit(
        minutes=mapping.meeting_minutes,
        mapping=mapping,
        action="open",
        user=request.user,
        http_status=200,
        document_id=mapping.grid_editor_document_id,
    )
    response = HttpResponseRedirect(handoff_url)
    if view == "embed":
        patch_cache_control(response, no_store=True)
        response["Referrer-Policy"] = "no-referrer"
    return response


@login_required
@require_GET
def list_review_snapshots(request, minutes_id):
    denied, minutes = _forbidden_if_unauthorized(request, "list", minutes_id)
    if denied:
        return denied
    mapping = get_object_or_404(
        GridEditorMinutesMapping,
        meeting_minutes=minutes,
    )
    snapshots = [
        {
            "snapshot_id": snapshot.grid_editor_snapshot_id,
            "label": snapshot.label,
            "created_at": snapshot.created_at.isoformat(),
        }
        for snapshot in mapping.review_snapshots.all()
    ]
    _audit(
        minutes=mapping.meeting_minutes,
        mapping=mapping,
        action="list",
        user=request.user,
        http_status=200,
        document_id=mapping.grid_editor_document_id,
    )
    return JsonResponse({"snapshots": snapshots, "current_review_snapshot_id": mapping.current_review_snapshot_id or None})


@login_required
@require_POST
def freeze_review_snapshot(request, minutes_id):
    denied, minutes = _forbidden_if_unauthorized(request, "freeze", minutes_id)
    if denied:
        return denied
    mapping = get_object_or_404(
        GridEditorMinutesMapping,
        meeting_minutes=minutes,
    )
    label = request.POST.get("label", "Reviewed minutes")[:255]
    try:
        remote_snapshot = get_grid_editor_client().create_snapshot(
            participant_id=participant_id_for(request.user),
            document_id=mapping.grid_editor_document_id,
            label=label,
        )
    except GridEditorError as error:
        _audit(
            minutes=mapping.meeting_minutes,
            mapping=mapping,
            action="freeze",
            user=request.user,
            http_status=_error_status(error),
            failure_category=error.__class__.__name__,
            document_id=mapping.grid_editor_document_id,
        )
        return _error_response(error)
    snapshot, _ = GridEditorReviewSnapshot.objects.get_or_create(
        grid_editor_snapshot_id=remote_snapshot.snapshot_id,
        defaults={
            "mapping": mapping,
            "label": label,
            "grid_editor_url": remote_snapshot.snapshot_url,
            "created_by": _person_for(request.user),
        },
    )
    mapping.current_review_snapshot_id = snapshot.grid_editor_snapshot_id
    mapping.reviewed_by = _person_for(request.user)
    mapping.reviewed_at = timezone.now()
    mapping.save(update_fields=("current_review_snapshot_id", "reviewed_by", "reviewed_at", "updated_at"))
    _audit(
        minutes=mapping.meeting_minutes,
        mapping=mapping,
        action="freeze",
        user=request.user,
        http_status=remote_snapshot.http_status,
        capability_expires_at=remote_snapshot.capability_expires_at,
        document_id=mapping.grid_editor_document_id,
        snapshot_id=snapshot.grid_editor_snapshot_id,
    )
    return JsonResponse({"snapshot_id": snapshot.grid_editor_snapshot_id, "label": snapshot.label}, status=201)


@login_required
@require_GET
def export_review_snapshot(request, minutes_id, snapshot_id):
    denied, minutes = _forbidden_if_unauthorized(request, "export", minutes_id)
    if denied:
        return denied
    export_format = request.GET.get("format", "markdown")
    if export_format not in ("markdown", "text", "html"):
        return HttpResponseBadRequest("Unsupported export format.")
    mapping = get_object_or_404(
        GridEditorMinutesMapping,
        meeting_minutes=minutes,
    )
    snapshot = get_object_or_404(
        GridEditorReviewSnapshot,
        mapping=mapping,
        grid_editor_snapshot_id=snapshot_id,
    )
    try:
        contents, content_type, http_status, capability_expires_at = get_grid_editor_client().export_snapshot(
            participant_id=participant_id_for(request.user),
            snapshot_id=snapshot.grid_editor_snapshot_id,
            export_format=export_format,
        )
    except GridEditorError as error:
        _audit(
            minutes=mapping.meeting_minutes,
            mapping=mapping,
            action="export",
            user=request.user,
            http_status=_error_status(error),
            failure_category=error.__class__.__name__,
            document_id=mapping.grid_editor_document_id,
            snapshot_id=snapshot.grid_editor_snapshot_id,
        )
        return _error_response(error)
    _audit(
        minutes=mapping.meeting_minutes,
        mapping=mapping,
        action="export",
        user=request.user,
        http_status=http_status,
        capability_expires_at=capability_expires_at,
        document_id=mapping.grid_editor_document_id,
        snapshot_id=snapshot.grid_editor_snapshot_id,
    )
    response = HttpResponse(contents, content_type=content_type)
    suffix = {"markdown": "md", "text": "txt", "html": "html"}[export_format]
    response["Content-Disposition"] = (
        f'attachment; filename="reviewed-minutes-{snapshot.grid_editor_snapshot_id}.{suffix}"'
    )
    return response
