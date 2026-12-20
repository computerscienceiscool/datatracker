"""Read-only catalogs use supplied identifiers without publication authority."""
import datetime

from bs4 import BeautifulSoup
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, override_settings
from django.urls import reverse

from ietf.blobdb.models import Blob
from ietf.community.models import CommunityList
from ietf.community.tests_material_references import MaterialReferenceTests
from ietf.community.tests_material_revision_uploads import MaterialRevisionUploadTests
from ietf.doc.factories import ProceedingsMaterialDocFactory
from ietf.doc.models import Document, DocEvent, DocHistory, State, StoredObject
from ietf.group.factories import GroupFactory
from ietf.group.models import Group, GroupHistory, Role
from ietf.meeting.factories import MeetingFactory, SessionFactory
from ietf.meeting.models import Schedule, Session, SessionPresentation, TimeSlot, SchedTimeSessAssignment
from ietf.utils.timezone import date_today


class McpReaderIndexTests(MaterialReferenceTests):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.team = GroupFactory(acronym="jj-mcp-index", name="JJ Example MCP Index Team", type_id="team", parent=cls.recipient.parent)
        cls.other_team = GroupFactory(acronym="jj-mcp-other", name="JJ Other Team", type_id="team", parent=cls.recipient.parent)

    def index_url(self, group=None, typed=False):
        group = group or self.team
        kwargs = {"acronym": group.acronym}
        if typed:
            kwargs["group_type"] = group.type_id
        return reverse("ietf.community.views.mcp_reader_index", kwargs=kwargs)

    def configure(self, entries):
        return override_settings(MCP_READER_INDEXES={self.team.acronym: entries})

    def entry(self, number=9, doc=None):
        return {"number": number, "document": (doc or self.minutes).name}

    def snapshot(self):
        return tuple(model.objects.count() for model in (
            Group, GroupHistory, Role, CommunityList, Document, DocHistory,
            DocEvent, Session, SessionPresentation, StoredObject, Blob,
        ))

    @override_settings(MCP_READER_INDEXES={})
    def test_opt_in_empty_state_typed_route_and_scoped_navigation(self):
        self.assertEqual(Client().get(self.index_url()).status_code, 404)
        with self.configure([]):
            before = self.snapshot()
            page = Client().get(self.index_url())
            self.assertContains(page, "No meeting records are listed.")
            self.assertEqual(Client().head(self.index_url()).status_code, 200)
            self.assertEqual(Client().get(self.index_url(typed=True)).status_code, 200)
            about = Client().get(reverse("ietf.group.views.group_about", kwargs={"acronym": self.team.acronym}))
            links = BeautifulSoup(about.content, "html.parser").find_all("a", href=self.index_url())
            self.assertTrue(links)
            self.assertEqual(Client().get(self.index_url(self.other_team)).status_code, 404)
            self.assertEqual(before, self.snapshot())
            for group in (self.team, self.other_team):
                self.assertFalse(Group.objects.get(pk=group.pk).features.has_documents)
                self.assertEqual(Client().get(reverse("ietf.group.views.group_documents", kwargs={"acronym": group.acronym})).status_code, 404)
        with override_settings(MCP_READER_INDEXES={self.team.parent.acronym: []}):
            self.assertEqual(Client().get(self.index_url()).status_code, 404)

    def test_supplied_numbers_override_title_order_and_no_implicit_selection(self):
        second = ProceedingsMaterialDocFactory(name="minutes-jj-index-two", title="MCP 9999 misleading title", type_id="minutes", group=self.owner, states=[("minutes", "active")])
        third = ProceedingsMaterialDocFactory(name="minutes-jj-index-three", title="A different title", type_id="minutes", group=self.owner, states=[("minutes", "active")])
        with self.configure([self.entry(503, third), self.entry(10, second), self.entry(9)]):
            before = self.snapshot()
            response = Client().get(self.index_url())
            self.assertEqual(response.status_code, 200)
            self.assertEqual([r["number"] for r in response.context["catalog"]["rows"]], [9, 10, 503])
            cells = BeautifulSoup(response.content, "html.parser").select("#mcp-reader-index-table tbody tr td:first-child")
            self.assertEqual([c.get_text(strip=True) for c in cells], ["MCP 9", "MCP 10", "MCP 503"])
            self.assertNotContains(response, self.control.title)
            self.assertContains(response, "Listing does not indicate approval.")
            self.assertEqual(before, self.snapshot())

    def test_unsupported_missing_and_ineligible_records_are_not_disclosed(self):
        # Archived minutes are hypothetical here; do not change production names.
        State.objects.get_or_create(type_id="minutes", slug="archived", defaults={"name": "Archived (test fixture only)"})
        State.objects.get_or_create(type_id="minutes", slug="deleted", defaults={"name": "Deleted (test fixture only)"})
        archived = ProceedingsMaterialDocFactory(name="minutes-jj-hidden-archived", title="JJ Hidden archived title", type_id="minutes", group=self.owner, states=[("minutes", "archived")])
        deleted = ProceedingsMaterialDocFactory(name="minutes-jj-hidden-deleted", title="JJ Hidden deleted title", type_id="minutes", group=self.owner, states=[("minutes", "deleted")])
        # Exercise contradictory states too; an active state cannot override removal.
        active = State.objects.get(type_id="minutes", slug="active")
        archived.states.add(active)
        deleted.states.add(active)
        unavailable = [archived, deleted, self.shared, self.draft]
        entries = [self.entry()]
        entries += [self.entry(999990 + n, doc) for n, doc in enumerate(unavailable)]
        entries.append({"number": 999999, "document": "minutes-jj-missing-private-name"})
        with self.configure(entries):
            response = Client().get(self.index_url())
            self.assertEqual(response.status_code, 200)
            self.assertEqual([r["document"].pk for r in response.context["catalog"]["rows"]], [self.minutes.pk])
            self.assertEqual(response.context["catalog"]["unavailable_count"], 5)
            for doc in unavailable:
                self.assertNotContains(response, doc.name)
                self.assertNotContains(response, doc.title)
            self.assertNotContains(response, "minutes-jj-missing-private-name")
            self.assertNotContains(response, "MCP 99999")
            self.assertContains(response, "Some selected entries are unavailable.")

    def test_duplicates_are_not_an_official_uniqueness_policy(self):
        second = ProceedingsMaterialDocFactory(name="minutes-jj-index-duplicate", title="JJ Another record", type_id="minutes", group=self.owner, states=[("minutes", "active")])
        with self.configure([self.entry(), self.entry(), self.entry(9, second)]):
            response = Client().get(self.index_url())
            self.assertEqual(len(response.context["catalog"]["rows"]), 2)
            self.assertContains(response, "Some supplied identifiers repeat.")

    def test_mutation_methods_rejected_for_reader_and_manager_without_writes(self):
        with self.configure([self.entry()]):
            before = self.snapshot()
            for client in (Client(), self.manager_client(self.manager)):
                for method in ("post", "put", "patch", "delete"):
                    response = getattr(client, method)(self.index_url(), {"number": 100, "approved": "on"})
                    self.assertEqual(response.status_code, 405)
            response = Client().get(self.index_url())
            section = BeautifulSoup(response.content, "html.parser").select_one("#mcp-reader-index")
            self.assertIsNone(section.find("form"))
            self.assertEqual(before, self.snapshot())

    def test_bad_configuration_is_controlled_and_not_reflected(self):
        cases = [None, "bad", [{"number": True, "document": self.minutes.name}],
                 [self.entry(0)], [self.entry("9")], [{"number": 9}],
                 [{"number": 9, "document": self.minutes.name, "approved": "secret-value"}],
                 [{"number": 9, "document": ""}]]
        for entries in cases:
            with self.subTest(entries=entries), self.configure(entries):
                before = self.snapshot()
                response = Client().get(self.index_url())
                self.assertEqual(response.status_code, 503)
                self.assertContains(response, "This index is temporarily unavailable.", status_code=503)
                self.assertNotContains(response, "secret-value", status_code=503)
                self.assertEqual(before, self.snapshot())
        with override_settings(MCP_READER_INDEXES=[]):
            self.assertEqual(Client().get(self.index_url()).status_code, 503)

    def test_titles_are_escaped_and_links_keep_owning_group(self):
        doc = ProceedingsMaterialDocFactory(name="minutes-jj-escaped-index", title='<script>alert("example")</script>', type_id="minutes", group=self.owner, states=[("minutes", "active")])
        with self.configure([self.entry(9, doc)]):
            response = Client().get(self.index_url())
            self.assertNotContains(response, '<script>alert("example")</script>')
            self.assertContains(response, "&lt;script&gt;")
            self.assertContains(response, reverse("ietf.doc.views_doc.document_main", kwargs={"name": doc.name}))
            self.assertContains(response, self.owner.about_url())
            doc.refresh_from_db()
            self.assertEqual(doc.group_id, self.owner.pk)


