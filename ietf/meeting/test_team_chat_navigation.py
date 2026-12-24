"""Team chat remains discoverable without inventing a service destination."""
import datetime

from django.contrib.auth.models import AnonymousUser
from django.template.loader import render_to_string
from django.test import override_settings
from django.urls import reverse
from pyquery import PyQuery

from ietf.group.factories import GroupFactory
from ietf.meeting.factories import SessionFactory, SessionPresentationFactory
from ietf.meeting.views import generate_agenda_data
from ietf.utils.test_utils import TestCase
from ietf.utils.timezone import date_today


@override_settings(CHAT_URL_PATTERN="", CHAT_ARCHIVE_URL_PATTERN="")
class TeamChatNavigationTests(TestCase):
    def setUp(self):
        super().setUp()
        self.group=GroupFactory(type_id="wg",state_id="active",acronym="chatfixture")
        self.session=SessionFactory(group=self.group,meeting__type_id="interim")

    def test_unconfigured_group_and_session_have_no_inherited_destination(self):
        for obj in (self.group,self.session):
            self.assertEqual(obj.chat_room_url(),"")
            self.assertEqual(obj.chat_archive_url(),"")

    def test_old_meeting_date_does_not_enable_an_external_archive(self):
        self.session.meeting.date=datetime.date(2018,6,1)
        self.assertEqual(self.session.chat_archive_url(),"")

    @override_settings(CHAT_URL_PATTERN="https://chat.example.test/rooms/{chat_room_name}")
    def test_explicit_room_configuration_and_custom_session_room(self):
        self.assertEqual(self.group.chat_room_url(),"https://chat.example.test/rooms/chatfixture")
        self.assertEqual(self.group.chat_archive_url(),self.group.chat_room_url())
        self.session.chat_room="shared-team-room"
        self.assertEqual(self.session.chat_room_url(),"https://chat.example.test/rooms/shared-team-room")
        self.assertEqual(self.session.chat_archive_url(),self.session.chat_room_url())

    @override_settings(CHAT_ARCHIVE_URL_PATTERN="https://chat.example.test/archive/{chat_room_name}")
    def test_archive_configuration_does_not_require_a_live_room(self):
        self.assertEqual(self.group.chat_room_url(),"")
        self.assertEqual(self.group.chat_archive_url(),"https://chat.example.test/archive/chatfixture")
        self.session.meeting.date=datetime.date(2018,6,1)
        self.assertEqual(self.session.chat_archive_url(),"https://chat.example.test/archive/chatfixture")

    @override_settings(CHAT_ARCHIVE_URL_PATTERN="https://chat.example.test/archive/{chat_room_name}")
    def test_uploaded_log_takes_precedence_in_normal_and_prefetched_paths(self):
        chatlog=SessionPresentationFactory(session=self.session,document__type_id="chatlog",
                                           document__group=self.group).document
        self.assertEqual(self.session.chat_archive_url(),chatlog.get_href())
        self.session.prefetched_active_materials=[chatlog]
        self.assertEqual(self.session.chat_archive_url(),chatlog.get_href())

    def test_status_is_visible_noninteractive_text_in_all_control_styles(self):
        for variant in ("button","dropdown","row",""):
            with self.subTest(variant=variant):
                markup=render_to_string("meeting/team_chat_link.html",{
                    "href":"","label":"Chat room","variant":variant})
                page=PyQuery(markup)
                self.assertEqual(page(".team-chat-status").text(),"Team chat is not configured")
                self.assertEqual(page(".team-chat-status").attr("aria-disabled"),"true")
                self.assertEqual(len(page("a")),0)
                self.assertEqual(len(page("button")),0)

    def test_configured_control_is_a_real_link_without_status_text(self):
        markup=render_to_string("meeting/team_chat_link.html",{
            "href":"https://chat.example.test/team","label":"Chat room","variant":"row"})
        page=PyQuery(markup)
        self.assertEqual(page("a.team-chat-link").attr("href"),"https://chat.example.test/team")
        self.assertEqual(len(page(".team-chat-status")),0)

    def test_group_about_shows_the_unconfigured_feature(self):
        features=self.group.features
        features.has_default_chat=True
        features.save(update_fields=["has_default_chat"])
        response=self.client.get(self.group.about_url())
        self.assertContains(response,"Team chat is not configured")
        self.assertNotContains(response,"zulip.ietf.org")
        self.assertNotContains(response,"jabber/logs")

    def test_group_type_without_default_chat_still_describes_the_available_feature(self):
        group=GroupFactory(type_id="area",state_id="active")
        features=group.features
        features.has_default_chat=False
        features.save(update_fields=["has_default_chat"])
        response=self.client.get(group.about_url())
        self.assertContains(response,"Team chat is not configured")
        self.assertEqual(len(PyQuery(response.content)("a.team-chat-link")),0)

    def test_past_and_future_session_controls_show_status_without_empty_links(self):
        for offset in (-7,7):
            session=SessionFactory(group=self.group,meeting__type_id="interim",
                                   meeting__date=date_today()+datetime.timedelta(days=offset))
            response=self.client.get(reverse("ietf.meeting.views.session_details",kwargs={
                "num":session.meeting.number,"acronym":self.group.acronym}))
            self.assertContains(response,"Team chat is not configured")
            page=PyQuery(response.content)
            self.assertEqual(len(page("a.team-chat-status")),0)
            self.assertNotContains(response,"zulip.ietf.org")

    def test_regular_and_interim_button_partials_retain_the_feature(self):
        for template in ("meeting/session_buttons_include.html","meeting/interim_session_buttons.html"):
            markup=render_to_string(template,{
                "session":self.session,"meeting":self.session.meeting,
                "item":self.session.official_timeslotassignment(),"user":AnonymousUser(),
                "timezone_now":datetime.datetime(2000,1,1,tzinfo=datetime.timezone.utc),
                "now":datetime.datetime(2000,1,1,tzinfo=datetime.timezone.utc)})
            self.assertIn("Team chat is not configured",markup)
            self.assertNotIn("zulip.ietf.org",markup)

    @override_settings(CACHES={
        "default":{"BACKEND":"django.core.cache.backends.locmem.LocMemCache"},
        "agenda":{"BACKEND":"django.core.cache.backends.locmem.LocMemCache"},
    })
    def test_agenda_data_has_no_chat_fallback_and_uses_local_notes_identity(self):
        session=SessionFactory(group=self.group,meeting__type_id="ietf",meeting__number="995",
                               meeting__date=date_today()+datetime.timedelta(days=7))
        minutes=SessionPresentationFactory(session=session,document__type_id="minutes",
                                           document__group=self.group).document
        data=generate_agenda_data(session.meeting.number,force_refresh=True)
        self.assertTrue(data["schedule"])
        entry=next(item for item in data["schedule"] if item["sessionId"]==session.pk)
        self.assertEqual(entry["links"]["chat"],"")
        self.assertEqual(entry["links"]["chatArchive"],"")
        self.assertEqual(entry["links"]["notes"],reverse(
            "ietf.meeting.grid_editor_views.collaborative_minutes",kwargs={"minutes_id":minutes.pk}))
        # The public URL is not a signed handoff or an authorization grant.
        self.assertEqual(self.client.get(entry["links"]["notes"]).status_code,302)
