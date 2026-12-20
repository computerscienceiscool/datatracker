"""Cached Markdown materials preserve HTTP Accept representation boundaries."""
import datetime

from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from django.urls import reverse

from ietf.community.tests_material_revision_uploads import MaterialRevisionUploadTests
from ietf.meeting.models import Schedule, TimeSlot, SchedTimeSessAssignment


class MaterialsRepresentationCacheTests(MaterialRevisionUploadTests):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        meeting = cls.session.meeting
        schedule = Schedule.objects.create(meeting=meeting, owner=cls.author, name="jj-accept-cache")
        meeting.schedule = schedule
        meeting.save(update_fields=["schedule"])
        when = datetime.datetime.combine(meeting.date, datetime.time(15), tzinfo=datetime.UTC)
        slot = TimeSlot.objects.create(meeting=meeting, type_id="regular", time=when, duration=datetime.timedelta(hours=1))
        SchedTimeSessAssignment.objects.create(schedule=schedule, session=cls.session, timeslot=slot)

    def material(self, payload=None):
        if payload is None:
            payload = b"# JJ cache example\n\nFictional representation test.\n"
        url = reverse("ietf.meeting.views.upload_session_minutes", kwargs={"num": self.session.meeting.number, "session_id": self.session.pk})
        response = self.csrf_post(self.author_client, url, {"file": SimpleUploadedFile("jj-cache.md", payload, content_type="text/markdown")})
        self.assertEqual(response.status_code, 302)
        doc = self.session.presentations.get(document__type_id="minutes").document
        target = reverse("ietf.meeting.views.materials_document", kwargs={"num": self.session.meeting.number, "document": doc.name + "-00", "ext": ".md"})
        cache.clear()
        return target, payload

    def check_order(self, accepts):
        url, expected = self.material()
        reader = Client()
        for accept in accepts:
            response = reader.get(url, HTTP_ACCEPT=accept)
            self.assertEqual(response.status_code, 200)
            if accept == "text/html":
                self.assertEqual(response["Content-Type"].split(";")[0], "text/html")
                self.assertContains(response, '<h1 id="jj-cache-example">JJ cache example</h1>')
            else:
                self.assertEqual(response["Content-Type"].split(";")[0], "text/markdown")
                self.assertEqual(response.content, expected)
            self.assertIn("accept", response.get("Vary", "").lower().replace(" ", "").split(","))

    def test_cached_html_then_raw_markdown_stay_distinct(self):
        self.check_order(["text/html", "text/markdown", "text/html", "text/markdown"])

    def test_cached_raw_markdown_then_html_stay_distinct(self):
        self.check_order(["text/markdown", "text/html", "text/markdown", "text/html"])

    def test_rendered_markdown_sanitizes_link_protocols(self):
        payload = b"# JJ cache example\n\n[unsafe link](javascript:alert(1))\n\n[ordinary link](https://example.invalid/)\n"
        url, _ = self.material(payload)
        response = Client().get(url, HTTP_ACCEPT="text/html")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, '<h1 id="jj-cache-example">JJ cache example</h1>')
        self.assertNotContains(response, "javascript:")
        self.assertContains(response, 'href="https://example.invalid/"')
