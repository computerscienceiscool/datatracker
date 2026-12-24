"""Session notepad navigation reuses the existing collaborative access checks."""
import datetime

from django.test import override_settings
from django.urls import reverse
from pyquery import PyQuery

from ietf.doc.models import Document
from ietf.group.factories import GroupFactory, RoleFactory
from ietf.meeting.factories import SessionFactory, SessionPresentationFactory
from ietf.meeting.models import GridEditorMinutesMapping
from ietf.person.factories import PersonFactory
from ietf.utils.test_utils import TestCase
from ietf.utils.timezone import date_today


@override_settings(
    GRID_EDITOR_BASE_URL="https://editor.example",
    GRID_EDITOR_AUTHORIZED_ROLES={
        "import": ("WG Chair",), "open": ("WG Chair",),
        "freeze": ("WG Chair",), "list": ("WG Chair",),
        "export": ("WG Chair",),
    },
    ALLOWED_HOSTS=["testserver", "localhost", "vesta.example"],
)
class CollaborativeNotesNavigationTests(TestCase):
    def setUp(self):
        super().setUp()
        self.group = GroupFactory(type_id="wg", state_id="active")
        self.chair = PersonFactory()
        RoleFactory(name_id="chair", group=self.group, person=self.chair)
        self.session = self.make_session(-7)
        self.minutes = SessionPresentationFactory(
            session=self.session, document__type_id="minutes", document__group=self.group,
            document__title="JJ Notepad Navigation Minutes").document

    def make_session(self, offset):
        return SessionFactory(group=self.group, meeting__type_id="interim",
                              meeting__date=date_today() + datetime.timedelta(days=offset))

    def session_path(self, session=None):
        session = session or self.session
        return reverse("ietf.meeting.views.session_details", kwargs={
            "num": session.meeting.number, "acronym": session.group.acronym})

    def workspace_path(self, minutes=None):
        return reverse("ietf.meeting.grid_editor_views.collaborative_minutes", kwargs={
            "minutes_id": (minutes or self.minutes).pk})

    def assert_no_ietf_notepad(self, response):
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(PyQuery(response.content)('a[href^="https://notes.ietf.org/"]')), 0)

    def test_chair_notepad_targets_exact_minutes_before_and_after_meeting(self):
        self.client.force_login(self.chair.user)
        future = self.make_session(7)
        future_minutes = SessionPresentationFactory(
            session=future, document__type_id="minutes", document__group=self.group).document
        for session, minutes, section in (
                (self.session, self.minutes, "notes_and_recordings"),
                (future, future_minutes, "meeting_tools")):
            for host in ("localhost:8000", "vesta.example:3050"):
                with self.subTest(session=session.pk, host=host):
                    response = self.client.get(self.session_path(session), HTTP_HOST=host)
                    self.assert_no_ietf_notepad(response)
                    link = PyQuery(response.content)(f'table#{section}_{session.pk} a.collaborative-notes-link')
                    self.assertEqual(len(link), 1)
                    self.assertEqual(link.attr("href"), self.workspace_path(minutes))
                    self.assertIn("Notepad for note-takers", link.text())
                    workspace = self.client.get(link.attr("href"), HTTP_HOST=host)
                    self.assertEqual(workspace.status_code, 200)
                    self.assertContains(workspace, minutes.title)

    def test_anonymous_reader_has_minutes_but_no_editor_link(self):
        response = self.client.get(self.session_path())
        self.assert_no_ietf_notepad(response)
        page = PyQuery(response.content)
        self.assertEqual(len(page("a.collaborative-notes-link")), 0)
        minutes_path = reverse("ietf.doc.views_doc.document_main", kwargs={"name": self.minutes.name})
        self.assertGreater(len(page(f'a[href="{minutes_path}"]')), 0)
        self.assertEqual(self.client.get(self.workspace_path()).status_code, 302)

    def test_other_groups_chair_is_denied(self):
        outsider = PersonFactory()
        RoleFactory(name_id="chair", person=outsider, group__type_id="wg")
        self.client.force_login(outsider.user)
        response = self.client.get(self.session_path())
        self.assert_no_ietf_notepad(response)
        self.assertEqual(len(PyQuery(response.content)("a.collaborative-notes-link")), 0)
        self.assertEqual(self.client.get(self.workspace_path()).status_code, 403)

    def test_unprivileged_signed_in_participant_is_denied(self):
        participant = PersonFactory()
        self.client.force_login(participant.user)
        response = self.client.get(self.session_path())
        self.assert_no_ietf_notepad(response)
        self.assertEqual(len(PyQuery(response.content)("a.collaborative-notes-link")), 0)
        self.assertEqual(self.client.get(self.workspace_path()).status_code, 403)

    def test_missing_minutes_show_setup_status_without_creating_records(self):
        self.client.force_login(self.chair.user)
        session = self.make_session(7)
        documents_before = Document.objects.count()
        mappings_before = GridEditorMinutesMapping.objects.count()
        response = self.client.get(self.session_path(session))
        self.assert_no_ietf_notepad(response)
        self.assertContains(response, "Notes have not been set up for this session.")
        self.assertEqual(len(PyQuery(response.content)("a.collaborative-notes-link")), 0)
        self.assertIsNone(session.minutes())
        self.assertEqual(Document.objects.count(), documents_before)
        self.assertEqual(GridEditorMinutesMapping.objects.count(), mappings_before)

    @override_settings(GRID_EDITOR_BASE_URL=None)
    def test_disabled_editor_has_no_false_working_link(self):
        self.client.force_login(self.chair.user)
        response = self.client.get(self.session_path())
        self.assert_no_ietf_notepad(response)
        self.assertContains(response, "Collaborative notes are unavailable.")
        self.assertEqual(len(PyQuery(response.content)("a.collaborative-notes-link")), 0)
        self.assertEqual(self.client.get(self.workspace_path()).status_code, 403)

    def test_cross_group_minutes_association_does_not_expand_access(self):
        other = SessionFactory(meeting=self.session.meeting, group__type_id="wg")
        SessionPresentationFactory(session=other, document=self.minutes)
        self.client.force_login(self.chair.user)
        response = self.client.get(self.session_path())
        self.assert_no_ietf_notepad(response)
        self.assertEqual(len(PyQuery(response.content)("a.collaborative-notes-link")), 0)
        self.assertEqual(self.client.get(self.workspace_path()).status_code, 403)

    def test_opening_workspace_does_not_import_or_allocate_editor_document(self):
        self.client.force_login(self.chair.user)
        documents_before = Document.objects.count()
        mappings_before = GridEditorMinutesMapping.objects.count()
        response = self.client.get(self.workspace_path())
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Start collaboration")
        self.assertEqual(Document.objects.count(), documents_before)
        self.assertEqual(GridEditorMinutesMapping.objects.count(), mappings_before)
