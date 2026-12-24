# Copyright The IETF Trust 2012-2022, All Rights Reserved
"""Independent navigation defaults and optional service destinations."""
from urllib.parse import urlsplit

from django.test import override_settings
from django.urls import reverse
from pyquery import PyQuery

from ietf.person.factories import PersonFactory
from ietf.utils.test_utils import TestCase


@override_settings(
    DATATRACKER_SITE_NAME="JJ navigation fixture",
    DATATRACKER_REGISTRATION_URL="",
    DATATRACKER_STATUS_URL="",
    DATATRACKER_MAILING_LIST_URL="",
    DATATRACKER_SUPPORT_URL="",
    DATATRACKER_PRIVACY_URL="",
    DATATRACKER_RELEASE_NOTES_URL="",
    BUG_REPORT_EMAIL="",
)
class ReleasePagesTest(TestCase):
    def assert_local_chrome(self, response):
        self.assertEqual(response.status_code, 200)
        page=PyQuery(response.content)
        for link in page("nav a[href], footer a[href]"):
            with self.subTest(href=link.attrib["href"]):
                self.assertFalse(urlsplit(link.attrib["href"]).scheme)
                self.assertFalse(urlsplit(link.attrib["href"]).netloc)
        footer=page("footer")
        self.assertEqual([a.attrib["href"] for a in footer("a")],
                         [reverse("ietf.doc.views_search.frontpage"), reverse("releaseabout")])
        self.assertNotIn("IETF", footer.text())
        self.assertNotIn("IRTF", footer.text())
        return page

    def test_about(self):
        response=self.client.get(reverse("releaseabout"))
        page=self.assert_local_chrome(response)
        content=page("#content").text()
        self.assertIn("About JJ navigation fixture", content)
        self.assertIn("Installed software", content)
        self.assertIn("Version", content)
        self.assertNotIn("IETF", content)
        self.assertNotIn("IRTF", content)
        self.assertNotIn("github.com/ietf-tools", response.content.decode())

    def test_anonymous_navigation_omits_unconfigured_services(self):
        response=self.client.get(reverse("releaseabout"))
        page=self.assert_local_chrome(response)
        nav=page("nav").text()
        for label in ("Registration", "System status", "Report a bug", "IETF Lists", "IRTF Lists"):
            self.assertNotIn(label, nav)
        self.assertIn("Mailing list coming soon", nav)
        self.assertIn("Version information", nav)
        self.assertEqual(len(page('a[href="mailto:tools-help@ietf.org"]')),0)

    def test_signed_in_navigation_uses_the_same_local_defaults(self):
        self.client.force_login(PersonFactory().user)
        self.assert_local_chrome(self.client.get(reverse("releaseabout")))

    def test_sidebar_uses_the_same_local_defaults(self):
        self.client.cookies["left_menu"]="on"
        response=self.client.get(reverse("releaseabout"))
        page=self.assert_local_chrome(response)
        for link in page(".leftmenu a[href]"):
            self.assertFalse(urlsplit(link.attrib["href"]).netloc)
        self.assertNotIn("Registration", page(".leftmenu").text())

    @override_settings(SERVER_MODE="production")
    def test_production_footer_does_not_gain_an_upstream_release_link(self):
        response=self.client.get(reverse("releaseabout"))
        self.assert_local_chrome(response)
        self.assertNotContains(response,"github.com/ietf-tools")

    @override_settings(
        DATATRACKER_REGISTRATION_URL="https://services.example.test/registration",
        DATATRACKER_STATUS_URL="https://services.example.test/status",
        DATATRACKER_MAILING_LIST_URL="https://services.example.test/join",
        DATATRACKER_SUPPORT_URL="https://services.example.test/support",
        DATATRACKER_PRIVACY_URL="https://services.example.test/privacy",
        DATATRACKER_RELEASE_NOTES_URL="https://services.example.test/releases",
    )
    def test_explicit_service_configuration_is_used_consistently(self):
        response=self.client.get(reverse("releaseabout"))
        self.assertEqual(response.status_code,200)
        page=PyQuery(response.content)
        for suffix, minimum in (("registration",1),("status",2),("join",1),("support",3),("privacy",1),("releases",1)):
            self.assertGreaterEqual(len(page(f'a[href="https://services.example.test/{suffix}"]')),minimum)
        self.assertNotContains(response,"Mailing list coming soon")
        self.assertNotContains(response,"https://status.ietf.org")
        self.assertNotContains(response,"mailman3.irtf.org")

    @override_settings(DATATRACKER_SUPPORT_URL="/release/about?section=support")
    def test_configured_root_relative_service_url_stays_relative(self):
        response=self.client.get(reverse("releaseabout"))
        links=PyQuery(response.content)('a[href="/release/about?section=support"]')
        self.assertEqual(len(links),3)

    @override_settings(BUG_REPORT_EMAIL="support@example.test")
    def test_explicit_support_email_has_no_inherited_fallback(self):
        response=self.client.get(reverse("releaseabout"))
        self.assertContains(response,'href="mailto:support@example.test"')
        self.assertNotContains(response,'mailto:tools-help@ietf.org')

    def test_old_release_bookmarks_stay_local_by_default(self):
        base=reverse("ietf.release.views.release")
        for path in (base,base+"12.0.0/",base+"stats/"):
            with self.subTest(path=path):
                response=self.client.get(path)
                self.assertEqual(response.status_code,302)
                self.assertEqual(response["Location"],reverse("releaseabout"))

    @override_settings(DATATRACKER_RELEASE_NOTES_URL="https://services.example.test/releases")
    def test_explicit_release_destination_does_not_invent_version_routes(self):
        base=reverse("ietf.release.views.release")
        for path in (base,base+"12.0.0/",base+"stats/"):
            response=self.client.get(path)
            self.assertEqual(response.status_code,302)
            self.assertEqual(response["Location"],"https://services.example.test/releases")

    def test_search_retains_local_form_without_inherited_website_search(self):
        response=self.client.get(reverse("ietf.doc.views_search.search"))
        self.assertEqual(response.status_code,200)
        self.assertNotContains(response,"https://www.ietf.org/search")
        page=PyQuery(response.content)
        self.assertGreater(len(page('form button[type="submit"]')),0)
        self.assertEqual(len(page('a[href*="mailman3."]')),0)
        self.assertContains(response,"Mailing list coming soon")
