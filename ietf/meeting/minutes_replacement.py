"""Guarded split of one PDF Minutes document shared by exactly two sessions."""

import os
import re
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.core import signing
from django.db import DEFAULT_DB_ALIAS, DatabaseError, connection, router, transaction
from django.db.models import Q
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from ietf.blobdb.apps import get_blobdb
from ietf.blobdb.models import Blob, ResolvedMaterial
from ietf.blobdb.replication import get_replication_settings
from ietf.doc.models import DocEvent, DocHistory, Document, NewRevisionDocEvent, State, StoredObject
from ietf.meeting import minutes_guard as guard
from ietf.meeting.models import Session, SessionPresentation
from ietf.meeting.utils import (
    SaveMaterialsError, material_document_name, resolve_uploaded_material, save_session_minutes_revision,
)


VERSION = 4
OPERATION = "pdf_one_peer_replacement"
SALT = "datatracker.meeting.minutes-replacement.v4"
COPY_DESCRIPTION = "Copied from {name}-{revision} (Document ID {id}) during guarded Minutes replacement"
COPY_PATTERN = re.compile(
    r"Copied from (?P<name>minutes-[a-z0-9-]+)-(?P<revision>[0-9]{2}) "
    r"\(Document ID (?P<id>[1-9][0-9]*)\) during guarded Minutes replacement"
)


def response(code, status=200, **fields):
    return guard.response(code, status, version=VERSION, **fields)


def check_storage_profile():
    if connection.vendor != "postgresql" or not settings.MEETING_MATERIALS_SERVE_LOCALLY:
        raise guard.Refusal("unsupported_scope")
    models = (
        Document, DocHistory, DocEvent, NewRevisionDocEvent, State, SessionPresentation,
        Document.states.through, Blob, StoredObject, ResolvedMaterial,
    )
    if settings.ENABLE_BLOBSTORAGE:
        if (
            guard.blob_alias_for_upload() != DEFAULT_DB_ALIAS
            or (get_blobdb() or DEFAULT_DB_ALIAS) != DEFAULT_DB_ALIAS
            or get_replication_settings()["ENABLED"]
        ):
            raise guard.Refusal("unsupported_scope")
    if any(router.db_for_read(model) != DEFAULT_DB_ALIAS or router.db_for_write(model) != DEFAULT_DB_ALIAS
           for model in models):
        raise guard.Refusal("unsupported_scope")


def material_index_occupied(meeting, name, *, all_revisions=False):
    name_match = Q(name=name) | Q(name__startswith=f"{name}.")
    blob_match = Q(blob=name) | Q(blob__startswith=f"{name}.")
    if all_revisions:
        name_match |= Q(name__startswith=f"{name}-")
        blob_match |= Q(blob__startswith=f"{name}-")
    return (
        Blob.objects.filter(name_match, bucket="minutes").exists()
        or StoredObject.objects.filter(name_match, store="minutes").exists()
        or ResolvedMaterial.objects.filter(name_match, meeting_number=meeting.number).exists()
        or ResolvedMaterial.objects.filter(blob_match, bucket="minutes").exists()
    )


def check_peer_namespace(meeting, name):
    directory = Path(meeting.get_materials_path()) / "minutes"
    if (
        Document.objects.filter(name=name).exists()
        or DocHistory.objects.filter(name=name).exists()
        or os.path.lexists(directory / name)
        or next(directory.glob(f"{name}.*"), None) is not None
        or next(directory.glob(f"{name}-*"), None) is not None
        or material_index_occupied(meeting, name, all_revisions=True)
    ):
        raise guard.Refusal("state_changed")


def replacement_review(request, session, state):
    if len(state["links"]) != 2 or request.POST.keys() - {"csrfmiddlewaretoken"}:
        raise guard.Refusal("unsupported_scope")
    sessions = guard.locked_shared_minutes_sessions(session, state, request.user)
    peer_id = next(ident for ident in sessions if ident != str(session.pk))
    peer = sessions[peer_id]
    owner_name, _ = material_document_name(session, "minutes", group_wide=False)
    peer_name, _ = material_document_name(peer, "minutes", group_wide=False)
    if (
        state["document"]["name"] != owner_name or peer_name == owner_name
        or not guard.CANONICAL_NAME.fullmatch(peer_name)
    ):
        raise guard.Refusal("unsupported_scope")
    peer_state = guard.minutes_state(peer, request.user.person.pk, locked=True)
    if peer_state["document"] != state["document"] or peer_state["links"] != state["links"]:
        raise guard.Refusal("state_changed")
    check_peer_namespace(session.meeting, peer_name)
    review, content = guard.reviewed_upload(request, session, state, version=3)
    if review["normalized"] == state["document"]["output"]:
        raise guard.Refusal("unsupported_scope")
    effects = review["effects"]
    if material_index_occupied(session.meeting, f"{owner_name}-{effects['next_revision']}"):
        raise guard.Refusal("state_changed")
    del effects["next_links"]
    owner_link, peer_link = (
        next(link for link in state["links"] if link["session_id"] == ident)
        for ident in (str(session.pk), peer_id)
    )
    current_peer_route = f"/meeting/{session.meeting.number}/materials/{peer_name}"
    effects.update(
        schedule_fingerprint=guard.fingerprint_json(
            {ident: guard.schedule_fingerprint(affected) for ident, affected in sessions.items()}
        ),
        owner_link={**owner_link, "revision": effects["next_revision"]},
        peer_link={**peer_link, "revision": "00"},
        peer_name=peer_name,
        peer_download_route=f"{current_peer_route}-00.pdf",
        peer_current_download_route=current_peer_route,
    )
    review.update(operation=OPERATION, peer_state=peer_state)
    return review, content, peer


