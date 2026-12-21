"""Regression checks for downloads through local and reverse-proxied sites."""
from django.test import SimpleTestCase, override_settings

from ietf.doc.views_doc import _material_browser_url


class MaterialBrowserURLTests(SimpleTestCase):
    @override_settings(MEETING_MATERIALS_SERVE_LOCALLY=True)
    def test_local_files_use_visitors_origin(self):
        path = "/meeting/example/materials/slides-example-00.pdf"
        for origin in ("http://vesta.example:3050", "http://127.0.0.1:8000"):
            with self.subTest(origin=origin):
                self.assertEqual(_material_browser_url(origin + path), path)
                self.assertEqual(
                    _material_browser_url(origin + path + "?download=1#page=2"),
                    path + "?download=1#page=2",
                )

    @override_settings(MEETING_MATERIALS_SERVE_LOCALLY=False)
    def test_external_serving_keeps_configured_url(self):
        url = "https://archive.example/meeting/example/materials/slides-00.pdf"
        self.assertEqual(_material_browser_url(url), url)

    @override_settings(MEETING_MATERIALS_SERVE_LOCALLY=True)
    def test_unrelated_urls_are_not_rewritten(self):
        for url in (
            "https://archive.example/proceedings/slides-00.pdf",
            "https://example.org/meeting/example/agenda",
            "https://example.org/doc/slides-example/",
            "file:///meeting/example/materials/slides-00.pdf",
        ):
            with self.subTest(url=url):
                self.assertEqual(_material_browser_url(url), url)
