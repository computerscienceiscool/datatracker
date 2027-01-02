import hashlib
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path
from queue import Queue
from threading import Barrier, Event
from time import monotonic, sleep
from unittest.mock import patch

from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import close_old_connections, connection, connections, transaction
from django.test import Client, TestCase, TransactionTestCase, override_settings
from django.urls import reverse

from ietf.blobdb.models import Blob, ResolvedMaterial
from ietf.doc.models import Document, NewRevisionDocEvent, StoredObject
from ietf.group.factories import GroupFactory, RoleFactory
from ietf.meeting.factories import MeetingFactory, SessionFactory
from ietf.meeting import minutes_guard
from ietf.meeting.minutes_guard import PREVIEW_HEADER
from ietf.meeting.models import SchedulingEvent, SchedTimeSessAssignment, Session, SessionPresentation, TimeSlot
from ietf.person.factories import PersonFactory


HTML = b"<!doctype html><html><body><p>Review this update.</p><!-- private draft --></body></html>"
TXT = b"Minutes from the fictional meeting.\nThe group reached agreement.\n"
PDF = Path(__file__).with_name("test_procmat.pdf").read_bytes()
REVISED_PDF = PDF + b"\n% Fictional revised minutes\n"


class MinutesFixture:
    def setUp(self):
        super().setUp()
        assets = tempfile.TemporaryDirectory()
        self.addCleanup(assets.cleanup)
        self.directory = Path(assets.name)
        # The fixtures reuse meeting URLs but keep different files on disk.
        caches = {**settings.CACHES, "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache", "LOCATION": self.directory.name,
        }}
        self.enterContext(override_settings(
            AGENDA_PATH=str(self.directory), ALLOWED_HOSTS=["testserver"],
            IDTRACKER_BASE_URL="http://testserver", MEETING_MATERIALS_SERVE_LOCALLY=True,
            ENABLE_BLOBSTORAGE=True, BLOBDB_REPLICATION={"ENABLED": False},
            CACHES=caches,
        ))
        self.group = GroupFactory(type_id="wg", state_id="active")
        self.actor = PersonFactory()
        RoleFactory(group=self.group, name_id="chair", person=self.actor)
        self.session = self.make_session(1)
        self.client.force_login(self.actor.user)

    def make_session(self, suffix):
        meeting = MeetingFactory(type_id="interim", date=date(2099, 1, 2),
                                 number=f"interim-2099-zz-guard-{suffix:02d}")
        return SessionFactory(group=self.group, meeting=meeting)

    def route(self, action="", session=None):
        session = session or self.session
        view = f"ietf.meeting.minutes_guard.{action}_view" if action else "ietf.meeting.views.upload_session_minutes"
        return reverse(view, kwargs={"num": session.meeting.number, "session_id": session.pk})

    def upload(self, client, *, action="", name="notes.htm", body=HTML, mime="text/html",
               binding=None, session=None, **fields):
        headers = {PREVIEW_HEADER: binding} if binding is not None else {}
        return client.post(self.route(action, session),
                           {"file": SimpleUploadedFile(name, body, content_type=mime), **fields},
                           headers=headers)

    def preview(self, **fields):
        result = self.upload(self.client, action="preview", **fields)
        self.assertEqual(result.status_code, 200, result.content[:250])
        self.assertEqual(result["Cache-Control"], "no-store")
        return result.json()

    def check_download(self, state, expected):
        doc = state["document"]
        material = self.client.get(doc["download_route"], HTTP_ACCEPT=expected["media_type"],
                                   HTTP_ACCEPT_ENCODING="identity")
        self.assertEqual(material.status_code, 200, doc["download_route"])
        self.assertEqual(material["Content-Type"], expected["media_type"])
        self.assertEqual(hashlib.sha256(material.content).hexdigest(), expected["sha256"])
        self.assertEqual(len(material.content), expected["bytes"])
        filename = doc["download_route"].rsplit("/", 1)[-1]
        stored = Blob.objects.get(bucket="minutes", name=filename)
        self.assertEqual(bytes(stored.content), material.content)
        self.assertEqual(StoredObject.objects.get(store="minutes", name=filename).len, len(material.content))
        return material

    def create_txt(self):
        fields = {"name": "notes.txt", "body": TXT, "mime": "text/plain"}
        reviewed = self.preview(**fields)
        result = self.upload(self.client, binding=reviewed["binding"], **fields)
        self.assertEqual(result.status_code, 201)
        return result.json()["state"]

    def transition(self, client=None, *, action="transition_preview", binding=None, **fields):
        return self.upload(client or self.client, action=action, binding=binding,
                           **({"name": "notes.pdf", "body": PDF, "mime": "application/pdf"} | fields))

    def shared_fixture(self):
        meeting = self.session.meeting
        peer = SessionFactory(group=self.group, meeting=meeting, add_to_schedule=False)
        primary_slot = self.session.official_timeslotassignment().timeslot_id
        peer_slot = meeting.timeslot_set.exclude(pk=primary_slot).order_by("pk").first()
        peer.timeslotassignments.create(schedule=meeting.schedule, timeslot=peer_slot)
        result = self.upload(self.client, name="notes.pdf", body=PDF, mime="application/pdf")
        self.assertEqual(result.status_code, 302)
        document = self.session.minutes()
        peer.presentations.create(document=document, rev=document.rev)
        return peer

    def shared_revision(self, client=None, *, action="shared_revision_preview", binding=None, **fields):
        return self.upload(client or self.client, action=action, binding=binding,
                           **({"name": "notes.pdf", "body": REVISED_PDF, "mime": "application/pdf"} | fields))


