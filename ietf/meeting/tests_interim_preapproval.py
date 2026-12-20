"""Server-side, group-scoped authority for interim request preapproval."""
import datetime
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth.models import AnonymousUser
from django.test import Client, override_settings
from django.urls import reverse

from ietf.doc.models import Document
from ietf.group.factories import GroupFactory, RoleFactory
from ietf.meeting.models import Meeting, Session, SchedulingEvent
from ietf.person.factories import PersonFactory
from ietf.person.models import Person
from ietf.utils.test_utils import TestCase
from ietf.utils.timezone import date_today


@override_settings(BLOBDB_REPLICATION={"ENABLED": False})
class InterimPreapprovalTests(TestCase):
    settings_temp_path_overrides = TestCase.settings_temp_path_overrides + ["AGENDA_PATH"]

    @classmethod
    def setUpTestData(cls):
        cls.group = GroupFactory(acronym="jj-preapproval")
        cls.chair = RoleFactory(group=cls.group, name_id="chair").person
        cls.ad = RoleFactory(group=cls.group.parent, name_id="ad").person
        cls.other_ad = RoleFactory(group__type_id="area", name_id="ad").person
        cls.secretary = Person.objects.get(user__username="secretary")

    def setUp(self):
        super().setUp()
        self.smtp = self.enterContext(patch("ietf.utils.mail.send_smtp"))

    def data(self, shape="single", group=None):
        count = 1 if shape == "single" else 2
        future = date_today(datetime.UTC) + datetime.timedelta(days=35)
        data = {
            "group": (group or self.group).pk, "meeting_type": shape,
            "city": "", "country": "", "time_zone": "UTC",
            "session_set-TOTAL_FORMS": str(count), "session_set-INITIAL_FORMS": "0",
            "session_set-MIN_NUM_FORMS": "0", "session_set-MAX_NUM_FORMS": "1000",
        }
        for index in range(count):
            day = future + datetime.timedelta(days=index)
            data.update({
                f"session_set-{index}-date": day.isoformat(),
                f"session_set-{index}-time": "15:00",
                f"session_set-{index}-requested_duration": "01:00:00",
                f"session_set-{index}-remote_participation": "manual",
                f"session_set-{index}-remote_instructions": "Fictional local test only",
                f"session_set-{index}-agenda": "Review the test example.",
            })
        return data

    def post(self, person, data):
        client = Client(enforce_csrf_checks=True)
        client.force_login(person.user)
        url = reverse("ietf.meeting.views.interim_request")
        self.assertEqual(client.get(url, secure=True).status_code, 200)
        token = client.cookies[settings.CSRF_COOKIE_NAME].value
        return client.post(url, data, secure=True, HTTP_ORIGIN="https://testserver", HTTP_X_CSRFTOKEN=token)

    def counts(self):
        return (Meeting.objects.count(), Session.objects.count(), Document.objects.count())

    def statuses_after(self, last_pk):
        return [session.schedulingevent_set.order_by("-time", "-pk").first().status_id
                for session in Session.objects.filter(pk__gt=last_pk)]

    @override_settings(VIRTUAL_INTERIMS_REQUIRE_APPROVAL=True)
    def test_chair_cannot_forge_preapproval_for_any_shape(self):
        for shape in ("single", "multi-day", "series"):
            with self.subTest(shape=shape):
                data = self.data(shape)
                data["approved"] = "on"
                before = self.counts()
                response = self.post(self.chair, data)
                self.assertEqual(response.status_code, 200)
                self.assertIn("approved", response.context["form"].errors)
                self.assertEqual(before, self.counts())

    @override_settings(VIRTUAL_INTERIMS_REQUIRE_APPROVAL=False)
    def test_in_person_request_cannot_use_forged_preapproval(self):
        data = self.data()
        data.update(approved="on", in_person="on", city="Example City", country="US")
        before = self.counts()
        response = self.post(self.chair, data)
        self.assertEqual(response.status_code, 200)
        self.assertIn("approved", response.context["form"].errors)
        self.assertEqual(before, self.counts())

    @override_settings(VIRTUAL_INTERIMS_REQUIRE_APPROVAL=True)
    def test_unrelated_area_ad_cannot_preapprove_selected_group(self):
        data = self.data()
        data["approved"] = "on"
        before = self.counts()
        response = self.post(self.other_ad, data)
        self.assertEqual(response.status_code, 200)
        self.assertIn("approved", response.context["form"].errors)
        self.assertEqual(before, self.counts())

    @override_settings(VIRTUAL_INTERIMS_REQUIRE_APPROVAL=True)
    def test_parent_ad_and_secretariat_can_preapprove_all_shapes(self):
        for person in (self.ad, self.secretary):
            for shape in ("single", "multi-day", "series"):
                with self.subTest(person=person.pk, shape=shape):
                    last_pk = Session.objects.order_by("pk").values_list("pk", flat=True).last() or 0
                    data = self.data(shape)
                    data["approved"] = "on"
                    response = self.post(person, data)
                    self.assertEqual(response.status_code, 302)
                    self.assertEqual(self.statuses_after(last_pk), ["scheda"] * (1 if shape == "single" else 2))

    @override_settings(VIRTUAL_INTERIMS_REQUIRE_APPROVAL=False)
    def test_normal_virtual_no_approval_path_is_preserved(self):
        for shape in ("single", "multi-day", "series"):
            with self.subTest(shape=shape):
                last_pk = Session.objects.order_by("pk").values_list("pk", flat=True).last() or 0
                response = self.post(self.chair, self.data(shape))
                self.assertEqual(response.status_code, 302)
                self.assertEqual(self.statuses_after(last_pk), ["scheda"] * (1 if shape == "single" else 2))

    @override_settings(VIRTUAL_INTERIMS_REQUIRE_APPROVAL=True)
    def test_normal_requests_still_await_approval(self):
        for shape in ("single", "multi-day", "series"):
            with self.subTest(shape=shape):
                last_pk = Session.objects.order_by("pk").values_list("pk", flat=True).last() or 0
                response = self.post(self.chair, self.data(shape))
                self.assertEqual(response.status_code, 302)
                self.assertEqual(self.statuses_after(last_pk), ["apprw"] * (1 if shape == "single" else 2))

    @override_settings(VIRTUAL_INTERIMS_REQUIRE_APPROVAL=True)
    def test_edit_form_uses_existing_approval_state(self):
        self.assertEqual(self.post(self.chair, self.data()).status_code, 302)
        meeting = Meeting.objects.latest("pk")
        session = meeting.session_set.get()
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.chair.user)
        url = reverse("ietf.meeting.views.interim_request_edit", kwargs={"number": meeting.number})
        for status, submitted in (("apprw", "on"), ("scheda", "")):
            with self.subTest(status=status):
                SchedulingEvent.objects.create(session=session, status_id=status, by=self.chair)
                before = list(session.schedulingevent_set.order_by("pk").values("id", "status_id"))
                data = self.data()
                data.update({"approved": submitted, "session_set-0-id": session.pk, "session_set-INITIAL_FORMS": "1"})
                self.assertEqual(client.get(url, secure=True).status_code, 200)
                token = client.cookies[settings.CSRF_COOKIE_NAME].value
                response = client.post(url, data, secure=True, HTTP_ORIGIN="https://testserver", HTTP_X_CSRFTOKEN=token)
                self.assertEqual(response.status_code, 302)
                self.assertEqual(before, list(session.schedulingevent_set.order_by("pk").values("id", "status_id")))

    def test_group_approval_rules_preserve_existing_role_boundaries(self):
        from ietf.meeting.helpers import can_preapprove_interim_for_group
        self.assertFalse(can_preapprove_interim_for_group(self.group, AnonymousUser()))
        self.assertFalse(can_preapprove_interim_for_group(self.group, self.chair.user))
        self.assertFalse(can_preapprove_interim_for_group(self.group, self.other_ad.user))
        self.assertTrue(can_preapprove_interim_for_group(self.group, self.ad.user))
        self.assertTrue(can_preapprove_interim_for_group(self.group, self.secretary.user))
        direct_ad = RoleFactory(group=self.group, name_id="ad").person
        self.assertTrue(can_preapprove_interim_for_group(self.group, direct_ad.user))
        rg = GroupFactory(type_id="rg")
        research_chair = RoleFactory(group=rg.parent, name_id="chair").person
        self.assertTrue(can_preapprove_interim_for_group(rg, research_chair.user))
        self.assertFalse(can_preapprove_interim_for_group(rg, self.ad.user))
        program = GroupFactory(type_id="program")
        iab_member = RoleFactory(group__acronym="iab", name_id="member").person
        self.assertTrue(can_preapprove_interim_for_group(program, iab_member.user))
        self.assertFalse(can_preapprove_interim_for_group(program, self.chair.user))
        parentless = GroupFactory(type_id="wg", parent=None)
        self.assertFalse(can_preapprove_interim_for_group(parentless, self.ad.user))
        self.assertFalse(can_preapprove_interim_for_group(self.group, PersonFactory().user))
