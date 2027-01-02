from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from pathlib import Path
from threading import Barrier
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, OperationalError, close_old_connections, connection, connections
from django.test import Client, TestCase, TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from ietf.blobdb.models import Blob, ResolvedMaterial
from ietf.doc.models import DocEvent, Document, NewRevisionDocEvent, StoredObject
from ietf.meeting import minutes_guard
from ietf.meeting.factories import SessionFactory
from ietf.meeting.models import SchedulingEvent, Session, SessionPresentation, TimeSlot
from ietf.meeting.test_minutes_guard import PDF, REVISED_PDF, TXT, MinutesFixture
from ietf.meeting.utils import material_document_name


class ReplacementFixture(MinutesFixture):
    def setUp(self):
        super().setUp()
        self.peer = self.shared_fixture()
        peer_slot = self.peer.official_timeslotassignment().timeslot
        peer_slot.time += timedelta(hours=2)
        peer_slot.save(update_fields=["time"])
        self.owner = self.client.get(self.route("state")).json()["state"]
        self.peer_state = self.client.get(self.route("state", self.peer)).json()["state"]
        self.peer_name, _ = material_document_name(self.peer, "minutes", group_wide=False)

    def replacement_route(self, action, session=None):
        session = session or self.session
        return reverse(f"ietf.meeting.minutes_replacement.{action}_view", kwargs={
            "num": session.meeting.number, "session_id": session.pk,
        })

    def replacement(self, action="preview", *, body=REVISED_PDF, binding=None, session=None,
                    name="notes.pdf", mime="application/pdf", client=None, **fields):
        headers = {minutes_guard.PREVIEW_HEADER: binding} if binding is not None else {}
        return (client or self.client).post(
            self.replacement_route(action, session),
            {"file": SimpleUploadedFile(name, body, content_type=mime), **fields}, headers=headers,
        )

    def review(self):
        response = self.replacement()
        self.assertEqual(response.status_code, 200, response.content[:220])
        return response.json()

    def joint(self):
        response = self.client.get(self.replacement_route("state"), {"peer_session_id": self.peer.pk})
        self.assertEqual(response.status_code, 200, response.content[:220])
        self.assertEqual(response["Cache-Control"], "no-store")
        return {key: response.json()[key] for key in ("state", "peer_state", "copy")}

    def native_snapshot(self):
        directory = Path(self.session.meeting.get_materials_path()) / "minutes"
        files = [(item.name, item.read_bytes()) for item in sorted(directory.iterdir())]
        return (
            self.client.get(self.route("state")).json(),
            self.client.get(self.route("state", self.peer)).json(),
            list(Document.objects.filter(type_id="minutes").order_by("pk").values("pk", "name", "rev")),
            list(DocEvent.objects.filter(doc__type_id="minutes").order_by("pk").values()),
            list(SessionPresentation.objects.filter(document__type_id="minutes").order_by("pk").values()),
            list(Blob.objects.filter(bucket="minutes").order_by("pk").values("name", "content")),
            list(StoredObject.objects.filter(store="minutes").order_by("pk").values()),
            list(ResolvedMaterial.objects.filter(meeting_number=self.session.meeting.number).order_by("pk").values()),
            files,
        )

    def assert_no_effect(self, action, status, code):
        before = self.native_snapshot()
        response = action()
        self.assertEqual(response.status_code, status, response.content[:220])
        self.assertEqual(response.json(), {"schema_version": 4, "code": code})
        self.assertEqual(self.native_snapshot(), before)


