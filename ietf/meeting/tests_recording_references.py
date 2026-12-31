"""Recording-reference validation and account-based creation regressions."""
import datetime
from unittest.mock import patch

from django.test import Client, SimpleTestCase
from django.urls import reverse

from ietf.doc.models import Document
from ietf.group.factories import GroupFactory, RoleFactory
from ietf.group.models import Group, Role
from ietf.meeting.factories import SessionFactory
from ietf.meeting.views import SessionRecordingsForm
from ietf.person.factories import PersonFactory
from ietf.utils.test_utils import TestCase
from ietf.utils.timezone import date_today


class RecordingReferenceFormTests(SimpleTestCase):
    def form(self, url, title="Fictional recording"):
        return SessionRecordingsForm({"title": title, "url": url})

    def test_accepts_explicit_http_and_https(self):
        for url in (
            "https://www.youtube.com/watch?v=00000000001",
            "https://media.invalid/recording.mp4",
            "http://127.0.0.1:9/recording.webm",
            "https://media.invalid/recording.mp4?version=2#t=5",
        ):
            with self.subTest(url=url):
                self.assertTrue(self.form(url).is_valid())

    def test_rejects_disallowed_schemes_credentials_and_controls(self):
        for url in (
            "ftp://media.invalid/recording.mp4",
            "javascript:alert(1)",
            "data:video/mp4;base64,AAAA",
            "//media.invalid/recording.mp4",
            "media.invalid/recording.mp4",
            "https://person@media.invalid/recording.mp4",
            "https://person:fictional@media.invalid/recording.mp4",
            "https://@media.invalid/recording.mp4",
            "\nhttps://media.invalid/recording.mp4",
            "https://media.invalid/recording.mp4\t",
            "https://media.invalid/recording.mp4?x=%0d%0a",
            "https://media.invalid/recording.mp4?x=%00",
            "https://media.invalid/recording.mp4?x=%7f",
        ):
            with self.subTest(url=url):
                self.assertFalse(self.form(url).is_valid())

    def test_storage_and_title_boundaries(self):
        limit = Document._meta.get_field("external_url").max_length
        prefix = "https://media.invalid/"
        boundary = prefix + "x" * (limit - len(prefix))
        self.assertTrue(self.form(boundary).is_valid())
        self.assertFalse(self.form(boundary + "x").is_valid())
        self.assertFalse(self.form(boundary, title="x" * 256).is_valid())

    def test_prefixed_form_checks_the_original_value(self):
        form = SessionRecordingsForm(
            {"recording-title": "Fictional recording", "recording-url": "https://media.invalid/r.mp4\t"},
            prefix="recording",
        )
        self.assertFalse(form.is_valid())
        self.assertIn("url", form.errors)


