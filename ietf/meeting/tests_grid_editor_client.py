from unittest.mock import Mock, patch
from types import SimpleNamespace

from django.test import SimpleTestCase
from django.test import override_settings

from ietf.meeting.grid_editor import GridEditorClient, GridEditorConfigurationError, GridEditorRemoteError, datatracker_browser_handoff
from ietf.meeting.grid_editor_views import _browser_handoff_url


def response(status_code, payload=None, content=b"", content_type="text/plain; charset=utf-8"):
    result = Mock(status_code=status_code, content=content, headers={"Content-Type": content_type})
    result.json.return_value = payload
    return result


def safe_handoff(*, user, document_id):
    return f"https://handoff.example/open/{document_id}"


def unsafe_handoff(*, user, document_id):
    return "https://grid.example/?access_token=legacy-bootstrap-shape"


def test_secret_resolver(reference):
    return f"test-credential-for-{reference}"


class GridEditorClientTests(SimpleTestCase):
    @override_settings(GRID_EDITOR_BROWSER_HANDOFF_PROVIDER="ietf.meeting.tests_grid_editor_client.safe_handoff")
    def test_browser_handoff_returns_the_provider_url_without_a_credential(self):
        mapping = SimpleNamespace(grid_editor_document_id="grid-document-1")

        handoff_url = _browser_handoff_url(mapping, user=SimpleNamespace())

        self.assertEqual(handoff_url, "https://handoff.example/open/grid-document-1")
        self.assertNotIn("access_token", handoff_url)

    @override_settings(GRID_EDITOR_BROWSER_HANDOFF_PROVIDER="ietf.meeting.tests_grid_editor_client.unsafe_handoff")
    def test_browser_handoff_rejects_legacy_bootstrap_query_parameter(self):
        mapping = SimpleNamespace(grid_editor_document_id="grid-document-1")

        with self.assertRaises(GridEditorConfigurationError):
            _browser_handoff_url(mapping, user=SimpleNamespace())

    def test_create_uses_bootstrap_only_for_lifecycle_session(self):
        bootstrap = "test-" + "server-only-credential"
        client = GridEditorClient("https://grid.example", bootstrap, timeout=5)
        lifecycle = response(200, {
            "expires_at": "2026-12-14T07:00:00Z",
            "capabilities": {"document_create": "create-capability"},
        })
        created = response(201, {
            "document_id": "grid-document-1",
            "editor_url": "https://grid.example/?doc=grid-document-1",
        })

        with patch("ietf.meeting.grid_editor.requests.request", side_effect=(lifecycle, created)) as request:
            document = client.create_document(
                participant_id="datatracker-17",
                title="Minutes",
                content="# Minutes\n",
                content_format="markdown",
                idempotency_key="datatracker-minutes-17-test",
            )

        self.assertEqual(document.document_id, "grid-document-1")
        lifecycle_call, create_call = request.call_args_list
        self.assertEqual(lifecycle_call.kwargs["headers"], {"X-Grid-Access-Token": bootstrap})
        self.assertEqual(create_call.kwargs["headers"]["Authorization"], "Bearer create-capability")
        self.assertNotIn("X-Grid-Access-Token", create_call.kwargs["headers"])
        self.assertNotIn(bootstrap, str(create_call.kwargs))
        self.assertEqual(create_call.kwargs["headers"]["Idempotency-Key"], "datatracker-minutes-17-test")

    def test_export_uses_document_read_capability_and_returns_snapshot_bytes(self):
        client = GridEditorClient("https://grid.example", "test-server-only-credential", timeout=5)
        lifecycle = response(200, {
            "expires_at": "2026-12-14T07:00:00Z",
            "capabilities": {"document_read": "read-capability"},
        })
        exported = response(200, content=b"# Frozen minutes\n", content_type="text/markdown; charset=utf-8")

        with patch("ietf.meeting.grid_editor.requests.request", side_effect=(lifecycle, exported)) as request:
            contents, content_type, status, expiry = client.export_snapshot(
                participant_id="datatracker-17",
                snapshot_id="grid-snapshot-1",
                export_format="markdown",
            )

        self.assertEqual(contents, b"# Frozen minutes\n")
        self.assertEqual(content_type, "text/markdown; charset=utf-8")
        self.assertEqual(status, 200)
        self.assertEqual(expiry, "2026-12-14T07:00:00Z")
        self.assertEqual(request.call_args_list[1].kwargs["headers"]["Authorization"], "Bearer read-capability")

    def test_browser_handoff_uses_bootstrap_only_for_server_request(self):
        bootstrap = "test-" + "server-only-credential"
        client = GridEditorClient("https://grid.example", bootstrap, timeout=5)
        created = response(201, {
            "document_id": "grid-document-1",
            "participant_id": "datatracker-17",
            "expires_at": "2026-12-14T07:00:00Z",
            "handoff_url": "https://grid.example/?doc=grid-document-1&handoff=opaque-one-time-value&participant_id=datatracker-17",
        })

        with patch("ietf.meeting.grid_editor.requests.request", return_value=created) as request:
            handoff = client.create_browser_handoff(
                participant_id="datatracker-17",
                document_id="grid-document-1",
                expires_in_seconds=120,
            )

        self.assertEqual(handoff.http_status, 201)
        self.assertIn("handoff=opaque-one-time-value", handoff.handoff_url)
        request_kwargs = request.call_args.kwargs
        self.assertEqual(request_kwargs["headers"], {"X-Grid-Access-Token": bootstrap})
        self.assertEqual(request_kwargs["json"]["document_id"], "grid-document-1")
        self.assertEqual(request_kwargs["json"]["participant_id"], "datatracker-17")
        self.assertNotIn(bootstrap, str(request_kwargs["json"]))

    @override_settings(
        GRID_EDITOR_BASE_URL="https://grid.example",
        GRID_EDITOR_BOOTSTRAP_SECRET_REFERENCE="grid-editor/bootstrap",
        GRID_EDITOR_BOOTSTRAP_SECRET_RESOLVER="ietf.meeting.tests_grid_editor_client.test_secret_resolver",
        GRID_EDITOR_BROWSER_HANDOFF_EXPIRY_SECONDS=120,
    )
    def test_configured_datatracker_provider_calls_document_bound_handoff(self):
        created = response(201, {
            "document_id": "grid-document-1",
            "participant_id": "datatracker-17",
            "expires_at": "2026-12-14T07:00:00Z",
            "handoff_url": "https://grid.example/?doc=grid-document-1&handoff=opaque-one-time-value&participant_id=datatracker-17",
        })
        user = SimpleNamespace(is_authenticated=True, pk=17)

        with patch("ietf.meeting.grid_editor.requests.request", return_value=created) as request:
            handoff_url = datatracker_browser_handoff(user=user, document_id="grid-document-1")

        self.assertIn("handoff=opaque-one-time-value", handoff_url)
        request_kwargs = request.call_args.kwargs
        self.assertEqual(request_kwargs["headers"], {"X-Grid-Access-Token": "test-credential-for-grid-editor/bootstrap"})
        self.assertEqual(request_kwargs["json"], {
            "document_id": "grid-document-1",
            "participant_id": "datatracker-17",
            "expires_in_seconds": 120,
        })


    def test_embedded_handoff_requires_compact_url_on_configured_origin(self):
        # Intent: An embedded launch must stay on the editor origin the host
        # uses to validate renewal messages. Source: DI-mukuf.
        client = GridEditorClient("https://grid.example", "fixture", timeout=5)
        subject = {"document_id": "grid-document-1", "participant_id": "datatracker-17", "expires_in_seconds": 120}
        payload = {"document_id": subject["document_id"], "participant_id": subject["participant_id"],
                   "expires_at": "2026-12-14T07:00:00Z"}
        with patch("ietf.meeting.grid_editor.requests.request", return_value=response(
            201, dict(payload, handoff_url="https://grid.example/embed?handoff=fixture")
        )) as request:
            handoff = client.create_browser_handoff(view="embed", **subject)
        self.assertEqual(handoff.handoff_url, "https://grid.example/embed?handoff=fixture")
        self.assertEqual(request.call_args.kwargs["json"], dict(subject, view="embed"))

        for url in ("https://other.example/embed?handoff=fixture", "https://grid.example/?handoff=fixture"):
            with self.subTest(url=url), patch("ietf.meeting.grid_editor.requests.request", return_value=response(
                201, dict(payload, handoff_url=url)
            )):
                with self.assertRaises(GridEditorRemoteError):
                    client.create_browser_handoff(view="embed", **subject)
