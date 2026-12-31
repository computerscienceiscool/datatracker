"""Exact-ID corrections for one owned, unshared recording reference."""
import json

from django import forms
from django.db import transaction
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from ietf.doc.models import Document, DocEvent
from ietf.doc.utils import save_document_in_history
from ietf.ietfauth.utils import has_role
from ietf.meeting.models import Session, SessionPresentation
from ietf.meeting.utils import session_is_inactive
from ietf.meeting.views import SessionRecordingsForm
from ietf.utils.response import permission_denied

CORRECTION_PREFIX = "Recording reference corrected: "


class RecordingCorrectionForm(SessionRecordingsForm):
    expected_title = forms.CharField(max_length=255, strip=False, required=False, widget=forms.HiddenInput)
    expected_url = forms.CharField(max_length=200, strip=False, required=False, widget=forms.HiddenInput)
    expected_revision = forms.CharField(max_length=16, strip=False, required=False, widget=forms.HiddenInput)
    expected_event_id = forms.IntegerField(min_value=1, widget=forms.HiddenInput)
    expected_association_id = forms.IntegerField(min_value=1, widget=forms.HiddenInput)
    expected_association_revision = forms.CharField(max_length=100, strip=False, widget=forms.HiddenInput)


def correction_snapshot(document, association):
    return {
        "expected_title": document.title,
        "expected_url": document.external_url,
        "expected_revision": document.rev,
        "expected_event_id": document.docevent_set.order_by("-id").values_list("id", flat=True).first(),
        "expected_association_id": association.pk,
        "expected_association_revision": json.dumps(association.rev),
    }


@require_http_methods(["GET", "POST"])
def edit_recording(request, num, session_id, document_id):
    # The transaction and document lock keep compare/update/history together.
    with transaction.atomic():
        session = get_object_or_404(Session, pk=session_id, meeting__number=num)
        if not session.can_manage_materials(request.user):
            permission_denied(request, "You cannot manage this session's recordings.")
        if session.is_material_submission_cutoff() and not has_role(request.user, "Secretariat"):
            raise Http404
        if session_is_inactive(session):
            permission_denied(request, "This session no longer accepts material changes.")
        if session.official_timeslotassignment() is None:
            raise Http404("No official timeslot is available for this session.")
        document = get_object_or_404(Document.objects.select_for_update(), pk=document_id, type_id="recording")
        association = get_object_or_404(SessionPresentation.objects.select_for_update(), session=session, document=document)
        if document.group_id != session.group_id or document.presentations.count() != 1:
            permission_denied(request, "Correction requires one owned recording linked only to this session.")
        state = document.get_state("recording")
        if state is None or state.slug != "active":
            permission_denied(request, "Only active recording references can be corrected.")
        snapshot = correction_snapshot(document, association)
        initial = dict(snapshot, title=document.title, url=document.external_url)
        status = 200
        if request.method == "POST":
            form = RecordingCorrectionForm(request.POST)
            if not form.is_valid():
                status = 400
            elif any(form.cleaned_data[key] != value for key, value in snapshot.items()):
                form.add_error(None, "The recording or its history changed. Reload and review the correction.")
                status = 409
            elif (form.cleaned_data["title"], form.cleaned_data["url"]) == (document.title, document.external_url):
                form.add_error(None, "No recording metadata change was supplied.")
                status = 400
            else:
                payload = {
                    "operation": "recording-reference-correction",
                    "document_id": str(document.pk),
                    "association_id": str(association.pk),
                    "association_revision": association.rev,
                    "session_id": str(session.pk),
                    "before": {"title": document.title, "url": document.external_url,
                               "revision": document.rev, "event_id": str(snapshot["expected_event_id"])},
                    "after": {"title": form.cleaned_data["title"], "url": form.cleaned_data["url"]},
                }
                save_document_in_history(document)
                document.title = form.cleaned_data["title"]
                document.external_url = form.cleaned_data["url"]
                event = DocEvent.objects.create(
                    doc=document, rev=document.rev, by=request.user.person, type="changed_document",
                    desc=CORRECTION_PREFIX + json.dumps(payload, sort_keys=True),
                )
                document.save_with_history([event])
                return redirect("ietf.meeting.views.add_session_recordings", num=num, session_id=session.pk)
        else:
            form = RecordingCorrectionForm(initial=initial)
        return render(request, "meeting/edit_recording.html", {
            "session": session, "document": document, "association": association, "form": form,
        }, status=status)