class GuardedSharedMinutesTests(MinutesFixture, TestCase):
    def setUp(self):
        super().setUp()
        self.peer = self.shared_fixture()
        self.state = self.client.get(self.route("state")).json()["state"]

    def test_preview_and_commit_preserve_all_links_and_prior_pdf(self):
        schedule_response = self.shared_revision()
        self.assertEqual(schedule_response.status_code, 200, schedule_response.content[:350])
        self.assertEqual(schedule_response["Cache-Control"], "no-store")
        preview = schedule_response.json()
        self.assertEqual(preview["operation"], "shared_pdf_revision")
        self.assertEqual(preview["schema_version"], 3)
        self.assertEqual(preview["state"], self.state)
        self.assertEqual(preview["normalized"], {
            "media_type": "application/pdf", "extension": ".pdf",
            "sha256": hashlib.sha256(REVISED_PDF).hexdigest(), "bytes": len(REVISED_PDF),
        })
        effects = preview["effects"]
        self.assertEqual(effects["previous_links"], self.state["links"])
        self.assertEqual(len(effects["previous_links"]), 2)
        self.assertEqual(effects["next_links"], [{**link, "revision": "01"} for link in self.state["links"]])
        self.assertRegex(effects["schedule_fingerprint"], r"^[0-9a-f]{64}$")
        self.assertEqual(self.client.get(effects["current_download_route"]).content, PDF)
        self.assertFalse(list(self.directory.rglob("*-01.*")))
        response = self.shared_revision(action="shared_revision_submit", binding=preview["binding"])
        self.assertEqual(response.status_code, 200, response.content[:350])
        receipt = response.json()
        self.assertEqual(receipt["effects"], effects)
        self.assertEqual(receipt["state"]["links"], effects["next_links"])
        self.assertEqual(receipt["state"]["document"]["id"], self.state["document"]["id"])
        self.assertEqual(receipt["state"]["document"]["revision_actor_id"], str(self.actor.pk))
        self.assertEqual(receipt["state"]["document"]["download_route"], effects["new_download_route"])
        self.assertEqual(NewRevisionDocEvent.objects.filter(doc_id=effects["document_id"], rev="01").count(), 1)
        self.assertEqual(self.client.get(self.route("state", self.peer)).json()["state"]["links"], effects["next_links"])
        self.assertEqual(self.check_download(self.state, self.state["document"]["output"]).content, PDF)
        self.assertEqual(self.check_download(receipt["state"], preview["normalized"]).content, REVISED_PDF)
        self.assertEqual(self.client.get(effects["current_download_route"]).content, REVISED_PDF)

    def test_peer_permission_and_inactivity_are_checked(self):
        preview = self.shared_revision().json()
        native_permission = Session.can_manage_materials
        with patch.object(Session, "can_manage_materials", autospec=True,
                          side_effect=lambda session, user: session.pk != self.peer.pk and native_permission(session, user)):
            response = self.shared_revision()
            self.assertEqual(response.json(), {"schema_version": 3, "code": "forbidden"})
            response = self.shared_revision(action="shared_revision_submit", binding=preview["binding"])
            self.assertEqual(response.json(), {"schema_version": 3, "code": "forbidden"})
        SchedulingEvent.objects.create(session=self.peer, status_id="canceled", by=self.actor)
        self.assertEqual(self.shared_revision().json(), {"schema_version": 3, "code": "forbidden"})
        self.assertFalse(list(self.directory.rglob("*-01.*")))

    def test_foreign_link_and_extra_minutes_are_refused(self):
        foreign = GroupFactory(type_id="wg", state_id="active")
        Session.objects.filter(pk=self.peer.pk).update(group=foreign)
        self.assertEqual(self.shared_revision().json(), {"schema_version": 3, "code": "unsupported_scope"})
        Session.objects.filter(pk=self.peer.pk).update(group=self.group)
        other = Document.objects.create(name="minutes-fictional-unreviewed", type_id="minutes", group=self.group)
        self.peer.presentations.create(document=other, rev="00")
        self.assertEqual(self.shared_revision().json(), {"schema_version": 3, "code": "unsupported_scope"})
        self.assertFalse(list(self.directory.rglob("*-01.*")))

    def test_peer_schedule_move_and_added_link_invalidate_review(self):
        original = self.shared_revision().json()
        slot = self.peer.official_timeslotassignment().timeslot
        TimeSlot.objects.filter(pk=slot.pk).update(time=slot.time + timedelta(minutes=30))
        self.assertEqual(self.client.get(self.route("state")).json()["state"], self.state)
        response = self.shared_revision(action="shared_revision_submit", binding=original["binding"])
        self.assertEqual(response.json(), {"schema_version": 3, "code": "state_changed"})
        renewed = self.shared_revision().json()
        self.assertNotEqual(renewed["effects"]["schedule_fingerprint"], original["effects"]["schedule_fingerprint"])
        wrong_pdf = self.shared_revision(action="shared_revision_submit", binding=renewed["binding"], body=PDF)
        self.assertEqual(wrong_pdf.json(), {"schema_version": 3, "code": "state_changed"})
        third = SessionFactory(group=self.group, meeting=self.session.meeting)
        third.presentations.create(document_id=self.state["document"]["id"], rev="00")
        response = self.shared_revision(action="shared_revision_submit", binding=renewed["binding"])
        self.assertEqual(response.json(), {"schema_version": 3, "code": "state_changed"})
        self.assertFalse(list(self.directory.rglob("*-01.*")))

    def test_bindings_and_explicit_scope_are_separate(self):
        preview = self.shared_revision().json()
        response = self.upload(self.client, binding=preview["binding"])
        self.assertEqual(response.json(), {"schema_version": 1, "code": "invalid_input"})
        response = self.transition(action="transition_submit", binding=preview["binding"])
        self.assertEqual(response.json(), {"schema_version": 2, "code": "invalid_input"})
        for fields in ({"scope": "replace"}, {"apply_to_sessions": [self.peer.pk]},
                       {"name": "notes.txt", "body": TXT, "mime": "text/plain"}):
            self.assertEqual(self.shared_revision(**fields).json(),
                             {"schema_version": 3, "code": "unsupported_scope"})
        self.assertFalse(list(self.directory.rglob("*-01.*")))

    def test_storage_failure_keeps_all_links_prior_bytes_and_history(self):
        preview = self.shared_revision().json()
        with patch("ietf.meeting.minutes_guard.resolve_uploaded_material", side_effect=OSError("fixture failure")):
            response = self.shared_revision(action="shared_revision_submit", binding=preview["binding"])
        self.assertEqual(response.json(), {"schema_version": 3, "code": "storage_uncertain"})
        self.assertEqual(response.status_code, 503)
        self.assertEqual(self.client.get(self.route("state")).json()["state"], self.state)
        self.assertFalse(NewRevisionDocEvent.objects.filter(doc_id=self.state["document"]["id"], rev="01").exists())
        self.assertFalse(Blob.objects.filter(bucket="minutes", name=f'{self.state["canonical_name"]}-01.pdf').exists())
        self.assertFalse(list(self.directory.rglob("*-01.*")))