class GuardedMinutesReplacementTests(ReplacementFixture, TestCase):
    def test_split_preserves_exact_downloads_and_later_edits_are_independent(self):
        before = self.native_snapshot()
        review = self.review()
        self.assertEqual(self.native_snapshot(), before)
        self.assertEqual(review["operation"], "pdf_one_peer_replacement")
        self.assertEqual(review["state"], self.owner)
        self.assertEqual(review["peer_state"], self.peer_state)
        self.assertEqual(self.joint(), {"state": self.owner, "peer_state": self.peer_state, "copy": None})
        effects = review["effects"]
        old_id = self.owner["document"]["id"]
        self.assertEqual(effects["document_id"], old_id)
        self.assertEqual(effects["previous_links"], self.owner["links"])
        self.assertEqual(effects["peer_name"], self.peer_name)
        response = self.replacement("submit", binding=review["binding"])
        self.assertEqual(response.status_code, 200, response.content[:220])
        receipt = response.json()
        self.assertEqual(receipt["code"], "replaced")
        self.assertEqual(receipt["effects"], effects)
        self.assertEqual(self.joint(), {key: receipt[key] for key in ("state", "peer_state", "copy")})
        owner, peer = receipt["state"], receipt["peer_state"]
        peer_id = peer["document"]["id"]
        self.assertEqual(owner["document"]["id"], old_id)
        self.assertNotEqual(peer_id, old_id)
        self.assertEqual(owner["links"], [effects["owner_link"]])
        self.assertEqual(peer["links"], [effects["peer_link"]])
        copy = receipt["copy"]
        self.assertEqual(copy, {
            "event_id": copy["event_id"], "actor_id": str(self.actor.pk), "document_id": peer_id,
            "revision": "00", "source_document_id": old_id, "source_revision": "00",
        })
        self.assertEqual(DocEvent.objects.get(pk=copy["event_id"]).type, "added_comment")
        self.assertEqual(NewRevisionDocEvent.objects.filter(doc_id=old_id).count(), 2)
        self.assertEqual(NewRevisionDocEvent.objects.filter(doc_id=peer_id).count(), 1)
        self.assertEqual(self.check_download(self.owner, self.owner["document"]["output"]).content, PDF)
        self.assertEqual(self.check_download(peer, self.owner["document"]["output"]).content, PDF)
        self.assertEqual(self.check_download(owner, review["normalized"]).content, REVISED_PDF)
        self.assertEqual(self.client.get(effects["current_download_route"]).content, REVISED_PDF)
        self.assertEqual(self.client.get(effects["peer_current_download_route"]).content, PDF)

        def revise(session, payload):
            fields = {"name": "notes.pdf", "body": payload, "mime": "application/pdf", "session": session}
            reviewed = self.preview(**fields)
            revised = self.upload(self.client, binding=reviewed["binding"], **fields)
            self.assertEqual(revised.status_code, 200, revised.content[:220])
            return revised.json()["state"]

        owner_payload = PDF + b"\n% Independent owner edit\n"
        owner_after = revise(self.session, owner_payload)
        observation = self.joint()
        self.assertEqual(observation, {"state": owner_after, "peer_state": peer, "copy": copy})
        self.assertEqual(self.client.get(effects["peer_current_download_route"]).content, PDF)
        self.assertEqual(DocEvent.objects.filter(doc_id=peer_id).count(), 2)
        owner_events = list(DocEvent.objects.filter(doc_id=old_id).values_list("pk", flat=True))
        peer_payload = PDF + b"\n% Independent peer edit\n"
        peer_after = revise(self.peer, peer_payload)
        self.assertEqual(self.joint(), {"state": owner_after, "peer_state": peer_after, "copy": copy})
        self.assertEqual(list(DocEvent.objects.filter(doc_id=old_id).values_list("pk", flat=True)), owner_events)
        self.assertEqual(owner_after["links"], [{**effects["owner_link"], "revision": "02"}])
        self.assertEqual(peer_after["links"], [{**effects["peer_link"], "revision": "01"}])
        self.assertEqual(self.client.get(effects["current_download_route"]).content, owner_payload)
        self.assertEqual(self.client.get(effects["peer_current_download_route"]).content, peer_payload)
        self.assertEqual(self.client.get(effects["previous_download_route"]).content, PDF)
        self.assertEqual(self.client.get(effects["peer_download_route"]).content, PDF)

    def test_rejects_ineligible_graph_and_separates_bindings(self):
        review = self.review()
        self.assert_no_effect(lambda: self.replacement(session=self.peer), 409, "unsupported_scope")
        self.assert_no_effect(lambda: self.replacement(scope="replace"), 409, "unsupported_scope")
        self.assert_no_effect(lambda: self.replacement(body=TXT, name="notes.txt", mime="text/plain"),
                              409, "unsupported_scope")
        self.assert_no_effect(lambda: self.replacement(body=PDF), 409, "unsupported_scope")
        self.assert_no_effect(lambda: self.replacement("submit", binding=self.shared_revision().json()["binding"]),
                              422, "invalid_input")
        self.assert_no_effect(lambda: self.replacement("submit", body=PDF, binding=review["binding"]),
                              409, "unsupported_scope")
        self.assert_no_effect(lambda: self.replacement("submit", body=PDF + b"\n% Unreviewed version\n",
                                                       binding=review["binding"]),
                              409, "state_changed")
        peer_slot = self.peer.official_timeslotassignment().timeslot
        same_minute = self.session.official_timeslotassignment().timeslot.time
        TimeSlot.objects.filter(pk=peer_slot.pk).update(time=same_minute)
        self.assert_no_effect(self.replacement, 409, "unsupported_scope")
        TimeSlot.objects.filter(pk=peer_slot.pk).update(time=peer_slot.time)
        other = SessionFactory(group=self.group, meeting=self.session.meeting)
        other.presentations.create(document_id=self.owner["document"]["id"], rev="00")
        self.assert_no_effect(self.replacement, 409, "unsupported_scope")

    def test_peer_namespace_alias_tombstone_and_orphan_files_are_refused(self):
        resolved = ResolvedMaterial.objects.create(
            name=self.peer_name, meeting_number=self.session.meeting.number, bucket="minutes", blob="unrelated.pdf",
        )
        self.assert_no_effect(self.replacement, 409, "state_changed")
        resolved.delete()
        document = Document.objects.create(name=self.peer_name, type_id="minutes", group=self.group)
        self.assert_no_effect(self.replacement, 409, "state_changed")
        document.delete()
        directory = Path(self.session.meeting.get_materials_path()) / "minutes"
        (directory / f"{self.peer_name}-39.pdf").write_bytes(PDF)
        self.assert_no_effect(self.replacement, 409, "state_changed")
        (directory / f"{self.peer_name}-39.pdf").unlink()
        filename = f'{self.owner["canonical_name"]}-01.pdf'
        (directory / filename).write_bytes(PDF)
        self.assert_no_effect(self.replacement, 409, "state_changed")
        (directory / filename).unlink()
        original = StoredObject.objects.get(store="minutes", name=f'{self.owner["canonical_name"]}-00.pdf')
        original.pk = None
        original.name = f"{self.peer_name}-77.pdf"
        original.deleted = timezone.now()
        original.save(force_insert=True)
        self.assert_no_effect(self.replacement, 409, "state_changed")

    def test_peer_slot_change_activity_and_blob_presence(self):
        review = self.review()
        slot = self.peer.official_timeslotassignment().timeslot
        TimeSlot.objects.filter(pk=slot.pk).update(time=slot.time + timedelta(minutes=30))
        self.assert_no_effect(lambda: self.replacement("submit", binding=review["binding"]), 409, "state_changed")
        blob = Blob.objects.get(bucket="minutes", name=f'{self.owner["canonical_name"]}-00.pdf')
        blob.delete()
        self.assert_no_effect(self.replacement, 409, "unsupported_scope")
        SchedulingEvent.objects.create(session=self.peer, status_id="canceled", by=self.actor)
        self.assert_no_effect(self.replacement, 403, "forbidden")
        self.assertEqual(self.client.get(self.replacement_route("state"), {"peer_session_id": self.peer.pk}).status_code, 403)

    def test_peer_permission_and_ordinary_detach(self):
        review = self.review()
        can_manage_materials = Session.can_manage_materials

        def can_manage(session, user):
            return session.pk != self.peer.pk and can_manage_materials(session, user)

        with patch.object(Session, "can_manage_materials", autospec=True, side_effect=can_manage):
            self.assert_no_effect(lambda: self.replacement("submit", binding=review["binding"]), 403, "forbidden")
            self.assertEqual(self.client.get(self.replacement_route("state"),
                                             {"peer_session_id": self.peer.pk}).status_code, 403)
        route = reverse("ietf.meeting.views.remove_sessionpresentation", kwargs={
            "num": self.peer.meeting.number, "session_id": self.peer.pk, "name": self.owner["canonical_name"],
        })
        self.assertEqual(self.client.post(route).status_code, 302)
        self.assert_no_effect(lambda: self.replacement("submit", binding=review["binding"]), 409, "state_changed")

    @override_settings(ENABLE_BLOBSTORAGE=False)
    def test_filesystem_profile(self):
        review = self.review()
        self.assertEqual(review["effects"]["storage_profile"], "local-filesystem")
        response = self.replacement("submit", binding=review["binding"])
        self.assertEqual(response.status_code, 200, response.content[:220])
        for route, content in (
            (review["effects"]["current_download_route"], REVISED_PDF),
            (review["effects"]["peer_current_download_route"], PDF),
        ):
            self.assertEqual(self.client.get(route).content, content)
        self.assertFalse(Blob.objects.filter(bucket="minutes", name=f"{self.peer_name}-00.pdf").exists())

    def test_rollback_cleans_both_files_and_rows_under_meeting_lock(self):
        review = self.review()
        actual_write = minutes_guard.StagedMinutes.write

        for destination in ("new_download_route", "peer_download_route"):
            with self.subTest(destination=destination):
                filename = Path(review["effects"][destination]).name

                def fail_after_stage(staged, **kwargs):
                    actual_write(staged, **kwargs)
                    if staged.expected_filename == filename:
                        raise OSError("fixture material stage failure")

                with patch.object(minutes_guard.StagedMinutes, "write", autospec=True, side_effect=fail_after_stage):
                    self.assert_no_effect(lambda: self.replacement("submit", binding=review["binding"]),
                                          503, "storage_uncertain")
        native_filter = SessionPresentation.objects.filter

        def fail_peer_update(*args, **kwargs):
            query = native_filter(*args, **kwargs)
            if kwargs.get("session") == self.peer:
                query.update = fail_update
            return query

        def fail_update(**kwargs):
            raise IntegrityError("fixture peer association failure")

        with patch.object(SessionPresentation.objects, "filter", side_effect=fail_peer_update):
            self.assert_no_effect(lambda: self.replacement("submit", binding=review["binding"]), 503, "storage_uncertain")
        with patch.object(connection, "check_constraints", side_effect=IntegrityError("fixture deferred violation")):
            self.assert_no_effect(lambda: self.replacement("submit", binding=review["binding"]), 503, "storage_uncertain")

    @override_settings(BLOBDB_REPLICATION={"ENABLED": True})
    def test_rejects_replicated_storage(self):
        self.assert_no_effect(self.replacement, 409, "unsupported_scope")


