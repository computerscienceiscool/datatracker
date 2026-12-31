"""Native exact-record correction, history and stale-write regressions."""
import datetime
import json
from unittest.mock import patch

from django.test import Client
from django.urls import reverse

from ietf.doc.models import DocHistory
from ietf.group.factories import GroupFactory, RoleFactory
from ietf.meeting.factories import SessionFactory
from ietf.meeting.models import SessionPresentation
from ietf.meeting.recording_views import CORRECTION_PREFIX
from ietf.meeting.utils import create_recording
from ietf.person.factories import PersonFactory
from ietf.utils.test_utils import TestCase
from ietf.utils.timezone import date_today


class RecordingCorrectionTests(TestCase):
    def setUp(self):
        super().setUp()
        mail = patch("ietf.utils.mail.send_smtp")
        mail.start()
        self.addCleanup(mail.stop)
        self.group = GroupFactory(type_id="wg", state_id="active", acronym="recordcorrect")
        self.person = PersonFactory(name="Fictional recording corrector")
        self.role = RoleFactory(name_id="chair", group=self.group, person=self.person)
        self.session = self.make_session("mcp-correction")
        self.doc = create_recording(self.session, "https://media.invalid/before.mp4", title="Before", user=self.person)
        self.client = Client(enforce_csrf_checks=True)
        self.client.force_login(self.person.user)

    def make_session(self, number, **kw):
        return SessionFactory(group=self.group, meeting__type_id="interim", meeting__number=number,
            meeting__date=date_today(datetime.UTC)-datetime.timedelta(days=1), meeting__days=1, **kw)

    def route(self, session=None, doc=None, number=None):
        session = session or self.session
        return reverse("ietf.meeting.recording_views.edit_recording", kwargs={
            "num": number or session.meeting.number, "session_id": session.pk,
            "document_id": (doc or self.doc).pk,
        })

    def data(self):
        response = self.client.get(self.route())
        self.assertEqual(response.status_code, 200)
        data = dict(response.context["form"].initial)
        data.update(title="After & chapter", url="https://media.invalid/after.mp4?chapter=2", csrfmiddlewaretoken=self.client.cookies["csrftoken"].value)
        return data

    def test_changes_exact_record_preserving_ids_revision_and_old_history(self):
        sp = self.doc.presentations.get()
        data = self.data()
        self.assertEqual(self.client.post(self.route(), data).status_code, 302)
        self.doc.refresh_from_db();sp.refresh_from_db()
        self.assertEqual((self.doc.title, self.doc.external_url), (data["title"], data["url"]))
        self.assertEqual((self.doc.rev, sp.rev, sp.document_id), ("00", "00", self.doc.pk))
        event = self.doc.docevent_set.get(type="changed_document")
        self.assertEqual(event.by, self.person)
        payload = json.loads(event.desc.removeprefix(CORRECTION_PREFIX))
        self.assertEqual(payload["document_id"], str(self.doc.pk))
        self.assertEqual(payload["before"]["title"], "Before")
        self.assertTrue(DocHistory.objects.filter(name=self.doc.name, title="Before", external_url="https://media.invalid/before.mp4").exists())
        self.assertTrue(DocHistory.objects.filter(name=self.doc.name, title=data["title"]).exists())

    def test_stale_and_repeated_posts_conflict_without_another_event(self):
        data = self.data()
        self.assertEqual(self.client.post(self.route(), data).status_code, 302)
        self.assertEqual(self.client.post(self.route(), data).status_code, 409)
        self.assertEqual(self.doc.docevent_set.filter(type="changed_document").count(), 1)

    def test_other_history_change_invalidates_review(self):
        data = self.data()
        self.doc.docevent_set.create(type="added_comment", by=self.person, rev=self.doc.rev, desc="Later discussion")
        self.assertEqual(self.client.post(self.route(), data).status_code, 409)
        self.doc.refresh_from_db();self.assertEqual(self.doc.title, "Before")

    def test_association_revision_race_conflicts_and_null_is_preserved(self):
        data = self.data()
        self.doc.presentations.update(rev=None)
        self.assertEqual(self.client.post(self.route(), data).status_code, 409)
        self.assertFalse(self.doc.docevent_set.filter(type="changed_document").exists())
        self.assertEqual(self.client.post(self.route(), self.data()).status_code, 302)
        self.assertIsNone(self.doc.presentations.get().rev)
        payload = json.loads(self.doc.docevent_set.get(type="changed_document").desc.removeprefix(CORRECTION_PREFIX))
        self.assertIsNone(payload["association_revision"])

    def test_shared_record_refused(self):
        other = SessionFactory(group=self.group, meeting=self.session.meeting)
        SessionPresentation.objects.create(session=other, document=self.doc, rev=None)
        self.assertEqual(self.client.get(self.route()).status_code, 403)

    def test_foreign_owned_record_refused(self):
        other = GroupFactory(type_id="wg", state_id="active")
        other_session = SessionFactory(group=other, meeting=self.session.meeting)
        doc = create_recording(other_session, "https://media.invalid/foreign", user=self.person)
        doc.presentations.all().delete()
        SessionPresentation.objects.create(session=self.session, document=doc, rev="00")
        self.assertEqual(self.client.get(self.route(doc=doc)).status_code, 403)

    def test_wrong_meeting_and_unlinked_document_refused(self):
        self.assertEqual(self.client.get(self.route(number="mcp-wrong")).status_code, 404)
        other = self.make_session("mcp-other")
        self.assertEqual(self.client.get(self.route(session=other)).status_code, 404)

    def test_revoked_role_refused(self):
        data = self.data();self.role.delete()
        self.assertEqual(self.client.post(self.route(), data).status_code, 403)

    def test_csrf_and_hidden_state_required(self):
        data = self.data();del data["csrfmiddlewaretoken"]
        self.assertEqual(self.client.post(self.route(), data).status_code, 403)
        data = self.data();del data["expected_event_id"]
        self.assertEqual(self.client.post(self.route(), data).status_code, 400)

    def test_invalid_url_and_noop_do_not_write_history(self):
        data = self.data();data["url"] = "https://user:pass@media.invalid/a"
        self.assertEqual(self.client.post(self.route(), data).status_code, 400)
        data = self.data();data.update(title="Before", url="https://media.invalid/before.mp4")
        self.assertEqual(self.client.post(self.route(), data).status_code, 400)
        self.assertFalse(self.doc.docevent_set.filter(type="changed_document").exists())

    def test_inactive_cutoff_and_unscheduled_gates(self):
        for label,kw in [("cancel", {"status_id":"canceled"}), ("cutoff", {"meeting__submission_correction_day_offset":0}), ("unscheduled", {"add_to_schedule":False})]:
            with self.subTest(label=label):
                s = self.make_session("mcp-"+label, **kw)
                doc = create_recording(s, "https://media.invalid/"+label, user=self.person) if label!="unscheduled" else self.doc
                if label=="unscheduled":
                    self.doc.presentations.all().delete();SessionPresentation.objects.create(session=s, document=self.doc, rev="00")
                self.assertEqual(self.client.get(self.route(session=s, doc=doc)).status_code, 403 if label=="cancel" else 404)
