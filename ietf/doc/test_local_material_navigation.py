"""Navigation regression checks for an independently hosted Datatracker."""
from datetime import timedelta

from pyquery import PyQuery

from django.test import override_settings
from django.urls import reverse

from ietf.doc.factories import WgDraftFactory, WgRfcFactory
from ietf.meeting.factories import SessionFactory, SessionPresentationFactory
from ietf.person.factories import PersonFactory
from ietf.utils.timezone import date_today
from ietf.utils.test_utils import TestCase


@override_settings(
    ALLOWED_HOSTS=["testserver", "localhost", "vesta.example"],
    IDTRACKER_BASE_URL="http://configured-origin.example:3050",
    IETF_HOST_URL="https://www.ietf.org/",
)
class LocalMaterialNavigationTests(TestCase):
    origins = ("localhost:8000", "vesta.example:3050")

    def test_slide_search_opens_its_local_document_record(self):
        material = SessionPresentationFactory(
            session__meeting__type_id="ietf", document__type_id="slides",
            document__name="slides-local-navigation-search",
            document__title="JJ Navigation Search Deck")
        doc = material.document
        expected = reverse("ietf.doc.views_doc.document_main", kwargs={"name": doc.name})
        for origin in self.origins:
            with self.subTest(origin=origin):
                response = self.client.get(reverse("ietf.doc.views_search.search"),
                                           {"name": doc.name, "doctypes": "slides"},
                                           HTTP_HOST=origin)
                self.assertEqual(response.status_code, 200)
                link = PyQuery(response.content)(f'td.doc[data-sort-number="{doc.name}"] a').eq(0)
                self.assertEqual(link.attr("href"), expected)
                self.assertTrue(expected.startswith("/doc/"))

    def test_draft_search_retains_its_existing_destination(self):
        doc = WgDraftFactory(name="draft-local-navigation-control")
        response = self.client.get(reverse("ietf.doc.views_search.search"),
                                   {"name": doc.name, "activedrafts": "on"})
        self.assertEqual(response.status_code, 200)
        link = PyQuery(response.content)(f'td.doc[data-sort-number="{doc.name}"] a').eq(0)
        self.assertEqual(link.attr("href"), doc.get_absolute_url())

    def test_rfc_search_retains_its_existing_destination(self):
        doc = WgRfcFactory()
        response = self.client.get(reverse("ietf.doc.views_search.search"),
                                   {"name": doc.name, "rfcs": "on"})
        self.assertEqual(response.status_code, 200)
        link = PyQuery(response.content)(f'td.doc[data-sort-number="{doc.rfc_number}"] a').eq(0)
        self.assertEqual(link.attr("href"), doc.get_absolute_url())

    def test_session_slide_and_minutes_titles_use_record_routes(self):
        session = SessionFactory(meeting__type_id="ietf", group__type_id="wg",
                                 group__state_id="active")
        documents = []
        for kind in ("slides", "minutes", "agenda"):
            documents.append(SessionPresentationFactory(
                session=session, document__type_id=kind,
                document__title="JJ Navigation " + kind).document)
        path = reverse("ietf.meeting.views.session_details", kwargs={
            "num": session.meeting.number, "acronym": session.group.acronym})
        for origin in self.origins:
            with self.subTest(origin=origin):
                response = self.client.get(path, HTTP_HOST=origin)
                self.assertEqual(response.status_code, 200)
                page = PyQuery(response.content)
                for doc in documents:
                    title_links = [link for link in page("a").items() if link.text() == doc.title]
                    self.assertEqual(len(title_links), 1, doc.title)
                    expected = (doc.get_href() if doc.type_id == "agenda" else
                                reverse("ietf.doc.views_doc.document_main", kwargs={"name": doc.name}))
                    self.assertEqual(title_links[0].attr("href"), expected, doc.title)

    def test_existing_deck_title_on_proposal_page_uses_local_record(self):
        session = SessionFactory(meeting__type_id="ietf",
                                 meeting__date=date_today() + timedelta(days=3))
        session.meeting.importantdate_set.create(
            name_id="revsub", date=date_today() + timedelta(days=20))
        doc = SessionPresentationFactory(
            session=session, document__type_id="slides",
            document__title="Existing test deck").document
        kwargs = {"num": session.meeting.number, "session_id": session.pk}
        route = "ietf.meeting.views.upload_session_slides"
        path = reverse(route, kwargs=kwargs)
        self.assertEqual(self.client.get(path).status_code, 302)
        self.client.force_login(PersonFactory().user)
        for origin in self.origins:
            with self.subTest(origin=origin):
                response = self.client.get(path, HTTP_HOST=origin)
                self.assertEqual(response.status_code, 200)
                links = {link.text(): link.attr("href") for link in PyQuery(response.content)("a").items()}
                self.assertEqual(links[doc.title], reverse(
                    "ietf.doc.views_doc.document_main", kwargs={"name": doc.name}))
                self.assertEqual(links["Propose revision"], reverse(
                    route, kwargs={**kwargs, "name": doc.name}))
