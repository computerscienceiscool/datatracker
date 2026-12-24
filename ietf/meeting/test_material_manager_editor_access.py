"""Editor access can explicitly reuse existing group material management."""
from unittest.mock import patch

from django.test import override_settings
from django.urls import reverse

from ietf.group.factories import GroupFactory, RoleFactory
from ietf.group.utils import can_manage_materials
from ietf.meeting.factories import SessionFactory, SessionPresentationFactory
from ietf.meeting.grid_editor_views import collaboration_permissions
from ietf.meeting.models import GridEditorMinutesMapping
from ietf.meeting.tests_grid_editor import FakeGridEditorClient
from ietf.person.factories import PersonFactory
from ietf.utils.test_utils import TestCase


@override_settings(
    GRID_EDITOR_BASE_URL="https://grid.example",
    GRID_EDITOR_AUTHORIZATION_MODE="material-managers",
    GRID_EDITOR_AUTHORIZED_ROLES={},
    GRID_EDITOR_BROWSER_HANDOFF_PROVIDER="ietf.meeting.tests_grid_editor.safe_browser_handoff",
)
class MaterialManagerEditorAccessTests(TestCase):
    def setUp(self):
        super().setUp()
        self.group = GroupFactory(type_id="area", state_id="active")
        # Match the existing main-site area material-management policy in this fixture.
        features = self.group.features
        features.matman_roles = ["ad", "chair", "delegate", "secr"]
        features.save(update_fields=["matman_roles"])
        self.delegate = PersonFactory()
        RoleFactory(name_id="delegate", group=self.group, person=self.delegate)
        self.session = SessionFactory(meeting__type_id="interim", group=self.group)
        self.minutes = SessionPresentationFactory(
            session=self.session, document__type_id="minutes", document__group=self.group).document
        self.workspace = reverse("ietf.meeting.grid_editor_views.collaborative_minutes",
                                 kwargs={"minutes_id": self.minutes.pk})
        self.import_path = reverse("ietf.meeting.grid_editor_views.import_minutes",
                                   kwargs={"minutes_id": self.minutes.pk})

    def test_existing_area_delegate_can_open_own_workspace(self):
        self.assertTrue(can_manage_materials(self.delegate.user, self.group))
        self.client.force_login(self.delegate.user)
        response = self.client.get(self.workspace)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Start collaboration")
        self.assertTrue(all(collaboration_permissions(self.delegate.user, self.minutes).values()))

    def test_existing_wg_chair_can_open_own_workspace(self):
        chair = PersonFactory()
        group = GroupFactory(type_id="wg", state_id="active")
        RoleFactory(name_id="chair", group=group, person=chair)
        minutes = SessionPresentationFactory(
            session__group=group, document__type_id="minutes", document__group=group).document
        path = reverse("ietf.meeting.grid_editor_views.collaborative_minutes", kwargs={"minutes_id": minutes.pk})
        self.assertTrue(can_manage_materials(chair.user, group))
        self.client.force_login(chair.user)
        self.assertEqual(self.client.get(path).status_code, 200)

    def test_other_groups_delegate_cannot_open_or_import(self):
        outsider = PersonFactory()
        RoleFactory(name_id="delegate", group__type_id="area", person=outsider)
        self.assertFalse(can_manage_materials(outsider.user, self.group))
        self.client.force_login(outsider.user)
        self.assertEqual(self.client.get(self.workspace).status_code, 403)
        self.assertEqual(self.client.post(self.import_path).status_code, 403)
        self.assertFalse(GridEditorMinutesMapping.objects.exists())

    def test_ordinary_signed_in_participant_is_not_granted_access(self):
        participant = PersonFactory()
        self.client.force_login(participant.user)
        self.assertEqual(self.client.get(self.workspace).status_code, 403)
        self.assertEqual(self.client.post(self.import_path).status_code, 403)
        self.assertFalse(any(collaboration_permissions(participant.user, self.minutes).values()))

    def test_anonymous_requests_still_require_login(self):
        self.assertEqual(self.client.get(self.workspace).status_code, 302)
        self.assertEqual(self.client.post(self.import_path).status_code, 302)

    def test_group_policy_removal_revokes_editor_access(self):
        self.client.force_login(self.delegate.user)
        features = self.group.features
        features.matman_roles = []
        features.save(update_fields=["matman_roles"])
        self.assertEqual(self.client.get(self.workspace).status_code, 403)

    def test_cross_group_association_still_fails_closed(self):
        other_session = SessionFactory(meeting=self.session.meeting, group__type_id="wg")
        SessionPresentationFactory(session=other_session, document=self.minutes)
        self.client.force_login(self.delegate.user)
        self.assertEqual(self.client.get(self.workspace).status_code, 403)
        self.assertEqual(self.client.post(self.import_path).status_code, 403)

    @override_settings(GRID_EDITOR_AUTHORIZATION_MODE="roles",
                       GRID_EDITOR_AUTHORIZED_ROLES={"import": ("WG Chair",), "open": ("WG Chair",)})
    def test_role_list_mode_does_not_implicitly_enable_area_delegate(self):
        self.client.force_login(self.delegate.user)
        self.assertEqual(self.client.get(self.workspace).status_code, 403)
        self.assertEqual(self.client.post(self.import_path).status_code, 403)

    @override_settings(GRID_EDITOR_AUTHORIZATION_MODE="unknown")
    def test_unknown_mode_fails_closed(self):
        self.client.force_login(self.delegate.user)
        self.assertEqual(self.client.get(self.workspace).status_code, 403)
        self.assertEqual(self.client.post(self.import_path).status_code, 403)
        self.assertEqual(collaboration_permissions(self.delegate.user, self.minutes), {})

    def test_existing_manager_can_import_launch_and_freeze_through_existing_views(self):
        self.client.force_login(self.delegate.user)
        grid = FakeGridEditorClient()
        with patch.multiple("ietf.meeting.grid_editor_views", get_grid_editor_client=lambda: grid,
                            _minutes_source=lambda _: ("# Fictional notes\n", "markdown")):
            imported = self.client.post(self.import_path)
            self.assertEqual(imported.status_code, 201)
            self.assertEqual(GridEditorMinutesMapping.objects.filter(meeting_minutes=self.minutes).count(), 1)
            launch = reverse("ietf.meeting.grid_editor_views.open_minutes", kwargs={"minutes_id": self.minutes.pk})
            self.assertEqual(self.client.get(launch + "?view=embed").status_code, 302)
            freeze = reverse("ietf.meeting.grid_editor_views.freeze_review_snapshot", kwargs={"minutes_id": self.minutes.pk})
            self.assertEqual(self.client.post(freeze, {"label": "Fixture snapshot"}).status_code, 201)
