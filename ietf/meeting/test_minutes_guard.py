import hashlib
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path
from threading import Barrier
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import close_old_connections, connections
from django.test import Client, TestCase, TransactionTestCase, override_settings
from django.urls import reverse

from ietf.blobdb.models import Blob
from ietf.doc.models import Document, StoredObject
from ietf.group.factories import GroupFactory, RoleFactory
from ietf.meeting.factories import MeetingFactory, SessionFactory
from ietf.meeting.minutes_guard import PREVIEW_HEADER
from ietf.meeting.models import SessionPresentation
from ietf.person.factories import PersonFactory


HTML = b"<!doctype html><html><body><p>Review this update.</p><!-- private draft --></body></html>"
TXT = b"Minutes from the fictional meeting.\nThe group reached agreement.\n"


class MinutesFixture:
    def setUp(self):
        super().setUp()
        assets = tempfile.TemporaryDirectory()
        self.addCleanup(assets.cleanup)
        self.directory = Path(assets.name)
        self.enterContext(override_settings(
            AGENDA_PATH=str(self.directory), ALLOWED_HOSTS=["testserver"],
            IDTRACKER_BASE_URL="http://testserver", MEETING_MATERIALS_SERVE_LOCALLY=True,
            ENABLE_BLOBSTORAGE=True, BLOBDB_REPLICATION={"ENABLED": False},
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


class GuardedMinutesTests(MinutesFixture, TestCase):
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


class GuardedMinutesRaceTests(MinutesFixture, TransactionTestCase):
    fixtures = ["names"]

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
