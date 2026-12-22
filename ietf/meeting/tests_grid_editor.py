from unittest.mock import patch

from django.contrib.auth.models import User
from django.db import DatabaseError
from django.test import override_settings
from django.urls import reverse as urlreverse

from ietf.doc.factories import DocumentFactory
from ietf.group.factories import GroupFactory, RoleFactory
from ietf.meeting.factories import SessionFactory, SessionPresentationFactory
from ietf.meeting.grid_editor import GridEditorDocument, GridEditorRemoteError, GridEditorSnapshot
from ietf.meeting.models import GridEditorLifecycleAudit, GridEditorMinutesImport, GridEditorMinutesMapping
from ietf.meeting.test_data import make_meeting_test_data
from ietf.person.factories import PersonFactory
from ietf.utils.test_utils import TestCase


def safe_browser_handoff(*, user, document_id, view=""):
    """Test-only stand-in for the jointly deployed handoff provider."""
    if view == "embed":
        return f"https://grid.example/embed?doc={document_id}&handoff=fixture"
    return f"https://handoff.example/open/{document_id}"


class FakeGridEditorClient:
    def __init__(self):
        self.create_calls = []
        self.snapshot_calls = []
        self.live_content = b"# Initial minutes\n"
        self.snapshots = {}

    def create_document(self, **kwargs):
        self.create_calls.append(kwargs)
        return GridEditorDocument(
            "grid-document-1",
            "https://grid.example/?doc=grid-document-1",
            201,
            "2026-12-14T07:00:00Z",
        )

    def create_snapshot(self, **kwargs):
        self.snapshot_calls.append(kwargs)
        snapshot_id = f"grid-snapshot-{len(self.snapshot_calls)}"
        self.snapshots[snapshot_id] = self.live_content
        return GridEditorSnapshot(
            snapshot_id,
            f"https://grid.example/api/snapshots/{snapshot_id}",
            201,
            "2026-12-14T07:00:00Z",
        )

    def export_snapshot(self, **kwargs):
        return (
            self.snapshots[kwargs["snapshot_id"]],
            "text/markdown; charset=utf-8",
            200,
            "2026-12-14T07:00:00Z",
        )


class FlakyGridEditorClient(FakeGridEditorClient):
    def __init__(self):
        super().__init__()
        self.create_attempts = []
        self.fail_once = True

    def create_document(self, **kwargs):
        self.create_attempts.append(kwargs)
        if self.fail_once:
            self.fail_once = False
            raise GridEditorRemoteError("transient test failure")
        return super().create_document(**kwargs)