class GuardedMinutesTests(MinutesFixture, TestCase):
    def test_moving_the_official_slot_invalidates_v1_and_v2_previews(self):
        original = self.create_txt()
        txt = {"name": "notes.txt", "body": TXT, "mime": "text/plain"}
        same_format = self.preview(**txt)
        transition = self.transition().json()
        slot = self.session.official_timeslotassignment().timeslot
        TimeSlot.objects.filter(pk=slot.pk).update(time=slot.time + timedelta(minutes=30))
        self.assertEqual(self.client.get(self.route("state")).json()["state"], original)
        response = self.upload(self.client, binding=same_format["binding"], **txt)
        self.assertEqual(response.json(), {"schema_version": 1, "code": "state_changed"})
        response = self.transition(action="transition_submit", binding=transition["binding"])
        self.assertEqual(response.json(), {"schema_version": 2, "code": "state_changed"})
        self.assertFalse(list(self.directory.rglob("*-01.*")))

    def test_creation_refuses_a_different_native_destination(self):
        reviewed = self.preview()
        unexpected = f'{reviewed["state"]["canonical_name"]}-unreviewed'
        with patch("ietf.meeting.utils.material_document_name", return_value=(unexpected, "Unreviewed")):
            result = self.upload(self.client, binding=reviewed["binding"])
        self.assertEqual(result.json(), {"schema_version": 1, "code": "state_changed"})
        self.assertFalse(Document.objects.filter(name__startswith=reviewed["state"]["canonical_name"]).exists())
        self.assertFalse(Path(self.session.meeting.get_materials_path()).exists())

    def test_exact_native_formats_and_same_name_revision(self):
        formats = (
            ("notes.html", "text/html", b"\xef\xbb\xbf" + HTML),
            ("notes.htm", "text/html", HTML),
            ("notes.md", "text/markdown", b"# Fictional minutes\n\nAn action was agreed.\n"),
            ("notes.txt", "text/plain", TXT),
            ("notes.pdf", "application/pdf", Path("ietf/meeting/test_procmat.pdf").read_bytes()),
        )
        for index, (name, mime, body) in enumerate(formats, start=2):
            with self.subTest(name=name):
                target = self.make_session(index)
                request = {"session": target, "name": name, "mime": mime, "body": body}
                old = self.client.get(self.route("state", target)).json()["state"]
                preview = self.preview(**request)
                self.assertEqual(preview["state"], old)
                self.assertEqual(preview["source"]["sha256"], hashlib.sha256(body).hexdigest())
                self.assertFalse(Document.objects.filter(name=old["canonical_name"]).exists())
                self.assertFalse(Path(target.meeting.get_materials_path()).exists())
                if name.endswith((".html", ".htm")):
                    self.assertNotEqual(preview["normalized"]["sha256"], preview["source"]["sha256"])
                result = self.upload(self.client, binding=preview["binding"], **request)
                self.assertEqual(result.status_code, 201, result.content[:250])
                first = result.json()["state"]
                self.assertEqual(first["document"]["revision_actor_id"], str(self.actor.pk))
                self.assertEqual(first, self.client.get(self.route("state", target)).json()["state"])
                original = self.check_download(first, preview["normalized"])
                if name.endswith((".html", ".htm")):
                    self.assertEqual(original["Content-Security-Policy"], "sandbox")
                    negotiated = self.client.get(first["document"]["download_route"].rsplit(".", 1)[0],
                                                 HTTP_ACCEPT="text/html")
                    self.assertEqual(negotiated.content, original.content)
                fresh = self.preview(**request)
                revised = self.upload(self.client, binding=fresh["binding"], **request)
                self.assertEqual(revised.status_code, 200)
                current = revised.json()["state"]
                self.assertEqual(current["document"]["revision"], "01")
                self.assertEqual(first["document"]["id"], current["document"]["id"])
                self.assertNotEqual(first["document"]["revision_event_id"], current["document"]["revision_event_id"])
                self.assertEqual(first["links"][0]["id"], current["links"][0]["id"])
                self.check_download(current, fresh["normalized"])
                self.check_download(first, preview["normalized"])

    def test_permission_csrf_and_bound_actor_input_and_validator(self):
        anonymous = Client()
        self.assertEqual(anonymous.get(self.route("state")).status_code, 403)
        self.assertEqual(self.client.get(self.route("state").replace(self.session.meeting.number, "interim-wrong")).status_code, 403)
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.actor.user)
        self.assertEqual(self.upload(csrf_client, action="preview").status_code, 403)
        reviewed = self.preview()
        self.assertEqual(self.upload(csrf_client, binding=reviewed["binding"]).status_code, 403)
        other = PersonFactory()
        RoleFactory(group=self.group, name_id="chair", person=other)
        other_client = Client()
        other_client.force_login(other.user)
        self.assertEqual(self.upload(other_client, binding=reviewed["binding"]).json()["code"], "state_changed")
        self.assertEqual(self.upload(self.client, body=HTML.replace(b"update", b"changes"),
                                     binding=reviewed["binding"]).json()["code"], "state_changed")
        self.assertEqual(self.upload(self.client, mime="text/plain", binding=reviewed["binding"]).json()["code"], "invalid_input")
        with patch("ietf.meeting.minutes_guard.validator_id", return_value="different-validator"):
            self.assertEqual(self.upload(self.client, binding=reviewed["binding"]).json()["code"], "state_changed")
        with patch("django.core.signing.time.time", return_value=4_000_000_000):
            self.assertEqual(self.upload(self.client, binding=reviewed["binding"]).json()["code"], "preview_expired")
        self.assertFalse(Document.objects.filter(name=reviewed["state"]["canonical_name"]).exists())
        self.assertFalse(Path(self.session.meeting.get_materials_path()).exists())

    def test_positive_csrf_and_origin_binding(self):
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.actor.user)
        form = csrf_client.get(self.route())
        self.assertEqual(form.status_code, 200)
        csrf = csrf_client.cookies["csrftoken"].value
        preview = self.upload(csrf_client, action="preview", csrfmiddlewaretoken=csrf)
        self.assertEqual(preview.status_code, 200)
        fields = {"binding": preview.json()["binding"], "csrfmiddlewaretoken": csrf}
        with override_settings(IDTRACKER_BASE_URL="http://other.example.test"):
            self.assertEqual(self.upload(csrf_client, **fields).status_code, 403)
        self.assertEqual(self.upload(csrf_client, **fields).status_code, 201)

    def test_shared_replace_transition_and_stale_ordinary_upload_are_refused(self):
        reviewed = self.preview()
        self.assertEqual(self.upload(self.client, scope="replace", action="preview").json()["code"], "unsupported_scope")
        ordinary = self.upload(self.client)
        self.assertEqual(ordinary.status_code, 302, ordinary.content[:250])
        stale = self.upload(self.client, binding=reviewed["binding"])
        self.assertEqual(stale.status_code, 409)
        self.assertEqual(stale.json()["code"], "state_changed")
        self.assertEqual(self.upload(self.client, name="notes.txt", mime="text/plain",
                                     body=TXT, action="preview").json()["code"], "unsupported_scope")
        standalone = self.preview()
        doc = self.session.minutes()
        other = SessionFactory(group=self.group, meeting=self.session.meeting)
        SessionPresentation.objects.create(session=other, document=doc, rev="00")
        self.assertEqual(self.upload(self.client, action="preview").json()["code"], "unsupported_scope")
        self.assertEqual(self.upload(self.client, binding=standalone["binding"]).json()["code"], "state_changed")
        doc.refresh_from_db()
        self.assertEqual(doc.rev, "00")
        self.assertEqual(doc.history_set.count(), 1)

    def test_storage_failure_rolls_back_guarded_revision(self):
        reviewed = self.preview()
        first = self.upload(self.client, binding=reviewed["binding"]).json()["state"]
        self.assertEqual(first["document"]["revision"], "00")
        new = self.preview()
        self.client.raise_request_exception = False
        with patch("ietf.meeting.minutes_guard.resolve_uploaded_material", side_effect=OSError("fictional storage failure")):
            result = self.upload(self.client, binding=new["binding"])
        self.assertEqual(result.status_code, 503)
        self.assertEqual(self.client.get(self.route("state")).json()["state"], first)
        self.assertFalse(Blob.objects.filter(bucket="minutes", name=f"{first['canonical_name']}-01.htm").exists())
        self.assertFalse(list(self.directory.rglob("*-01.htm")))
        self.check_download(first, reviewed["normalized"])


