"""Native state, preview and guarded upload for meeting minutes."""

import json
import logging
import os
import re
from datetime import timedelta
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile

import bleach
from django.conf import settings
from django.core import signing
from django.core.files.base import ContentFile
from django.core.files.storage import storages
from django.db import DatabaseError, connection, router, transaction
from django.db.models import Q
from django.db.models.functions import Length
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from ietf.blobdb.models import Blob, ResolvedMaterial
from ietf.doc.models import Document, NewRevisionDocEvent, StoredObject
from ietf.doc.storage import StoredObjectBlobdbStorage, StoredObjectFile
from ietf.ietfauth.utils import has_role
from ietf.meeting.forms import UploadMinutesForm
from ietf.meeting.models import Meeting, Schedule, Session, SessionPresentation, TimeSlot
from ietf.meeting.utils import (
    SaveMaterialsError,
    current_session_status,
    group_wide_material_name,
    material_document_name,
    material_upload_choices,
    normalize_html_material,
    resolve_uploaded_material,
    save_session_minutes_revision,
    session_is_inactive,
)
from ietf.utils.html import acceptable_attributes, acceptable_protocols, acceptable_tags
from ietf.utils.mime import get_mime_type


PREVIEW_HEADER = "Datatracker-Minutes-Preview"
PREVIEW_SALT = "datatracker.meeting.minutes-preview.v1"
TRANSITION_SALT = "datatracker.meeting.minutes-transition.v2"
TRANSITION_OPERATION = "txt_to_pdf"
SHARED_REVISION_SALT = "datatracker.meeting.minutes-shared-revision.v3"
SHARED_REVISION_OPERATION = "shared_pdf_revision"
SIGNING_SALTS = {1: PREVIEW_SALT, 2: TRANSITION_SALT, 3: SHARED_REVISION_SALT}
PREVIEW_SECONDS = 120
MAX_SOURCE_BYTES = 4 << 20
MAX_OUTPUT_BYTES = 16 << 20
CANONICAL_NAME = re.compile(r"minutes-[a-z0-9]+(?:-[a-z0-9]+)*")
MEDIA_TYPES = {
    ".pdf": "application/pdf", ".txt": "text/plain", ".md": "text/markdown",
    ".html": "text/html", ".htm": "text/html",
}
logger = logging.getLogger(__name__)


class Refusal(Exception):
    """An API refusal guaranteed to precede any change to minutes."""

    def __init__(self, code, status=409):
        super().__init__(code)
        self.status = status


def response(code, status=200, *, version=1, **fields):
    result = JsonResponse({"schema_version": version, "code": code, **fields}, status=status)
    result["Cache-Control"] = "no-store"
    return result


def lock_minutes_meeting(meeting_id):
    """Serialize native Minutes writers even when a canonical document is absent."""
    Meeting.objects.select_for_update(no_key=True).get(pk=meeting_id)


def lock_official_schedule(session):
    """Stabilize the existing official assignments read by the native Minutes saver."""
    meeting = session.meeting
    if meeting.schedule_id is None:
        return
    schedule = Schedule.objects.select_for_update(no_key=True).get(pk=meeting.schedule_id)
    meeting.schedule = schedule
    # The guarded caller already locks the session, which serializes new
    # assignments through their foreign key. Lock existing assignments and
    # their slots as well because deleting/moving/editing them need not touch it.
    slot_ids = list(session.timeslotassignments.filter(schedule_id__in=(schedule.pk, schedule.base_id))
                    .order_by("pk").select_for_update().values_list("timeslot_id", flat=True))
    list(TimeSlot.objects.filter(pk__in=slot_ids).order_by("pk")
         .select_for_update(no_key=True).values_list("pk", flat=True))


