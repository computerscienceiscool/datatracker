"""Reader-visible revision behavior through the normal slide upload route."""

import datetime
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from urllib.parse import urlsplit

from bs4 import BeautifulSoup
from django.conf import settings
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, override_settings
from django.urls import reverse

from ietf.blobdb.models import Blob
from ietf.community.models import CommunityList
from ietf.doc.models import Document, NewRevisionDocEvent, StoredObject
from ietf.doc.storage_utils import retrieve_bytes
from ietf.group.factories import GroupFactory, RoleFactory
from ietf.group.models import Group
from ietf.meeting.factories import MeetingFactory, SessionFactory
from ietf.meeting.models import Session, SlideSubmission
from ietf.person.factories import PersonFactory
from ietf.utils.test_utils import TestCase
from ietf.utils.timezone import date_today


REVISION_SCENARIOS = []


def sample_pdf(label):
    """A deterministic, one-page PDF with visible test text and a real xref."""
    text = label.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream = f"BT /F1 18 Tf 72 720 Td ({text}) Tj ET\n".encode("ascii")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        f"<< /Length {len(stream)} >>\nstream\n".encode() + stream + b"endstream",
    ]
    output = BytesIO()
    output.write(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = [0]
    for number, content in enumerate(objects, 1):
        offsets.append(output.tell())
        output.write(f"{number} 0 obj\n".encode() + content + b"\nendobj\n")
    xref = output.tell()
    output.write(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode())
    for offset in offsets[1:]:
        output.write(f"{offset:010d} 00000 n \n".encode())
    output.write(f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode())
    return output.getvalue()


@override_settings(MEETING_MATERIALS_SERVE_LOCALLY=True, BLOBDB_REPLICATION={"ENABLED": False})
class MaterialRevisionUploadTests(TestCase):
    settings_temp_path_overrides = TestCase.settings_temp_path_overrides + ["AGENDA_PATH"]

    @classmethod
    def setUpTestData(cls):
        area = Group.objects.get(acronym="farfut")
        cls.owner = GroupFactory(acronym="t158-rev-owner", name="T158 Revision Owner", parent=area)
        cls.recipients = [
            GroupFactory(acronym="t158-rev-a", name="T158 Recipient A", parent=area),
            GroupFactory(acronym="t158-rev-b", name="T158 Recipient B", parent=area),
        ]
        cls.author = PersonFactory(name="T158 Owner Chair", user__username="t158-rev-author")
        cls.recipient_manager = PersonFactory(name="T158 Recipient Chair", user__username="t158-rev-recipient")
        RoleFactory(group=cls.owner, person=cls.author, name_id="chair")
        for group in cls.recipients:
            RoleFactory(group=group, person=cls.recipient_manager, name_id="chair")
        future = date_today(datetime.UTC) + datetime.timedelta(days=30)
        meeting = MeetingFactory(number=f"interim-{future.year}-t158-revision-01", type_id="interim", date=future, populate_schedule=False, group_conflicts=[])
        cls.session = SessionFactory(meeting=meeting, group=cls.owner, add_to_schedule=False)

    def setUp(self):
        super().setUp()
        cache.clear()
        self.assertEqual(settings.BLOBDB_DATABASE, "default")
        self.assertFalse(settings.DATABASE_ROUTERS)
        self.author_client = Client(enforce_csrf_checks=True)
        self.author_client.force_login(self.author.user)
        self.recipient_client = Client(enforce_csrf_checks=True)
        self.recipient_client.force_login(self.recipient_manager.user)

    def csrf_post(self, client, url, data):
        self.assertEqual(client.get(url, secure=True).status_code, 200)
        token = client.cookies[settings.CSRF_COOKIE_NAME].value
        return client.post(url, data, secure=True, HTTP_ORIGIN="https://testserver", HTTP_X_CSRFTOKEN=token)

    def upload(self, title, content, doc=None, client=None):
        kwargs = {"num": self.session.meeting.number, "session_id": self.session.pk}
        if doc is not None:
            kwargs["name"] = doc.name
        url = reverse("ietf.meeting.views.upload_session_slides", kwargs=kwargs)
        response = self.csrf_post(client or self.author_client, url, {
            "title": title, "approved": "on",
            "file": SimpleUploadedFile("test-slides.pdf", content, content_type="application/pdf"),
        })
        errors = response.context["form"].errors if response.status_code == 200 else response.content[:200]
        self.assertEqual(response.status_code, 302, errors)
        return Document.objects.get(pk=doc.pk) if doc is not None else self.session.presentations.get(document__title=title).document

    def reference(self, doc):
        before = (Document.objects.count(), Session.objects.count(), StoredObject.objects.count(), Blob.objects.count())
        for group in self.recipients:
            url = reverse("ietf.community.views.manage_list", kwargs={"acronym": group.acronym})
            response = self.csrf_post(self.recipient_client, url, {"action": "add_materials", "materials": [str(doc.pk)]})
            self.assertEqual(response.status_code, 302)
        self.assertEqual(before, (Document.objects.count(), Session.objects.count(), StoredObject.objects.count(), Blob.objects.count()))

    def detail_url(self, doc, rev=None):
        kwargs = {"name": doc.name}
        if rev is not None:
            kwargs["rev"] = rev
        return reverse("ietf.doc.views_doc.document_main", kwargs=kwargs)

    def follow_pdf_from_detail(self, detail_url, expected):
        detail = Client().get(detail_url)
        self.assertEqual(detail.status_code, 200)
        links = BeautifulSoup(detail.content, "html.parser").find_all("a", href=True)
        candidates = [link["href"] for link in links if "/materials/" in link["href"] and ("pdf" in link.get_text().lower() or link.get("download", "").endswith(".pdf"))]
        self.assertTrue(candidates, "The rendered document detail has no PDF download link")
        url = candidates[0]
        response = Client().get(urlsplit(url).path)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"].split(";")[0], "application/pdf")
        self.assertEqual(response.content, expected)
        return {"detail_url": detail_url, "pdf_url": url, "status": response.status_code, "sha256": sha256(response.content).hexdigest()}

    def assert_recipient_reader(self, group, doc, control):
        page_url = reverse("ietf.group.views.group_documents", kwargs={"acronym": group.acronym})
        page = Client().get(page_url)
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, doc.title)
        self.assertNotContains(page, control.title)
        self.assertEqual([(item.pk, item.rev) for item in page.context["related_materials"]], [(doc.pk, doc.rev)])
        self.assertContains(page, f'href="{self.detail_url(doc)}"')
        search = Client().get(reverse("ietf.doc.views_search.search"), {
            "by": "group", "group": group.acronym, "doctypes": "slides",
            "include_material_references": "on", "name": "T158",
        })
        self.assertEqual(search.status_code, 200)
        self.assertEqual([(item.pk, item.rev) for item in search.context["docs"]], [(doc.pk, doc.rev)])
        self.assertContains(search, doc.title)
        self.assertNotContains(search, control.title)
        self.assertFalse(Session.objects.filter(group=group).exists())
        return page_url

    def test_normal_pdf_revision_preserves_reader_links_and_old_download(self):
        original = sample_pdf("T158 Shared revision 00")
        revised = sample_pdf("T158 Shared revision 01")
        control_bytes = sample_pdf("T158 Owner only control")
        shared = self.upload("T158 Shared Presentation", original)
        control = self.upload("T158 Owner Only Control", control_bytes)
        self.assertEqual(shared.rev, "00")
        self.reference(shared)
        stable_url = self.detail_url(shared)
        initial = self.follow_pdf_from_detail(stable_url, original)
        old_filename = shared.uploaded_filename
        doc_count = Document.objects.count()
        before_pages = [self.assert_recipient_reader(group, shared, control) for group in self.recipients]

        shared = self.upload("T158 Revised Shared Presentation", revised, doc=shared)
        self.assertEqual((shared.rev, shared.group_id), ("01", self.owner.pk))
        self.assertEqual(Document.objects.count(), doc_count)
        self.assertEqual(self.session.presentations.get(document=shared).rev, "01")
        self.assertEqual(self.session.presentations.get(document=control).rev, "00")
        self.assertEqual(self.detail_url(shared), stable_url)
        self.assertEqual(list(NewRevisionDocEvent.objects.filter(doc=shared).order_by("rev").values_list("rev", flat=True)), ["00", "01"])
        self.assertEqual(before_pages, [self.assert_recipient_reader(group, shared, control) for group in self.recipients])
        current = self.follow_pdf_from_detail(stable_url, revised)
        old = self.follow_pdf_from_detail(self.detail_url(shared, "00"), original)
        self.assertNotEqual(initial["pdf_url"], current["pdf_url"])
        self.assertEqual(initial["pdf_url"], old["pdf_url"])
        for filename, expected in ((old_filename, original), (shared.uploaded_filename, revised), (control.uploaded_filename, control_bytes)):
            self.assertEqual(retrieve_bytes("slides", filename), expected)
            self.assertEqual((Path(self.session.meeting.get_materials_path()) / "slides" / filename).read_bytes(), expected)
            self.assertTrue(StoredObject.objects.filter(store="slides", name=filename).exists())
        self.assertEqual(CommunityList.objects.filter(group__in=self.recipients, added_docs=shared).count(), 2)
        REVISION_SCENARIOS.append({"scenario": "normal_owner_pdf_revision", "document_id": shared.pk, "owner_id": self.owner.pk, "recipient_ids": [group.pk for group in self.recipients], "stable_detail_url": stable_url, "recipient_pages": before_pages, "initial": initial, "current": current, "old_revision": old, "current_revision": shared.rev, "control_revision": "00", "document_count_unchanged_on_revision": True, "normal_upload_route": True, "uploads_used_valid_csrf": True, "blob_replication_enabled": False})

    def test_recipient_manager_can_propose_but_cannot_auto_approve_owner_revision(self):
        original = sample_pdf("T158 Approved owner revision 00")
        proposed = sample_pdf("T158 Proposed revision")
        shared = self.upload("T158 Shared Presentation", original)
        self.reference(shared)
        self.assertFalse(self.session.can_manage_materials(self.recipient_manager.user))
        result = self.upload("T158 Recipient Proposal", proposed, doc=shared, client=self.recipient_client)
        self.assertEqual((result.rev, result.title), ("00", "T158 Shared Presentation"))
        proposal = SlideSubmission.objects.get(doc=shared, submitter=self.recipient_manager)
        self.assertEqual(proposal.status_id, "pending")
        self.assertEqual(retrieve_bytes("staging", proposal.filename), proposed)
        self.follow_pdf_from_detail(self.detail_url(result), original)
        REVISION_SCENARIOS.append({"scenario": "recipient_revision_proposal", "document_id": result.pk, "current_revision": result.rev, "proposal_status": proposal.status_id, "submitted_auto_approve": True, "published_pdf_unchanged": True})