def copy_observation(source, peer):
    if source is None or peer is None or source["id"] == peer["id"]:
        return None
    events = DocEvent.objects.filter(doc_id=peer["id"], type="added_comment", rev="00",
                                    desc__endswith=" during guarded Minutes replacement")
    if events.count() != 1:
        return None
    event = events.get()
    match = COPY_PATTERN.fullmatch(event.desc)
    if not match or match["id"] != source["id"] or match["name"] != source["name"]:
        return None
    return {
        "event_id": str(event.pk), "actor_id": str(event.by_id), "document_id": peer["id"],
        "revision": event.rev, "source_document_id": match["id"], "source_revision": match["revision"],
    }


def observe(owner, peer, actor_id):
    state = guard.minutes_state(owner, actor_id, locked=True)
    peer_state = guard.minutes_state(peer, actor_id, locked=True)
    return {"state": state, "peer_state": peer_state, "copy": copy_observation(state["document"], peer_state["document"])}


@require_GET
def state_view(request, session_id, num):
    try:
        with transaction.atomic():
            owner = guard.permitted_session(request, session_id, num, locked=True)
            check_storage_profile()
            peer_id = request.GET.get("peer_session_id", "")
            if not re.fullmatch(r"[1-9][0-9]{0,18}", peer_id) or peer_id == str(owner.pk):
                raise guard.Refusal("invalid_input", 422)
            peer = Session.objects.select_for_update().filter(
                pk=peer_id, meeting_id=owner.meeting_id, group_id=owner.group_id,
            ).first()
            if peer is None:
                raise guard.Refusal("forbidden", 403)
            guard.require_material_permission(peer, request.user)
            guard.lock_official_schedule(owner)
            guard.lock_official_schedule(peer)
            return response("state", **observe(owner, peer, request.user.person.pk))
    except guard.Refusal as error:
        return response(str(error), error.status)
    except (OSError, DatabaseError) as error:
        return uncertain(error)


@require_POST
def preview_view(request, session_id, num):
    try:
        with transaction.atomic():
            owner = guard.permitted_session(request, session_id, num, locked=True)
            check_storage_profile()
            guard.lock_official_schedule(owner)
            state = guard.minutes_state(owner, request.user.person.pk, locked=True)
            review, _, _ = replacement_review(request, owner, state)
            expires = timezone.now() + timedelta(seconds=guard.PREVIEW_SECONDS)
            binding = signing.dumps({
                "state": guard.fingerprint_json(state), "review": guard.fingerprint_json(review),
            }, salt=SALT)
            return response("preview_ready", **review, expires_at=expires.isoformat().replace("+00:00", "Z"),
                            binding=binding)
    except guard.Refusal as error:
        return response(str(error), error.status)
    except (OSError, DatabaseError) as error:
        return uncertain(error)


def read_binding(request):
    value = request.headers.get(guard.PREVIEW_HEADER, "")
    if not value or len(value) > 4096:
        raise guard.Refusal("invalid_input", 422)
    try:
        return signing.loads(value, salt=SALT, max_age=guard.PREVIEW_SECONDS)
    except signing.SignatureExpired as error:
        raise guard.Refusal("preview_expired", 422) from error
    except signing.BadSignature as error:
        raise guard.Refusal("invalid_input", 422) from error