def schedule_fingerprint(session):
    assignment = session.official_timeslotassignment()
    slot = assignment.timeslot if assignment else None
    schedule = session.meeting.schedule
    status = current_session_status(session)
    return fingerprint_json({
        "schedule": schedule.pk if schedule else None,
        "base": schedule.base_id if schedule else None,
        "assignment": assignment.pk if assignment else None,
        "assignment_schedule": assignment.schedule_id if assignment else None,
        "slot": slot.pk if slot else None,
        "time": slot.time.isoformat() if slot else None,
        "location": slot.location_id if slot else None,
        "type": slot.type_id if slot else None,
        "duration": str(slot.duration) if slot else None,
        "status": status.slug if status else None,
    })


def permitted_session(request, session_id, num, *, locked=False):
    if not request.user.is_authenticated or getattr(request.user, "person", None) is None:
        raise Refusal("forbidden", 403)
    target = Session.objects.filter(pk=session_id, meeting__number=num)
    session = target.first()
    if session is None:
        raise Refusal("forbidden", 403)
    if locked:
        lock_minutes_meeting(session.meeting_id)
        session = target.select_for_update(of=("self",)).first()
        if session is None:
            raise Refusal("state_changed")
    if request.build_absolute_uri("/").rstrip("/") != settings.IDTRACKER_BASE_URL.rstrip("/"):
        raise Refusal("forbidden", 403)
    require_material_permission(session, request.user)
    return session


def require_material_permission(session, user):
    if (
        not session.can_manage_materials(user)
        or (session.is_material_submission_cutoff() and not has_role(user, "Secretariat"))
        or session_is_inactive(session)
    ):
        raise Refusal("forbidden", 403)


def validator_id():
    # Change the version when native validation or file normalization semantics change.
    policy = {
        "version": 1, "bleach": bleach.__version__,
        "tags": sorted(acceptable_tags), "attributes": acceptable_attributes,
        "protocols": sorted(acceptable_protocols),
        "extensions": settings.MEETING_VALID_UPLOAD_EXTENSIONS["minutes"],
        "mime_types": settings.MEETING_VALID_UPLOAD_MIME_TYPES["minutes"],
        "observed_mime": settings.MEETING_VALID_UPLOAD_MIME_FOR_OBSERVED_MIME,
        "mime_extensions": settings.MEETING_VALID_MIME_TYPE_EXTENSIONS,
        "octet_stream": settings.MEETING_APPLICATION_OCTET_STREAM_OVERRIDES,
        "max_upload": settings.DATATRACKER_MAX_UPLOAD_SIZE,
    }
    return "datatracker-minutes-v1:" + fingerprint_json(policy)