class GuardedMinutesTransitionTests(MinutesFixture, TestCase):
    def test_versioned_transition_keeps_identity_and_updates_warm_current_route(self):
        before = self.create_txt()
        prior = before["document"]
        latest = prior["download_route"].rsplit("-00.txt", 1)[0]
        self.assertEqual(self.client.get(latest).content, TXT)
        v1 = self.transition(action="preview")
        self.assertEqual(v1.json(), {"schema_version": 1, "code": "unsupported_scope"})
        result = self.transition()
        self.assertEqual(result.status_code, 200, result.content[:250])
        review = result.json()
        effects = review["effects"]
        self.assertEqual(review["schema_version"], 2)
        self.assertEqual(review["operation"], "txt_to_pdf")
        self.assertEqual(review["state"], before)
        self.assertEqual(effects, {
            "document_id": prior["id"], "link_id": before["links"][0]["id"],
            "next_revision": "01", "revision_event_type": "new_revision", "actor_id": before["actor_id"],
            "previous_download_route": prior["download_route"], "new_download_route": f"{latest}-01.pdf",
            "current_download_route": latest, "storage_profile": "local-filesystem+blobdb",
            "destination_absent": True, "session_status": "sched",
        })
        self.assertEqual(review["source"]["sha256"], review["normalized"]["sha256"])
        self.assertEqual(review["source"]["bytes"], review["normalized"]["bytes"])
        self.assertEqual(review["normalized"]["media_type"], "application/pdf")
        self.assertFalse(Blob.objects.filter(bucket="minutes", name=f"{prior['name']}-01.pdf").exists())
        self.assertEqual(self.client.get(self.route("state")).json()["state"], before)

        missing = self.transition(action="transition_submit")
        self.assertEqual(missing.json(), {"schema_version": 2, "code": "invalid_input"})
        self.assertEqual(self.transition(action="", binding=review["binding"]).json(),
                         {"schema_version": 1, "code": "invalid_input"})
        legacy = self.preview(name="notes.txt", mime="text/plain", body=TXT)
        self.assertEqual(self.transition(action="transition_submit", binding=legacy["binding"]).json(),
                         {"schema_version": 2, "code": "invalid_input"})

        submitted = self.transition(action="transition_submit", binding=review["binding"])
        self.assertEqual(submitted.status_code, 200, submitted.content[:250])
        receipt = submitted.json()
        after = receipt["state"]
        self.assertEqual(set(receipt), {"schema_version", "code", "operation", "state", "effects"})
        self.assertEqual(receipt["schema_version"], 2)
        self.assertEqual(receipt["code"], "revised")
        self.assertEqual(receipt["operation"], "txt_to_pdf")
        self.assertEqual(receipt["effects"], effects)
        self.assertEqual(after, self.client.get(self.route("state")).json()["state"])
        self.assertEqual(after["document"]["id"], prior["id"])
        self.assertEqual(after["document"]["revision"], "01")
        self.assertNotEqual(after["document"]["revision_event_id"], prior["revision_event_id"])
        self.assertEqual(after["document"]["revision_actor_id"], before["actor_id"])
        self.assertEqual(after["links"], [{**before["links"][0], "revision": "01"}])
        self.assertEqual(self.check_download(after, review["normalized"]).content, PDF)
        self.assertEqual(self.check_download(before, prior["output"]).content, TXT)
        current = self.client.get(latest)
        self.assertEqual(current["Content-Type"], "application/pdf")
        self.assertEqual(current.content, PDF)
        self.assertIn("no-store", current["Cache-Control"])
        self.assertEqual(ResolvedMaterial.objects.get(name=prior["name"], meeting_number=self.session.meeting.number).blob,
                         f"{prior['name']}-01.pdf")

    def test_stale_wrong_file_and_occupied_destination_do_not_write(self):
        self.assertEqual(self.transition().json(), {"schema_version": 2, "code": "unsupported_scope"})
        original = self.create_txt()
        unauthorized = Client()
        self.assertEqual(self.transition(unauthorized).json(), {"schema_version": 2, "code": "forbidden"})
        wrong = self.transition(name="notes.txt", mime="text/plain", body=TXT)
        self.assertEqual(wrong.json(), {"schema_version": 2, "code": "unsupported_scope"})
        review = self.transition().json()
        submit = {"action": "transition_submit", "binding": review["binding"]}
        self.assertEqual(self.transition(**submit, body=PDF + b"\n% changed").json()["code"], "state_changed")
        with patch("django.core.signing.time.time", return_value=4_000_000_000):
            self.assertEqual(self.transition(**submit).json()["code"], "preview_expired")
        self.assertEqual(self.client.get(self.route("state")).json()["state"], original)
        stem = original["canonical_name"] + "-01"
        occupied = Path(self.session.meeting.get_materials_path()) / "minutes" / (stem + ".txt")
        occupied.write_bytes(b"occupied")
        self.assertEqual(self.transition(**submit).json(), {"schema_version": 2, "code": "state_changed"})
        self.assertEqual(occupied.read_bytes(), b"occupied")
        occupied.unlink()
        occupied_blob = Blob.objects.create(bucket="minutes", name=stem + ".md", content=b"occupied")
        self.assertEqual(self.transition(**submit).status_code, 409)
        self.assertEqual(bytes(Blob.objects.get(pk=occupied_blob.pk).content), b"occupied")
        occupied_blob.delete()
        peer = SessionFactory(group=self.group, meeting=self.session.meeting)
        link = SessionPresentation.objects.create(session=peer, document=self.session.minutes(), rev="00")
        self.assertEqual(self.transition(**submit).json()["code"], "state_changed")
        self.assertEqual(self.transition().json()["code"], "unsupported_scope")
        self.assertFalse(Blob.objects.filter(bucket="minutes", name=stem + ".pdf").exists())
        link.delete()
        self.assertEqual(self.client.get(self.route("state")).json()["state"], original)

    def test_external_route_and_missing_prior_blob_are_refused(self):
        original = self.create_txt()
        identity = original["document"]
        doc = Document.objects.filter(pk=identity["id"])
        doc.update(external_url="https://external.example.test/minutes.txt")
        self.assertEqual(self.transition().json(), {"schema_version": 2, "code": "unsupported_scope"})
        doc.update(external_url="")
        Blob.objects.get(bucket="minutes", name=f"{identity['name']}-00.txt").delete()
        self.assertEqual(self.transition().json(), {"schema_version": 2, "code": "unsupported_scope"})
        self.assertEqual(self.client.get(self.route("state")).json()["state"], original)

    def test_ordinary_txt_writer_makes_transition_stale_and_storage_failure_rolls_back(self):
        self.create_txt()
        before = self.transition().json()
        ordinary = self.upload(self.client, name="notes.txt", mime="text/plain", body=TXT + b"Ordinary notes.\n")
        self.assertEqual(ordinary.status_code, 302)
        winner = self.client.get(self.route("state")).json()["state"]
        self.assertEqual(winner["document"]["revision"], "01")
        self.assertEqual(self.transition(action="transition_submit", binding=before["binding"]).json()["code"],
                         "state_changed")
        reviewed = self.transition().json()
        with patch("ietf.meeting.minutes_guard.resolve_uploaded_material", side_effect=OSError("fixture failure")):
            failed = self.transition(action="transition_submit", binding=reviewed["binding"])
        self.assertEqual(failed.json(), {"schema_version": 2, "code": "storage_uncertain"})
        self.assertEqual(self.client.get(self.route("state")).json()["state"], winner)
        self.assertFalse(Blob.objects.filter(bucket="minutes", name=f"{winner['canonical_name']}-02.pdf").exists())
        self.assertFalse(list(self.directory.rglob("*-02.pdf")))