def create_peer_copy(peer, source, effect, staged, actor):
    name, title = material_document_name(peer, "minutes", group_wide=False)
    if name != effect["peer_name"]:
        raise SaveMaterialsError("Guarded Minutes peer name changed")
    staged.write(filename=f"{name}-00.pdf", meeting=peer.meeting, subdir="minutes")
    copy = Document.objects.create(
        name=name, title=title, group_id=peer.group_id, type_id="minutes", rev="00",
        uploaded_filename=staged.expected_filename,
    )
    copy.set_state(State.objects.get(type_id="minutes", slug="active"))
    events = [
        NewRevisionDocEvent.objects.create(doc=copy, by=actor, type="new_revision", rev="00",
                                          desc="New revision available: 00"),
        DocEvent.objects.create(doc=copy, by=actor, type="added_comment", rev="00",
                                desc=COPY_DESCRIPTION.format(**source)),
    ]
    copy.save_with_history(events)
    link = effect["peer_link"]
    if SessionPresentation.objects.filter(
        pk=link["id"], session=peer, document_id=source["id"], rev=source["revision"]
    ).update(document=copy, rev="00") != 1:
        raise SaveMaterialsError("Guarded Minutes peer link changed")
    return copy


def verify_result(observed, review):
    state, peer_state, copy = (observed[key] for key in ("state", "peer_state", "copy"))
    source, effect = review["state"]["document"], review["effects"]
    owner_doc, peer_doc = state["document"], peer_state["document"]
    if (
        owner_doc is None or peer_doc is None or copy is None
        or any(owner_doc[key] != source[key] for key in ("id", "name", "owner_group_id"))
        or owner_doc["revision"] != effect["next_revision"]
        or owner_doc["output"] != review["normalized"]
        or owner_doc["download_route"] != effect["new_download_route"]
        or state["links"] != [effect["owner_link"]]
        or peer_doc["id"] == owner_doc["id"] or peer_doc["name"] != effect["peer_name"]
        or peer_doc["owner_group_id"] != source["owner_group_id"] or peer_doc["revision"] != "00"
        or peer_doc["output"] != source["output"] or peer_doc["download_route"] != effect["peer_download_route"]
        or peer_state["links"] != [effect["peer_link"]]
        or any(doc["revision_actor_id"] != effect["actor_id"] for doc in (owner_doc, peer_doc))
        or copy["actor_id"] != effect["actor_id"] or copy["source_revision"] != source["revision"]
    ):
        raise SaveMaterialsError("Guarded Minutes replacement differed from reviewed effects")


def execute_replacement(request, owner, peer, review, content):
    actor = request.user.person
    source, effect = review["state"]["document"], review["effects"]
    directory = Path(owner.meeting.get_materials_path()) / "minutes"
    with (directory / Path(source["download_route"]).name).open("rb") as previous:
        old_bytes = previous.read(guard.MAX_OUTPUT_BYTES + 1)
    if guard.representation(old_bytes, ".pdf") != source["output"]:
        raise guard.Refusal("state_changed")
    owner_stage = guard.StagedMinutes(content, "application/pdf", Path(effect["new_download_route"]).name)
    peer_stage = guard.StagedMinutes(old_bytes, "application/pdf", Path(effect["peer_download_route"]).name)
    try:
        with transaction.atomic():
            save_session_minutes_revision(
                session=owner, file=None, ext=".pdf", request=request,
                write_upload=owner_stage.write, reviewed_link_ids=[effect["owner_link"]["id"]],
            )
            copy = create_peer_copy(peer, source, effect, peer_stage, actor)
            if settings.ENABLE_BLOBSTORAGE:
                resolve_uploaded_material(owner.meeting, Document.objects.get(pk=source["id"]))
                resolve_uploaded_material(owner.meeting, copy)
            observed = observe(owner, peer, actor.pk)
            verify_result(observed, review)
            # Surface deferred database violations while rollback and file cleanup
            # are still protected by the outer meeting lock.
            connection.check_constraints()
    except Exception:
        try:
            owner_stage.discard()
        finally:
            peer_stage.discard()
        raise
    return observed


@transaction.non_atomic_requests
@require_POST
def submit_view(request, session_id, num):
    try:
        with transaction.atomic(durable=True):
            owner = guard.permitted_session(request, session_id, num, locked=True)
            check_storage_profile()
            binding = read_binding(request)
            guard.lock_official_schedule(owner)
            state = guard.minutes_state(owner, request.user.person.pk, locked=True)
            if binding["state"] != guard.fingerprint_json(state):
                raise guard.Refusal("state_changed")
            review, content, peer = replacement_review(request, owner, state)
            if binding["review"] != guard.fingerprint_json(review):
                raise guard.Refusal("state_changed")
            observed = execute_replacement(request, owner, peer, review, content)
        return response("replaced", operation=OPERATION, effects=review["effects"], **observed)
    except guard.Refusal as error:
        return response(str(error), error.status)
    except (OSError, DatabaseError, SaveMaterialsError) as error:
        return uncertain(error)


def uncertain(error):
    guard.logger.warning("Guarded Minutes replacement outcome is uncertain (%s)", type(error).__name__)
    return response("storage_uncertain", 503)