def fingerprint_json(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def fingerprint(content):
    return {"sha256": sha256(content).hexdigest(), "bytes": len(content)}


def representation(content, extension):
    media_type = MEDIA_TYPES[extension]
    if media_type.startswith("text/"):
        _, charset = get_mime_type(content)
        media_type = f"{media_type}; charset={charset}"
    return {"extension": extension, "media_type": media_type, **fingerprint(content)}


def minutes_state(session, actor_id, *, locked=False):
    state = {
        "kind": "ambiguous",
        "target": {
            "origin": settings.IDTRACKER_BASE_URL.rstrip("/"),
            "group_id": str(session.group_id), "group": session.group.acronym,
            "meeting_id": str(session.meeting_id), "meeting": session.meeting.number,
            "session_id": str(session.pk),
        },
        "actor_id": str(actor_id), "validator_id": validator_id(),
        "canonical_name": "", "document": None, "links": [],
    }
    if not session.official_timeslotassignment():
        return state
    state["canonical_name"], _ = material_document_name(
        session, "minutes", group_wide_material_name(session, ())
    )
    associated = list(session.presentations.filter(document__type_id="minutes")
                      .values_list("document_id", flat=True)[:2])
    if not associated:
        state["kind"] = (
            "name_collision" if Document.objects.filter(name=state["canonical_name"]).exists() else "absent"
        )
        return state
    if len(associated) != 1:
        return state
    docs = Document.objects
    links = SessionPresentation.objects
    if locked:
        docs = docs.select_for_update()
        links = links.select_for_update(of=("self",))
    doc = docs.get(pk=associated[0])
    state["canonical_name"] = doc.name
    if doc.states.filter(type_id="minutes", slug="deleted").exists():
        state["kind"] = "deleted"
        return state
    if not CANONICAL_NAME.fullmatch(doc.name) or not re.fullmatch(r"[0-9]{2,6}", doc.rev):
        return state
    presentations = list(links.filter(document=doc).select_related("session").order_by("pk")[:101])
    if (
        not presentations or len(presentations) > 100
        or any(link.rev != doc.rev for link in presentations)
        or not any(link.session_id == session.pk for link in presentations)
    ):
        return state
    manual_link = doc.proceedingsmaterial_set.exists()
    if manual_link or any(link.session.meeting_id != session.meeting_id for link in presentations):
        return state
    event = NewRevisionDocEvent.objects.filter(doc=doc, type="new_revision", rev=doc.rev).order_by("-pk").first()
    extension = Path(doc.uploaded_filename).suffix
    if event is None or event.by_id is None or extension not in MEDIA_TYPES:
        return state
    filename = f"{doc.name}-{doc.rev}{extension}"
    if doc.uploaded_filename != filename:
        return state
    try:
        with (Path(session.meeting.get_materials_path()) / "minutes" / filename).open("rb") as material:
            content = material.read(MAX_OUTPUT_BYTES + 1)
    except FileNotFoundError:
        return state
    if len(content) > MAX_OUTPUT_BYTES:
        return state
    state.update({
        "kind": "current",
        "document": {
            "id": str(doc.pk), "owner_group_id": str(doc.group_id), "name": doc.name,
            "revision": doc.rev, "revision_event_id": str(event.pk), "revision_actor_id": str(event.by_id),
            "download_route": f"/meeting/{session.meeting.number}/materials/{filename}",
            "output": representation(content, extension),
        },
        "links": [{
            "id": str(link.pk), "session_id": str(link.session_id),
            "owner_group_id": str(link.session.group_id), "revision": link.rev,
        } for link in presentations],
    })
    return state


def locked_shared_minutes_sessions(session, state, user):
    """Lock and check every association in the complete, unfiltered review state."""
    document = state["document"]
    links = state["links"]
    if (
        document is None or len(links) < 2 or document["owner_group_id"] != str(session.group_id)
        or any(link["owner_group_id"] != document["owner_group_id"] for link in links)
    ):
        raise Refusal("unsupported_scope")
    sessions = {
        str(peer.pk): peer for peer in Session.objects.not_deleted().filter(
            pk__in=[link["session_id"] for link in links], meeting_id=session.meeting_id,
            group_id=session.group_id,
        ).order_by("pk").select_for_update()
    }
    if len(sessions) != len(links):
        raise Refusal("unsupported_scope")
    for peer in sessions.values():
        peer.meeting = session.meeting
        require_material_permission(peer, user)
        lock_official_schedule(peer)
        status = current_session_status(peer)
        if (
            status is None or status.slug != "sched" or not peer.official_timeslotassignment()
            or peer.presentations.filter(document__type_id="minutes").count() != 1
        ):
            raise Refusal("unsupported_scope")
    return sessions


def shared_revision_scope(session, state, user):
    sessions = locked_shared_minutes_sessions(session, state, user)
    return fingerprint_json({ident: schedule_fingerprint(peer) for ident, peer in sessions.items()})


def revision_effects(session, state, extension, *, version):
    current = state["document"]
    status = current_session_status(session)
    shared = version == 3
    if (
        current is None or current["owner_group_id"] != str(session.group_id)
        or (not shared and len(state["links"]) != 1)
        or current["output"]["extension"] != (".pdf" if shared else ".txt") or extension != ".pdf"
        or status is None or status.slug != "sched"
        or len(current["revision"]) != 2 or current["revision"] == "99"
    ):
        raise Refusal("unsupported_scope")
    document = Document.objects.get(pk=current["id"])
    current_route = f"/meeting/{session.meeting.number}/materials/{document.name}"
    if (
        document.external_url or document.get_versionless_browser_href() != current_route
        or not document.states.filter(type_id="minutes", slug="active").exists()
    ):
        raise Refusal("unsupported_scope")
    revision = f'{int(current["revision"]) + 1:02d}'
    stem = f"{document.name}-{revision}"
    directory = Path(session.meeting.get_materials_path()) / "minutes"
    destination = directory / stem
    names = Q(name=stem) | Q(name__startswith=f"{stem}.")
    blob_enabled = settings.ENABLE_BLOBSTORAGE
    if (
        os.path.lexists(destination) or any(directory.glob(f"{stem}.*"))
        or document.history_set.filter(rev=revision).exists()
        or NewRevisionDocEvent.objects.filter(doc=document, rev=revision).exists()
    ):
        raise Refusal("state_changed")
    if blob_enabled and (
        Blob.objects.filter(names, bucket="minutes").exists()
        or StoredObject.objects.filter(names, store="minutes").exists()
        or ResolvedMaterial.objects.filter(names, meeting_number=session.meeting.number).exists()
    ):
        raise Refusal("state_changed")
    if blob_enabled:
        output = current["output"]
        previous = (Blob.objects.alias(length=Length("content"))
                    .filter(bucket="minutes", name=document.uploaded_filename, length=output["bytes"])
                    .values_list("content", flat=True).first())
        if previous is None or fingerprint(previous)["sha256"] != output["sha256"]:
            raise Refusal("unsupported_scope")
    effects = {
        "document_id": current["id"],
        "next_revision": revision, "revision_event_type": "new_revision", "actor_id": state["actor_id"],
        "previous_download_route": current["download_route"],
        "new_download_route": f"{current_route}-{revision}.pdf", "current_download_route": current_route,
        "storage_profile": "local-filesystem+blobdb" if blob_enabled else "local-filesystem",
        "destination_absent": True,
    }
    if shared:
        effects["previous_links"] = state["links"]
        effects["next_links"] = [{**link, "revision": revision} for link in state["links"]]
    else:
        effects.update(link_id=state["links"][0]["id"], session_status=status.slug)
    return effects


def reviewed_upload(request, session, state, *, version=1):
    if (
        not settings.MEETING_MATERIALS_SERVE_LOCALLY
        or connection.vendor != "postgresql"
        or state["kind"] not in ("absent", "current")
        or not CANONICAL_NAME.fullmatch(state["canonical_name"])
        or any(value not in ("", "revise") for value in request.POST.getlist("scope"))
        or any(request.POST.getlist("apply_to_sessions"))
    ):
        raise Refusal("unsupported_scope")
    uploads = request.FILES.getlist("file")
    if len(uploads) != 1 or len(request.FILES) != 1:
        raise Refusal("invalid_input", 422)
    upload = uploads[0]
    extension = Path(upload.name).suffix
    media_type = MEDIA_TYPES.get(extension)
    declared_types = (media_type, "text/plain") if extension == ".md" else (media_type,)
    if (
        not media_type or upload.content_type not in declared_types
        or upload.name != upload.name.strip() or "\\" in upload.name
        or any(ord(char) < 32 or ord(char) == 127 for char in upload.name)
        or not 0 < upload.size <= MAX_SOURCE_BYTES
    ):
        raise Refusal("invalid_input", 422)
    source = {"filename": upload.name, "declared_mime": upload.content_type, **fingerprint(upload.read())}
    upload.seek(0)
    current = state["document"]
    effects = revision_effects(session, state, extension, version=version) if version != 1 else None
    if version == 1 and current is not None and (
        len(state["links"]) != 1 or current["owner_group_id"] != str(session.group_id)
        or current["output"]["extension"] != extension or int(current["revision"]) >= 999999
    ):
        raise Refusal("unsupported_scope")
    associated = session.presentations.filter(document__type_id="minutes").first()
    choices, select_all, shared_with = material_upload_choices(session, "minutes", associated)
    form = UploadMinutesForm(choices, select_all, request.POST, request.FILES, shared_with=shared_with)
    if not form.is_valid():
        raise Refusal("invalid_input", 422)
    clean = form.cleaned_data["file"]
    clean.seek(0)
    content = clean.read()
    if extension in settings.MEETING_VALID_MIME_TYPE_EXTENSIONS["text/html"]:
        try:
            content, _ = normalize_html_material(content, clean.name, form.file_encoding[clean.name])
        except SaveMaterialsError as error:
            raise Refusal("invalid_input", 422) from error
    if len(content) > MAX_OUTPUT_BYTES:
        raise Refusal("invalid_input", 422)
    review = {
        "state": state, "operation": "revise" if current else "create",
        "source": source, "normalized": representation(content, extension),
    }
    if effects is not None:
        operation = SHARED_REVISION_OPERATION if version == 3 else TRANSITION_OPERATION
        review.update(operation=operation, effects=effects)
    return review, content


@require_GET
def state_view(request, session_id, num):
    try:
        with transaction.atomic():
            session = permitted_session(request, session_id, num, locked=True)
            return response("state", state=minutes_state(session, request.user.person.pk))
    except Refusal as error:
        return response(str(error), error.status)


@require_POST
def preview_view(request, session_id, num):
    return preview_upload(request, session_id, num)


@require_POST
def transition_preview_view(request, session_id, num):
    return preview_upload(request, session_id, num, version=2)


@require_POST
def shared_revision_preview_view(request, session_id, num):
    return preview_upload(request, session_id, num, version=3)


def preview_upload(request, session_id, num, *, version=1):
    try:
        with transaction.atomic():
            session = permitted_session(request, session_id, num, locked=True)
            lock_official_schedule(session)
            state = minutes_state(session, request.user.person.pk, locked=version == 3)
            if version != 1:
                blob_alias_for_upload()
            schedule = (shared_revision_scope(session, state, request.user)
                        if version == 3 else schedule_fingerprint(session))
            review, _ = reviewed_upload(request, session, state, version=version)
            if version == 3:
                review["effects"]["schedule_fingerprint"] = schedule
            expires = timezone.now() + timedelta(seconds=PREVIEW_SECONDS)
            binding = signing.dumps(
                {"state": fingerprint_json(state), "review": fingerprint_json(review),
                 "schedule": schedule},
                salt=SIGNING_SALTS[version],
            )
            return response("preview_ready", version=version, **review,
                            expires_at=expires.isoformat().replace("+00:00", "Z"), binding=binding)
    except Refusal as error:
        return response(str(error), error.status, version=version)


class StagedMinutes:
    """Publish an exclusive, complete revision file and use the native BlobDB model."""

    def __init__(self, content, media_type, expected_filename):
        self.content = content
        self.media_type = media_type
        self.expected_filename = expected_filename
        self.path = None

    def write(self, *, filename, meeting, subdir, **kwargs):
        if filename != self.expected_filename:
            raise Refusal("state_changed")
        directory = Path(meeting.get_materials_path()) / subdir
        destination = directory / filename
        directory.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=directory) as temporary:
            temporary.write(self.content)
            temporary.flush()
            os.fsync(temporary.fileno())
            os.chmod(temporary.name, settings.FILE_UPLOAD_PERMISSIONS or 0o644)
            # Never overwrite an earlier revision or any orphan from an uncertain commit.
            os.link(temporary.name, destination)
            self.path = destination
        if settings.ENABLE_BLOBSTORAGE:
            content = StoredObjectFile(
                file=ContentFile(self.content), name=filename, content_type=self.media_type,
            )
            storages[subdir].save_exclusive(filename, content)

    def discard(self):
        if self.path is not None:
            self.path.unlink(missing_ok=True)