class McpReaderIndexRevisionTests(MaterialRevisionUploadTests):
    def test_owner_minutes_revision_updates_index_and_retains_old_bytes(self):
        day = date_today(datetime.UTC) + datetime.timedelta(days=35)
        meeting = MeetingFactory(number=f"interim-{day.year}-jj-mcp-index-01", type_id="interim", date=day, time_zone="UTC", populate_schedule=False, group_conflicts=[])
        schedule = Schedule.objects.create(meeting=meeting, owner=self.author, name="jj-mcp-index")
        meeting.schedule = schedule
        meeting.save(update_fields=["schedule"])
        when = datetime.datetime.combine(day, datetime.time(15), tzinfo=datetime.UTC)
        session = SessionFactory(meeting=meeting, group=self.owner, scheduled=when, add_to_schedule=False)
        slot = TimeSlot.objects.create(meeting=meeting, type_id="regular", time=when, duration=datetime.timedelta(hours=3))
        SchedTimeSessAssignment.objects.create(schedule=schedule, session=session, timeslot=slot)
        team = GroupFactory(type_id="team", acronym="jj-mcp-revision-index", name="JJ Example Index Team", parent=self.owner.parent)
        upload = reverse("ietf.meeting.views.upload_session_minutes", kwargs={"num": meeting.number, "session_id": session.pk})
        old = b"# JJ fictional MCP notes\n\nOriginal example.\n"
        new = b"# JJ fictional MCP notes\n\nUpdated example.\n"
        doc_id = None
        for rev, body in (("00", old), ("01", new)):
            response = self.csrf_post(self.author_client, upload, {"scope": "revise", "file": SimpleUploadedFile("jj-example.md", body, content_type="text/markdown")})
            self.assertEqual(response.status_code, 302)
            doc = session.presentations.get(document__type_id="minutes").document
            self.assertEqual(doc.rev, rev)
            if doc_id is not None:
                self.assertEqual(doc.pk, doc_id)
            doc_id = doc.pk
            with override_settings(MCP_READER_INDEXES={team.acronym: [{"number": 41, "document": doc.name}]}):
                page = Client().get(reverse("ietf.community.views.mcp_reader_index", kwargs={"acronym": team.acronym}))
                self.assertEqual(page.status_code, 200)
                row = page.context["catalog"]["rows"][0]
                self.assertEqual((row["number"], row["document"].pk, row["document"].rev, row["document"].group_id), (41, doc_id, rev, self.owner.pk))
                self.assertContains(page, self.detail_url(doc))
        for rev, body in (("00", old), ("01", new)):
            path = reverse("ietf.meeting.views.materials_document", kwargs={"num": meeting.number, "document": doc.name + "-" + rev, "ext": ".md"})
            response = Client().get(path, HTTP_ACCEPT="text/markdown")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.content, body)
        self.assertFalse(Session.objects.filter(group=team).exists())
        self.assertFalse(CommunityList.objects.filter(group=team).exists())