class GuardedMinutesRaceTests(MinutesFixture, TransactionTestCase):
    fixtures = ["names"]

    def test_shared_revision_commits_once_and_native_removal_invalidates_review(self):
        peer = self.shared_fixture()
        reviews = [(target, self.shared_revision(session=target).json()["binding"])
                   for target in (self.session, peer)]
        barrier = Barrier(2)

        def submit(target, binding):
            client = Client()
            client.force_login(self.actor.user)
            barrier.wait(timeout=10)
            return self.shared_revision(client, action="shared_revision_submit",
                                        binding=binding, session=target).status_code

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = [pool.submit(self.run_with_backend, Queue(), lambda target=target, binding=binding: submit(target, binding))
                       for target, binding in reviews]
            self.assertEqual(sorted(request.result(timeout=20) for request in results), [200, 409])
        document = Document.objects.get(pk=self.session.minutes().pk)
        self.assertEqual(document.rev, "01")
        self.assertEqual(NewRevisionDocEvent.objects.filter(doc=document, rev="01").count(), 1)
        self.assertEqual(list(document.presentations.values_list("rev", flat=True)), ["01", "01"])
        renewed = self.shared_revision().json()
        route = reverse("ietf.meeting.views.remove_sessionpresentation", kwargs={
            "num": peer.meeting.number, "session_id": peer.pk, "name": document.name,
        })
        self.assertEqual(self.client.post(route).status_code, 302)
        response = self.shared_revision(action="shared_revision_submit", binding=renewed["binding"])
        self.assertEqual(response.json(), {"schema_version": 3, "code": "state_changed"})
        self.assertEqual(document.presentations.get().session_id, self.session.pk)
        self.assertFalse(list(self.directory.rglob("*-02.*")))

    def run_with_backend(self, backend, action):
        close_old_connections()
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT pg_backend_pid()")
                backend.put(cursor.fetchone()[0])
            return action()
        finally:
            connections.close_all()

    def blocked_on_database(self, pid, result):
        deadline = monotonic() + 10
        while monotonic() < deadline:
            with connection.cursor() as cursor:
                cursor.execute("SELECT pg_blocking_pids(%s)", [pid])
                if cursor.fetchone()[0]:
                    return True
            if result.done():
                return False
            sleep(0.025)
        self.fail("Concurrent native request neither finished nor waited on a PostgreSQL lock")

    def test_minutes_removal_waits_for_meeting_lock_and_invalidates_preview(self):
        original = self.create_txt()
        reviewed = self.transition().json()
        route = reverse("ietf.meeting.views.remove_sessionpresentation", kwargs={
            "num": self.session.meeting.number, "session_id": self.session.pk, "name": original["canonical_name"],
        })
        backend = Queue()

        def remove():
            client = Client()
            client.force_login(self.actor.user)
            return client.post(route).status_code

        with ThreadPoolExecutor(max_workers=1) as pool:
            with transaction.atomic():
                minutes_guard.lock_minutes_meeting(self.session.meeting_id)
                pending = pool.submit(self.run_with_backend, backend, remove)
                blocked = self.blocked_on_database(backend.get(timeout=10), pending)
            self.assertEqual(pending.result(timeout=15), 302)
        self.assertTrue(blocked, "Ordinary Minutes removal committed while the meeting lock was held")
        refused = self.transition(action="transition_submit", binding=reviewed["binding"])
        self.assertEqual(refused.json(), {"schema_version": 2, "code": "state_changed"})
        self.assertEqual(Document.objects.get(pk=original["document"]["id"]).rev, "00")
        self.assertFalse(SessionPresentation.objects.filter(pk=original["links"][0]["id"]).exists())

    def test_official_assignment_cannot_disappear_after_guarded_review(self):
        original = self.create_txt()
        reviewed = self.transition().json()
        assignment_id = self.session.official_timeslotassignment().pk
        validated = Event()
        release = Event()
        backend = Queue()
        native_review = minutes_guard.reviewed_upload

        def pause_writer(*args, **kwargs):
            result = native_review(*args, **kwargs)
            validated.set()
            if not release.wait(timeout=20):
                raise AssertionError("Guarded writer was not released")
            return result

        def submit():
            client = Client()
            client.force_login(self.actor.user)
            return self.transition(client, action="transition_submit", binding=reviewed["binding"]).status_code

        def unschedule():
            return SchedTimeSessAssignment.objects.filter(pk=assignment_id).delete()[0]

        with ThreadPoolExecutor(max_workers=2) as pool, patch(
            "ietf.meeting.minutes_guard.reviewed_upload", side_effect=pause_writer
        ):
            writer = pool.submit(self.run_with_backend, Queue(), submit)
            try:
                self.assertTrue(validated.wait(timeout=10))
                pending = pool.submit(self.run_with_backend, backend, unschedule)
                blocked = self.blocked_on_database(backend.get(timeout=10), pending)
            finally:
                release.set()
            self.assertEqual(writer.result(timeout=15), 200)
            self.assertEqual(pending.result(timeout=15), 1)
        self.assertTrue(blocked, "Official assignment disappeared after review but before native commit")
        self.assertEqual(Document.objects.get(pk=original["document"]["id"]).rev, "01")

    def test_cancellation_waits_on_locked_session_and_invalidates_preview(self):
        original = self.create_txt()
        reviewed = self.transition().json()
        backend = Queue()

        def cancel():
            return SchedulingEvent.objects.create(
                session_id=self.session.pk, by_id=self.actor.pk, status_id="canceled",
            ).pk

        with ThreadPoolExecutor(max_workers=1) as pool:
            with transaction.atomic():
                Session.objects.select_for_update().get(pk=self.session.pk)
                pending = pool.submit(self.run_with_backend, backend, cancel)
                blocked = self.blocked_on_database(backend.get(timeout=10), pending)
            self.assertIsNotNone(pending.result(timeout=15))
        self.assertTrue(blocked, "Cancellation committed while its session row was locked")
        refused = self.transition(action="transition_submit", binding=reviewed["binding"])
        self.assertEqual(refused.json(), {"schema_version": 2, "code": "forbidden"})
        self.assertEqual(Document.objects.get(pk=original["document"]["id"]).rev, "00")

    def test_guarded_attempts_and_ordinary_writer_use_the_same_lock(self):
        first = self.preview()
        barrier = Barrier(2)

        def submit(binding, gate=None, body=HTML):
            close_old_connections()
            try:
                client = Client()
                client.force_login(self.actor.user)
                if gate is not None:
                    gate.wait(timeout=10)
                result = self.upload(client, binding=binding, body=body)
                return result.status_code
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            pending = [pool.submit(submit, first["binding"], barrier) for _ in range(2)]
            self.assertEqual(sorted(job.result(timeout=20) for job in pending), [201, 409])
        reviewed = self.preview()
        guard_barrier = Barrier(2)
        ordinary_body = HTML.replace(b"update", b"ordinary change")
        with ThreadPoolExecutor(max_workers=2) as pool:
            guarded = pool.submit(submit, reviewed["binding"], guard_barrier)
            ordinary = pool.submit(submit, None, guard_barrier, ordinary_body)
            self.assertEqual(ordinary.result(timeout=20), 302)
            guarded_status = guarded.result(timeout=20)
        self.assertIn(guarded_status, (200, 409))
        state = self.client.get(self.route("state")).json()["state"]
        self.assertEqual(state["document"]["revision"], "02" if guarded_status == 200 else "01")
        self.assertEqual(len(state["links"]), 1)
        material = self.check_download(state, state["document"]["output"])
        self.assertIn(b"ordinary change", material.content)

    def test_only_one_transition_can_use_the_same_txt_review(self):
        original = self.create_txt()
        reviewed = self.transition().json()
        gate = Barrier(2)

        def submit():
            close_old_connections()
            try:
                client = Client()
                client.force_login(self.actor.user)
                gate.wait(timeout=10)
                return self.transition(client, action="transition_submit", binding=reviewed["binding"]).status_code
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            pending = [pool.submit(submit) for _ in range(2)]
            self.assertEqual(sorted(job.result(timeout=20) for job in pending), [200, 409])
        final = self.client.get(self.route("state")).json()["state"]
        self.assertEqual(final["document"]["revision"], "01")
        self.assertEqual(final["document"]["id"], original["document"]["id"])
        self.assertEqual(final["links"][0]["id"], original["links"][0]["id"])
        self.check_download(original, original["document"]["output"])
        self.check_download(final, final["document"]["output"])