class GuardedMinutesReplacementCommitTests(ReplacementFixture, TransactionTestCase):
    fixtures = ["names"]

    def test_concurrent_submits_create_only_one_peer_copy(self):
        reviewed = self.review()
        barrier = Barrier(2)

        def submit():
            close_old_connections()
            try:
                client = Client()
                client.force_login(self.actor.user)
                barrier.wait(timeout=10)
                return self.replacement("submit", binding=reviewed["binding"], client=client).status_code
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as executor:
            attempts = [executor.submit(submit) for _ in range(2)]
            self.assertEqual(sorted(result.result(timeout=20) for result in attempts), [200, 409])
        current = self.joint()
        self.assertEqual(current["state"]["links"], [reviewed["effects"]["owner_link"]])
        self.assertEqual(current["peer_state"]["links"], [reviewed["effects"]["peer_link"]])
        self.assertEqual(NewRevisionDocEvent.objects.filter(doc__name=self.peer_name).count(), 1)

    def test_uncertain_commit_keeps_staged_files_for_reconciliation(self):
        reviewed = self.review()
        with patch.object(connection, "commit", side_effect=OperationalError("fixture commit failure")):
            response = self.replacement("submit", binding=reviewed["binding"])
        self.assertEqual(response.status_code, 503, response.content[:220])
        self.assertEqual(self.joint(), {"state": self.owner, "peer_state": self.peer_state, "copy": None})
        directory = Path(self.session.meeting.get_materials_path()) / "minutes"
        self.assertEqual((directory / f"{self.owner['canonical_name']}-01.pdf").read_bytes(), REVISED_PDF)
        self.assertEqual((directory / f"{self.peer_name}-00.pdf").read_bytes(), PDF)
        self.assertFalse(Document.objects.filter(name=self.peer_name).exists())
        self.assert_no_effect(self.replacement, 409, "state_changed")