def blob_alias_for_upload():
    if not settings.ENABLE_BLOBSTORAGE:
        return "default"
    blob_alias = router.db_for_write(Blob)
    if (
        not isinstance(storages["minutes"], StoredObjectBlobdbStorage)
        or router.db_for_write(ResolvedMaterial) != blob_alias
    ):
        raise Refusal("unsupported_scope")
    return blob_alias


@require_POST
def transition_submit_view(request, session_id, num):
    return guarded_submit(request, session_id, num, version=2)


@require_POST
def shared_revision_submit_view(request, session_id, num):
    return guarded_submit(request, session_id, num, version=3)


def guarded_submit(request, session_id, num, *, version=1):
    try:
        with transaction.atomic():
            session = permitted_session(request, session_id, num, locked=True)
            supplied = request.headers.get(PREVIEW_HEADER, "")
            if not supplied or len(supplied) > 4096:
                raise Refusal("invalid_input", 422)
            try:
                binding = signing.loads(supplied, salt=SIGNING_SALTS[version],
                                        max_age=PREVIEW_SECONDS)
            except signing.SignatureExpired as error:
                raise Refusal("preview_expired", 422) from error
            except signing.BadSignature as error:
                raise Refusal("invalid_input", 422) from error
            lock_official_schedule(session)
            actor = request.user.person.pk
            state = minutes_state(session, actor, locked=True)
            if binding["state"] != fingerprint_json(state):
                raise Refusal("state_changed")
            schedule = (shared_revision_scope(session, state, request.user)
                        if version == 3 else schedule_fingerprint(session))
            if binding.get("schedule") != schedule:
                raise Refusal("state_changed")
            blob_alias = blob_alias_for_upload()
            review, content = reviewed_upload(request, session, state, version=version)
            if version == 3:
                review["effects"]["schedule_fingerprint"] = schedule
            if binding["review"] != fingerprint_json(review):
                raise Refusal("state_changed")
            normalized = review["normalized"]
            document = state["document"]
            revision = int(document["revision"]) + 1 if document else 0
            expected_filename = f'{state["canonical_name"]}-{revision:02d}{normalized["extension"]}'
            staged = StagedMinutes(content, normalized["media_type"], expected_filename)
            try:
                with transaction.atomic(using=blob_alias):
                    save_session_minutes_revision(
                        session=session, file=None, ext=normalized["extension"], request=request,
                        write_upload=staged.write,
                        reviewed_link_ids=([link["id"] for link in state["links"]] if version == 3 else None),
                    )
                    if settings.ENABLE_BLOBSTORAGE:
                        resolve_uploaded_material(session.meeting, session.minutes())
                    committed = minutes_state(session, actor, locked=True)
                    if committed["kind"] != "current" or committed["document"]["output"] != normalized:
                        raise SaveMaterialsError("Guarded Minutes revision failed native verification")
                    if version != 1:
                        effects = review["effects"]
                        document = committed["document"]
                        if (
                            document["id"] != effects["document_id"]
                            or document["revision"] != effects["next_revision"]
                            or document["revision_actor_id"] != effects["actor_id"]
                            or document["download_route"] != effects["new_download_route"]
                            or committed["links"] != [
                                {**link, "revision": effects["next_revision"]} for link in state["links"]
                            ]
                        ):
                            raise SaveMaterialsError("Guarded Minutes revision differed from its reviewed effects")
            except Exception:
                # Still inside the writer lock. Database work rolls back with the active transactions.
                staged.discard()
                raise
            created = review["operation"] == "create"
        fields = {"state": committed}
        if version != 1:
            fields.update(operation=review["operation"], effects=review["effects"])
        return response("created" if created else "revised", 201 if created else 200, version=version, **fields)
    except Refusal as error:
        return response(str(error), error.status, version=version)
    except (OSError, DatabaseError, SaveMaterialsError) as error:
        logger.warning("Guarded Minutes storage outcome is uncertain (%s)", type(error).__name__)
        return response("storage_uncertain", 503, version=version)