class RecordingReferenceViewTests(TestCase):
    def setUp(self):
        super().setUp()
        self.mail = patch("ietf.utils.mail.send_smtp")
        self.mail.start()
        self.addCleanup(self.mail.stop)
        self.group = GroupFactory(type_id="wg", state_id="active", acronym="recordingproof")
        self.chair = PersonFactory(name="Fictional recording chair")
        RoleFactory(name_id="chair", group=self.group, person=self.chair)
        self.session = self.make_session("mcp-recording-reference")
        self.client = Client(enforce_csrf_checks=True)
        self.client.force_login(self.chair.user)

    def make_session(self, number, group=None, **kwargs):
        return SessionFactory(
            group=group or self.group,
            meeting__type_id="interim", meeting__number=number,
            meeting__date=date_today(datetime.UTC) - datetime.timedelta(days=1),
            meeting__days=1, **kwargs,
        )

    def route(self, session=None, number=None):
        session = session or self.session
        return reverse("ietf.meeting.views.add_session_recordings", kwargs={
            "session_id": session.pk, "num": number or session.meeting.number,
        })

    def post(self, session=None, client=None, number=None, title="Fictional recording", url="https://media.invalid/r.mp4"):
        client = client or self.client
        client.cookies["csrftoken"] = "f" * 32
        return client.post(self.route(session, number), {"title": title, "url": url}, HTTP_X_CSRFTOKEN="f" * 32)

    def test_account_login_creates_exact_reference_with_actor(self):
        self.client.logout()
        self.chair.user.set_password("fictional-recording-password")
        self.chair.user.save()
        self.assertTrue(self.client.login(username=self.chair.user.username, password="fictional-recording-password"))
        self.assertContains(self.client.get(self.route()), "HTTP or HTTPS")
        self.assertEqual(self.post().status_code, 302)
        recording = self.session.materials.get(type_id="recording")
        self.assertEqual(recording.external_url, "https://media.invalid/r.mp4")
        self.assertEqual(recording.title, "Fictional recording")
        self.assertEqual(recording.rev, "00")
        self.assertEqual(recording.presentations.count(), 1)
        self.assertEqual(recording.presentations.get().session_id, self.session.pk)
        self.assertTrue(recording.docevent_set.filter(type="new_revision", by=self.chair).exists())

    def test_csrf_is_required(self):
        self.client.cookies["csrftoken"] = "f" * 32
        response = self.client.post(self.route(), {"title": "Missing CSRF", "url": "https://media.invalid/r.mp4"})
        self.assertEqual(response.status_code, 403)
        self.assertFalse(self.session.materials.filter(type_id="recording").exists())

    def test_anonymous_outsider_and_other_group_are_denied(self):
        outsider = Client(enforce_csrf_checks=True)
        outsider.force_login(PersonFactory().user)
        other = GroupFactory(type_id="wg", state_id="active")
        foreign = self.make_session("mcp-recording-foreign", group=other)
        before = Document.objects.count()
        for client, session in (
            (Client(enforce_csrf_checks=True), self.session),
            (outsider, self.session), (self.client, foreign),
        ):
            with self.subTest(authenticated=bool(client.session.get("_auth_user_id")), session=session.pk):
                self.assertEqual(self.post(session=session, client=client).status_code, 403)
        self.assertEqual(Document.objects.count(), before)

    def test_meeting_number_must_match_for_get_and_post(self):
        wrong = "mcp-wrong-recording-meeting"
        before = Document.objects.count()
        self.assertEqual(self.client.get(self.route(number=wrong)).status_code, 404)
        self.assertEqual(self.post(number=wrong).status_code, 404)
        self.assertEqual(Document.objects.count(), before)

    def test_canceled_session_is_refused(self):
        session = self.make_session("mcp-recording-canceled", status_id="canceled")
        self.assertEqual(self.post(session=session).status_code, 403)
        self.assertFalse(session.materials.filter(type_id="recording").exists())

    def test_cutoff_preserves_secretariat_exception(self):
        session = self.make_session("mcp-recording-cutoff", meeting__submission_correction_day_offset=0)
        self.assertTrue(session.is_material_submission_cutoff())
        self.assertEqual(self.post(session=session).status_code, 404)
        secretary = PersonFactory()
        RoleFactory(name_id="secr", group=Group.objects.get(acronym="secretariat"), person=secretary)
        self.client.force_login(secretary.user)
        self.assertEqual(self.post(session=session).status_code, 302)
        recording = session.materials.get(type_id="recording")
        self.assertTrue(recording.docevent_set.filter(type="new_revision", by=secretary).exists())

    def test_unscheduled_session_returns_404_without_creating(self):
        session = self.make_session("mcp-recording-unscheduled", add_to_schedule=False)
        before = Document.objects.count()
        self.assertEqual(self.post(session=session).status_code, 404)
        self.assertEqual(Document.objects.count(), before)

    def test_invalid_url_does_not_create_a_recording(self):
        before = Document.objects.count()
        self.assertEqual(self.post(url="https://u:p@media.invalid/r.mp4").status_code, 200)
        self.assertEqual(Document.objects.count(), before)

    def test_multiple_and_repeated_creates_do_not_replace_existing(self):
        self.assertEqual(self.post(title="Deck A").status_code, 302)
        first = self.session.materials.get(type_id="recording")
        self.assertEqual(self.post(title="Deck B", url="https://media.invalid/b.mp4").status_code, 302)
        self.assertEqual(self.post(title="Deck A").status_code, 302)
        first.refresh_from_db()
        self.assertEqual(first.external_url, "https://media.invalid/r.mp4")
        self.assertEqual(first.title, "Deck A")
        self.assertEqual(self.session.materials.filter(type_id="recording").count(), 3)

    def test_revoked_group_role_is_rechecked_on_post(self):
        self.assertEqual(self.client.get(self.route()).status_code, 200)
        Role.objects.filter(person=self.chair, group=self.group, name_id="chair").delete()
        self.assertEqual(self.post().status_code, 403)
        self.assertFalse(self.session.materials.filter(type_id="recording").exists())

    def test_creation_does_not_fetch_media(self):
        with patch("urllib.request.urlopen", side_effect=AssertionError("Media fetch is out of scope")) as fetch:
            self.assertEqual(self.post().status_code, 302)
        self.assertEqual(fetch.call_count, 0)
        self.assertEqual(self.requests_mock.call_count, 0)