@override_settings(
    GRID_EDITOR_BROWSER_HANDOFF_PROVIDER="ietf.meeting.tests_grid_editor.safe_browser_handoff",
    GRID_EDITOR_AUTHORIZED_ROLES={
        "import": ("Secretariat",),
        "open": ("Secretariat",),
        "freeze": ("Secretariat",),
        "list": ("Secretariat",),
        "export": ("Secretariat",),
    }
)
class GridEditorMinutesIntegrationTests(TestCase):
    def setUp(self):
        super().setUp()
        make_meeting_test_data()
        self.session = SessionFactory()
        self.minutes = DocumentFactory(
            type_id="minutes",
            group=self.session.group,
            title="CSWG meeting minutes",
            uploaded_filename="cswg-minutes-00.md",
        )
        SessionPresentationFactory(session=self.session, document=self.minutes)
        self.secretary = User.objects.get(username="secretary")
        self.client.force_login(self.secretary)
        self.grid = FakeGridEditorClient()
        self.import_url = urlreverse(
            "ietf.meeting.grid_editor_views.import_minutes",
            kwargs={"minutes_id": self.minutes.pk},
        )

    def _patch_import(self):
        return patch.multiple(
            "ietf.meeting.grid_editor_views",
            get_grid_editor_client=lambda: self.grid,
            _minutes_source=lambda _: ("# Initial minutes\n", "markdown"),
        )

    def test_import_creates_one_mapping_and_retry_is_idempotent(self):
        with self._patch_import():
            first = self.client.post(self.import_url)
            second = self.client.post(self.import_url)

        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(len(self.grid.create_calls), 1)
        self.assertEqual(GridEditorMinutesMapping.objects.filter(meeting_minutes=self.minutes).count(), 1)
        self.assertEqual(GridEditorMinutesImport.objects.get(meeting_minutes=self.minutes).state, "complete")
        for status in (201, 200):
            audit = GridEditorLifecycleAudit.objects.get(
                action="import", meeting_minutes=self.minutes, http_status=status,
            )
            self.assertEqual(audit.grid_editor_document_id, "grid-document-1")
            self.assertEqual(audit.failure_category, "")
        create = self.grid.create_calls[0]
        self.assertEqual(create["content_format"], "markdown")
        self.assertTrue(create["idempotency_key"].startswith(f"datatracker-minutes-{self.minutes.pk}-"))

    def test_retry_after_remote_failure_reuses_the_same_idempotency_key(self):
        self.grid = FlakyGridEditorClient()
        with self._patch_import():
            failed = self.client.post(self.import_url)
            succeeded = self.client.post(self.import_url)

        self.assertEqual(failed.status_code, 502)
        self.assertEqual(succeeded.status_code, 201)
        self.assertEqual(len(self.grid.create_attempts), 2)
        self.assertEqual(
            self.grid.create_attempts[0]["idempotency_key"],
            self.grid.create_attempts[1]["idempotency_key"],
        )
        self.assertEqual(GridEditorMinutesMapping.objects.filter(meeting_minutes=self.minutes).count(), 1)

    def test_retry_after_datatracker_database_failure_reuses_the_same_idempotency_key(self):
        self.client.raise_request_exception = False
        with self._patch_import(), patch(
            "ietf.meeting.grid_editor_views.GridEditorMinutesMapping.objects.get_or_create",
            side_effect=DatabaseError("simulated Datatracker persistence failure"),
        ):
            failed = self.client.post(self.import_url)
        self.client.raise_request_exception = True
        with self._patch_import():
            succeeded = self.client.post(self.import_url)

        self.assertEqual(failed.status_code, 500)
        self.assertEqual(succeeded.status_code, 201)
        self.assertEqual(len(self.grid.create_calls), 2)
        self.assertEqual(
            self.grid.create_calls[0]["idempotency_key"],
            self.grid.create_calls[1]["idempotency_key"],
        )
        self.assertEqual(GridEditorMinutesMapping.objects.filter(meeting_minutes=self.minutes).count(), 1)

    def test_unauthorized_user_cannot_import(self):
        outsider = User.objects.create_user(
            username="grid-outsider", email="grid-outsider@example.org", password="test-password",
        )
        self.client.force_login(outsider)
        with self._patch_import():
            response = self.client.post(self.import_url)

        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.grid.create_calls, [])

        # Intent: A matching role in another group must fail before reading
        # minutes or creating a remote document. Source: DI-vogun.
        RoleFactory(name_id="chair", group=GroupFactory(), person=PersonFactory(user=outsider))
        with self.settings(GRID_EDITOR_AUTHORIZED_ROLES={"import": ("WG Chair",)}), patch(
            "ietf.meeting.grid_editor_views._minutes_source",
            side_effect=AssertionError("Denied import must not read minutes"),
        ):
            self.assertEqual(self.client.post(self.import_url).status_code, 403)
        self.assertFalse(GridEditorMinutesImport.objects.filter(meeting_minutes=self.minutes).exists())

    def test_reviewed_snapshot_remains_selected_after_later_live_edits(self):
        with self._patch_import():
            self.client.post(self.import_url)
        freeze_url = urlreverse(
            "ietf.meeting.grid_editor_views.freeze_review_snapshot",
            kwargs={"minutes_id": self.minutes.pk},
        )
        with patch("ietf.meeting.grid_editor_views.get_grid_editor_client", return_value=self.grid):
            freeze = self.client.post(freeze_url, {"label": "Reviewed"})

        self.assertEqual(freeze.status_code, 201)
        snapshot_id = freeze.json()["snapshot_id"]
        self.grid.live_content = b"# Later live edit\n"
        export_url = urlreverse(
            "ietf.meeting.grid_editor_views.export_review_snapshot",
            kwargs={"minutes_id": self.minutes.pk, "snapshot_id": snapshot_id},
        )
        for export_format in ("markdown", "text", "html"):
            with self.subTest(export_format=export_format), patch(
                "ietf.meeting.grid_editor_views.get_grid_editor_client", return_value=self.grid
            ):
                exported = self.client.get(export_url, {"format": export_format})
                self.assertEqual(exported.status_code, 200)
                self.assertEqual(exported.content, b"# Initial minutes\n")
                self.assertIn("attachment; filename=", exported["Content-Disposition"])
        self.assertEqual(
            GridEditorMinutesMapping.objects.get(meeting_minutes=self.minutes).current_review_snapshot_id,
            snapshot_id,
        )

    def test_open_response_does_not_expose_a_bootstrap_secret(self):
        GridEditorMinutesMapping.objects.create(
            meeting_minutes=self.minutes,
            grid_editor_document_id="grid-document-1",
            grid_editor_url="https://grid.example/?doc=grid-document-1",
            import_request_key="safe-import-key",
        )
        url = urlreverse(
            "ietf.meeting.grid_editor_views.open_minutes",
            kwargs={"minutes_id": self.minutes.pk},
        )
        response = self.client.get(url)

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "https://handoff.example/open/grid-document-1")
        self.assertNotIn("bootstrap-secret", response["Location"])
        self.assertNotIn("access_token", response["Location"])

    @override_settings(GRID_EDITOR_BROWSER_HANDOFF_PROVIDER=None)
    def test_open_fails_closed_without_a_browser_handoff_provider(self):
        GridEditorMinutesMapping.objects.create(
            meeting_minutes=self.minutes,
            grid_editor_document_id="grid-document-1",
            grid_editor_url="https://grid.example/?doc=grid-document-1",
            import_request_key="safe-import-key",
        )
        url = urlreverse(
            "ietf.meeting.grid_editor_views.open_minutes",
            kwargs={"minutes_id": self.minutes.pk},
        )

        response = self.client.get(url)

        self.assertEqual(response.status_code, 503)

    def test_unauthorized_user_is_denied_for_open_list_freeze_and_export(self):
        mapping = GridEditorMinutesMapping.objects.create(
            meeting_minutes=self.minutes,
            grid_editor_document_id="grid-document-1",
            grid_editor_url="https://grid.example/?doc=grid-document-1",
            import_request_key="safe-import-key",
        )
        snapshot = mapping.review_snapshots.create(
            grid_editor_snapshot_id="grid-snapshot-1",
            label="Reviewed",
        )
        outsider = User.objects.create_user(
            username="grid-outsider", email="grid-outsider@example.org", password="test-password",
        )
        self.client.force_login(outsider)
        urls = (
            ("get", urlreverse("ietf.meeting.grid_editor_views.open_minutes", kwargs={"minutes_id": self.minutes.pk})),
            ("get", urlreverse("ietf.meeting.grid_editor_views.list_review_snapshots", kwargs={"minutes_id": self.minutes.pk})),
            ("post", urlreverse("ietf.meeting.grid_editor_views.freeze_review_snapshot", kwargs={"minutes_id": self.minutes.pk})),
            ("get", urlreverse("ietf.meeting.grid_editor_views.export_review_snapshot", kwargs={"minutes_id": self.minutes.pk, "snapshot_id": snapshot.grid_editor_snapshot_id})),
        )

        for method, url in urls:
            with self.subTest(url=url):
                response = getattr(self.client, method)(url)
                self.assertEqual(response.status_code, 403)

        # Intent: Bound role checks must deny a same-role outsider while
        # preserving owning-group access to shared minutes. Source: DI-vogun.
        RoleFactory(name_id="chair", group=GroupFactory(), person=PersonFactory(user=outsider))
        RoleFactory(name_id="chair", group=self.session.group, person=self.secretary.person)
        SessionPresentationFactory(
            session=SessionFactory(group=self.session.group, meeting=self.session.meeting),
            document=self.minutes,
        )
        self.grid.snapshots[snapshot.grid_editor_snapshot_id] = self.grid.live_content
        with self.settings(GRID_EDITOR_AUTHORIZED_ROLES=dict.fromkeys(
            ("import", "open", "list", "freeze", "export"), ("WG Chair",),
        )):
            for method, url in urls:
                with self.subTest(url=url, user=outsider.username):
                    self.assertEqual(getattr(self.client, method)(url).status_code, 403)
            self.assertFalse(GridEditorLifecycleAudit.objects.filter(meeting_minutes=self.minutes).exists())

            self.client.force_login(self.secretary)
            with self._patch_import():
                self.assertEqual(self.client.post(self.import_url).status_code, 200)
                for (method, url), status in zip(urls, (302, 200, 201, 200)):
                    with self.subTest(url=url, user=self.secretary.username):
                        self.assertEqual(getattr(self.client, method)(url).status_code, status)

        with patch(
            "ietf.meeting.grid_editor_views._minutes_source",
            side_effect=AssertionError("Invalid ownership must fail before reading minutes"),
        ), patch(
            "ietf.meeting.grid_editor_views.get_grid_editor_client",
            side_effect=AssertionError("Invalid ownership must fail before editor access"),
        ):
            # Intent: Every route denies incomplete or conflicting ownership,
            # even with Secretariat configured for the action. Source: DI-vogun.
            for session in (
                SessionFactory(meeting=self.session.meeting),
                SessionFactory(group=self.session.group),
            ):
                presentation = SessionPresentationFactory(session=session, document=self.minutes)
                for method, url in (("post", self.import_url), *urls):
                    with self.subTest(url=url, session=session.pk):
                        self.assertEqual(getattr(self.client, method)(url).status_code, 403)
                presentation.delete()

            self.minutes.presentations.all().delete()
            for method, url in (("post", self.import_url), *urls):
                with self.subTest(url=url, session=None):
                    self.assertEqual(getattr(self.client, method)(url).status_code, 403)


    @override_settings(GRID_EDITOR_BASE_URL="https://grid.example")
    def test_collaborative_minutes_workspace_authorizes_embedded_handoff(self):
        # Intent: The host page points the iframe at Datatracker's authorized
        # launch route and keeps the one-time handoff out of its HTML. Source: DI-mukuf.
        workspace = urlreverse("ietf.meeting.grid_editor_views.collaborative_minutes", kwargs={"minutes_id": self.minutes.pk})
        editor = urlreverse("ietf.meeting.grid_editor_views.open_minutes", kwargs={"minutes_id": self.minutes.pk}) + "?view=embed"
        self.assertContains(self.client.get(workspace), "Start collaboration")
        with self._patch_import():
            self.assertEqual(self.client.post(self.import_url).status_code, 201)

        page = self.client.get(workspace)
        self.assertContains(page, editor)
        self.assertContains(page, "Freeze snapshot")
        self.assertNotContains(page, "handoff=fixture")
        launch = self.client.get(editor)
        self.assertEqual(launch.status_code, 302)
        self.assertEqual(launch["Location"], "https://grid.example/embed?doc=grid-document-1&handoff=fixture")
        self.assertIn("no-store", launch["Cache-Control"])

        outsider = User.objects.create_user(username="workspace-outsider", password="test-password")
        self.client.force_login(outsider)
        self.assertEqual(self.client.get(workspace).status_code, 403)
        self.assertEqual(self.client.get(editor).status_code, 403)
