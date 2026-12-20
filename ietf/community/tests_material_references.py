"""Group material references: lookup, submission, and permission boundaries."""

import datetime
from html import unescape
import re
from unittest.mock import patch

from django.conf import settings
from django.core.cache import cache
from django.test import Client
from django.urls import reverse
from django.utils.html import escape

from ietf.community.forms import AddDocumentsForm, AddReferencedMaterialsForm
from ietf.community.models import CommunityList
from ietf.doc.factories import ProceedingsMaterialDocFactory, WgDraftFactory
from ietf.doc.models import Document, State, StoredObject
from ietf.doc.views_search import SearchForm, retrieve_search_results, _search_cache_key
from ietf.group.factories import GroupFactory, RoleFactory
from ietf.group.models import Group
from ietf.meeting.factories import MeetingFactory, SessionFactory
from ietf.meeting.models import Meeting, Session, SessionPresentation
from ietf.person.factories import PersonFactory
from ietf.person.models import Person
from ietf.utils.test_utils import TestCase


class MaterialReferenceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        area = Group.objects.get(acronym="farfut")
        cls.owner = GroupFactory(acronym="t158-owner", name="T158 Owner", parent=area)
        cls.recipient = GroupFactory(acronym="t158-recipient", name="T158 Recipient", parent=area)
        cls.other = GroupFactory(acronym="t158-other", name="T158 Other", parent=area)
        cls.manager = PersonFactory(name="T158 Recipient Manager", user__username="t158-manager")
        cls.participant = PersonFactory(name="T158 Participant", user__username="t158-participant")
        cls.other_manager = PersonFactory(name="T158 Other Manager", user__username="t158-other-manager")
        cls.owner_manager = PersonFactory(name="T158 Owner Manager", user__username="t158-owner-manager")
        RoleFactory(group=cls.recipient, person=cls.manager, name_id="chair")
        RoleFactory(group=cls.other, person=cls.other_manager, name_id="chair")
        RoleFactory(group=cls.owner, person=cls.owner_manager, name_id="chair")
        states = [("slides", "active"), ("reuse_policy", "single")]
        cls.shared = ProceedingsMaterialDocFactory(
            name="slides-t158-shared", title="T158 Shared Presentation", type_id="slides",
            group=cls.owner, states=states, uploaded_filename="slides-t158-shared-00.pdf",
        )
        cls.control = ProceedingsMaterialDocFactory(
            name="slides-t158-owner-only", title="T158 Owner Only", type_id="slides",
            group=cls.owner, states=states,
        )
        cls.minutes = ProceedingsMaterialDocFactory(
            name="minutes-t158-owner", title="T158 Public Minutes", type_id="minutes",
            group=cls.owner, states=[("minutes", "active")],
        )
        cls.deleted = ProceedingsMaterialDocFactory(
            name="slides-t158-deleted", title="T158 Deleted Presentation", type_id="slides",
            group=cls.owner, states=[("slides", "deleted"), ("procmaterials", "active")],
        )
        cls.archived = ProceedingsMaterialDocFactory(
            name="slides-t158-archived", title="T158 Archived Presentation", type_id="slides",
            group=cls.owner, states=[("slides", "archived")],
        )
        cls.draft = WgDraftFactory(name="draft-t158-existing", group=cls.owner)
        meeting = MeetingFactory(
            number="interim-2026-t158-owner", type_id="interim",
            date=datetime.date(2026, 12, 19), populate_schedule=False, group_conflicts=[],
        )
        owner_session = SessionFactory(meeting=meeting, group=cls.owner, add_to_schedule=False)
        cls.owner_session = owner_session
        SessionPresentation.objects.create(session=owner_session, document=cls.shared, rev="00")
        SessionPresentation.objects.create(session=owner_session, document=cls.control, rev="00", order=1)

    def setUp(self):
        super().setUp()
        cache.clear()
        self.url = reverse("ietf.community.views.manage_list", kwargs={"acronym": self.recipient.acronym})
        self.lookup = reverse("ietf.community.views.search_materials")

    def manager_client(self, person=None, csrf=False):
        client = Client(enforce_csrf_checks=csrf)
        client.force_login((person or self.manager).user)
        return client

    def post(self, client, materials, **kwargs):
        return client.post(self.url, {"action": "add_materials", "materials": [str(d.pk) for d in materials]}, **kwargs)

    def reference_ids(self, group=None):
        return set(Document.objects.filter(communitylist__group=group or self.recipient).values_list("pk", flat=True))

    def test_lookup_includes_active_slides_and_minutes_only(self):
        response = self.manager_client().get(self.lookup, {"q": "T158"})
        self.assertEqual(response.status_code, 200)
        items = {item["id"]: item for item in response.json()}
        self.assertEqual(set(items), {self.shared.pk, self.control.pk, self.minutes.pk})
        self.assertIn(self.owner.name, items[self.shared.pk]["text"])
        self.assertEqual(items[self.shared.pk]["url"], reverse("ietf.doc.views_doc.document_main", kwargs={"name": self.shared.name}))

    def test_lookup_requires_login_and_handles_empty_search(self):
        self.assertEqual(Client().get(self.lookup, {"q": "T158"}).status_code, 302)
        self.assertEqual(self.manager_client().get(self.lookup, {"q": ""}).json(), [])

    def test_form_rejects_ineligible_or_mixed_ids(self):
        for documents in ([self.draft], [self.deleted], [self.archived], [self.shared, self.draft], [self.shared, self.deleted], []):
            with self.subTest(ids=[doc.pk for doc in documents]):
                form = AddReferencedMaterialsForm({"materials": [str(d.pk) for d in documents]})
                self.assertFalse(form.is_valid())
        self.assertFalse(AddReferencedMaterialsForm({"materials": ["99999999"]}).is_valid())
        self.assertFalse(AddReferencedMaterialsForm({"materials": ["invalid-id"]}).is_valid())

    def test_form_accepts_active_materials_and_legacy_picker_stays_draft_only(self):
        form = AddReferencedMaterialsForm({"materials": [str(self.shared.pk), str(self.minutes.pk)]})
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(set(form.cleaned_data["materials"]), {self.shared, self.minutes})
        self.assertFalse(AddDocumentsForm().fields["documents"].get_model_instances([str(self.shared.pk)]).exists())

    def test_manager_can_reference_without_copying_or_new_sessions(self):
        before = (Document.objects.count(), Meeting.objects.count(), Session.objects.count(), StoredObject.objects.count())
        original = Document.objects.filter(pk=self.shared.pk).values("group_id", "rev", "uploaded_filename", "time").get()
        client = self.manager_client()
        self.assertContains(client.get(self.url), "Reference existing material")
        self.assertEqual(self.post(client, [self.shared]).status_code, 302)
        self.assertEqual(self.reference_ids(), {self.shared.pk})
        self.assertEqual(before, (Document.objects.count(), Meeting.objects.count(), Session.objects.count(), StoredObject.objects.count()))
        self.assertEqual(original, Document.objects.filter(pk=self.shared.pk).values("group_id", "rev", "uploaded_filename", "time").get())
        self.assertFalse(Session.objects.filter(group=self.recipient).exists())
        self.assertEqual(SessionPresentation.objects.filter(document=self.shared).count(), 1)
        response = client.get(self.url)
        self.assertContains(response, self.shared.title)
        self.assertContains(response, self.owner.name)
        self.assertNotContains(response, self.control.title)

    def test_repeated_submission_is_idempotent(self):
        client = self.manager_client()
        for _ in range(2):
            self.assertEqual(self.post(client, [self.shared]).status_code, 302)
        self.assertEqual(CommunityList.objects.filter(group=self.recipient).count(), 1)
        clist = CommunityList.objects.get(group=self.recipient)
        self.assertEqual(clist.added_docs.count(), 1)

    def test_referencing_does_not_grant_owner_session_management(self):
        self.assertFalse(self.owner_session.can_manage_materials(self.manager.user))
        self.post(self.manager_client(), [self.shared])
        self.assertFalse(self.owner_session.can_manage_materials(self.manager.user))
        self.assertFalse(self.owner.role_set.filter(person=self.manager).exists())

    def test_minutes_can_be_referenced_without_a_recipient_session(self):
        self.assertEqual(self.post(self.manager_client(), [self.minutes]).status_code, 302)
        self.assertEqual(self.reference_ids(), {self.minutes.pk})
        self.assertFalse(Session.objects.filter(group=self.recipient).exists())

    def test_invalid_batch_has_no_partial_changes(self):
        client = self.manager_client()
        for bad in (self.draft, self.deleted):
            response = self.post(client, [self.shared, bad])
            self.assertEqual(response.status_code, 200)
            self.assertTrue(response.context["material_form"].errors)
            self.assertFalse(CommunityList.objects.filter(group=self.recipient).exists())

    def test_material_deleted_before_submission_is_rejected(self):
        self.shared.set_state(State.objects.get(type_id="slides", slug="deleted"))
        response = self.post(self.manager_client(), [self.shared])
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["material_form"].errors)
        self.assertFalse(self.reference_ids())

    def test_unauthorized_users_cannot_add_references(self):
        self.assertEqual(self.post(Client(), [self.shared]).status_code, 302)
        for person in (self.participant, self.other_manager, self.owner_manager):
            with self.subTest(user=person.user.username):
                self.assertEqual(self.post(self.manager_client(person), [self.shared]).status_code, 403)
        self.assertFalse(self.reference_ids())

    def test_secretariat_can_add_reference(self):
        secretary = Person.objects.get(user__username="secretary")
        self.assertEqual(self.post(self.manager_client(secretary), [self.shared]).status_code, 302)
        self.assertEqual(self.reference_ids(), {self.shared.pk})

    def test_csrf_is_required_and_valid_token_succeeds(self):
        client = self.manager_client(csrf=True)
        self.assertEqual(client.get(self.url, secure=True).status_code, 200)
        token = client.cookies[settings.CSRF_COOKIE_NAME].value
        self.assertEqual(self.post(client, [self.shared], secure=True, HTTP_ORIGIN="https://testserver").status_code, 403)
        self.assertFalse(self.reference_ids())
        self.assertEqual(self.post(client, [self.shared], secure=True, HTTP_ORIGIN="https://testserver", HTTP_X_CSRFTOKEN=token).status_code, 302)
        self.assertEqual(self.reference_ids(), {self.shared.pk})

    def test_wrong_origin_is_rejected_with_valid_csrf_token(self):
        client = self.manager_client(csrf=True)
        client.get(self.url, secure=True)
        token = client.cookies[settings.CSRF_COOKIE_NAME].value
        response = self.post(client, [self.shared], secure=True, HTTP_ORIGIN="https://unrelated.example", HTTP_X_CSRFTOKEN=token)
        self.assertEqual(response.status_code, 403)
        self.assertFalse(self.reference_ids())

    def test_removing_one_reference_preserves_other_group_and_document(self):
        other_list = CommunityList.objects.create(group=self.other)
        other_list.added_docs.add(self.shared)
        client = self.manager_client()
        self.post(client, [self.shared])
        response = client.post(self.url, {"action": "remove_document", "document": str(self.shared.pk)})
        self.assertEqual(response.status_code, 302)
        self.assertFalse(self.reference_ids())
        self.assertEqual(self.reference_ids(self.other), {self.shared.pk})
        self.assertTrue(Document.objects.filter(pk=self.shared.pk, group=self.owner).exists())
        self.assertEqual(SessionPresentation.objects.filter(document=self.shared).count(), 1)

    def test_unrelated_manager_cannot_remove_reference(self):
        self.post(self.manager_client(), [self.shared])
        response = self.manager_client(self.other_manager).post(self.url, {"action": "remove_document", "document": str(self.shared.pk)})
        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.reference_ids(), {self.shared.pk})

    def test_personal_and_non_wg_lists_cannot_use_new_action(self):
        client = self.manager_client()
        personal = reverse("ietf.community.views.manage_list", kwargs={"email_or_name": self.manager.email().address})
        self.assertEqual(client.post(personal, {"action": "add_materials", "materials": [str(self.shared.pk)]}).status_code, 403)
        secretary = self.manager_client(Person.objects.get(user__username="secretary"))
        for kind in ("area", "team"):
            group = GroupFactory(type_id=kind, acronym="t158-" + kind, parent=None)
            path = reverse("ietf.community.views.manage_list", kwargs={"acronym": group.acronym})
            self.assertNotContains(secretary.get(path), 'id="add_materials"')
            self.assertEqual(secretary.post(path, {"action": "add_materials", "materials": [str(self.shared.pk)]}).status_code, 403)

    def test_area_and_team_local_manager_permissions(self):
        from ietf.community.utils import can_manage_community_list
        from ietf.group.utils import can_manage_group

        for kind, role, expected in (("area", "ad", True), ("team", "chair", False)):
            with self.subTest(kind=kind):
                group = GroupFactory(type_id=kind, acronym="t158-permission-" + kind, parent=None)
                person = PersonFactory()
                RoleFactory(group=group, person=person, name_id=role)
                clist = CommunityList.objects.create(group=group)
                self.assertTrue(can_manage_group(person.user, group))
                self.assertEqual(can_manage_community_list(person.user, clist), expected)
                path = reverse("ietf.community.views.manage_list", kwargs={"acronym": group.acronym})
                client = self.manager_client(person)
                self.assertEqual(client.get(path).status_code, 200 if expected else 403)
                self.assertEqual(client.post(path, {"action": "add_materials", "materials": [str(self.shared.pk)]}).status_code, 403)
                self.assertFalse(clist.added_docs.exists())

    def test_area_and_team_document_feature_gate_and_reference_search(self):
        # Toggle type-wide features only inside the disposable transaction.
        for kind in ("area", "team"):
            with self.subTest(kind=kind):
                group = GroupFactory(type_id=kind, acronym="t158-display-" + kind, parent=None)
                clist = CommunityList.objects.create(group=group)
                clist.added_docs.add(self.shared)
                path = reverse("ietf.group.views.group_documents", kwargs={"acronym": group.acronym})
                features = group.features
                features.has_documents = False
                features.save(update_fields=["has_documents"])
                self.assertEqual(Client().get(path).status_code, 404)
                features.has_documents = True
                features.save(update_fields=["has_documents"])
                response = Client().get(path)
                self.assertContains(response, self.shared.title)
                self.assertNotContains(response, self.control.title)
                self.assertEqual(self.search_ids(group=group.acronym, include_material_references="on"), [self.shared.pk])

    def reference_fixture(self, kind="team", role="chair", suffix="one"):
        group = GroupFactory(type_id=kind, acronym="t158-page-" + kind + "-" + suffix, parent=None)
        person = PersonFactory()
        if role:
            RoleFactory(group=group, person=person, name_id=role)
        kwargs = {"acronym": group.acronym}
        return group, person, reverse("ietf.community.views.related_materials", kwargs=kwargs), reverse("ietf.community.views.manage_material_references", kwargs=kwargs)

    def test_dedicated_pages_read_without_documents_or_database_writes(self):
        from ietf.community.models import SearchRule
        for kind in ("area", "team", "wg"):
            group, person, page, manage = self.reference_fixture(kind, "ad" if kind == "area" else "chair")
            features = group.features
            features.has_documents = False
            features.save(update_fields=["has_documents"])
            before = (CommunityList.objects.count(), SearchRule.objects.count(), Document.objects.count(), SessionPresentation.objects.count())
            self.assertContains(Client().get(page), "No materials have been referenced")
            self.assertNotContains(Client().get(page), "material_form.media")
            self.assertContains(self.manager_client(person).get(manage), "Reference existing material")
            self.assertEqual(before, (CommunityList.objects.count(), SearchRule.objects.count(), Document.objects.count(), SessionPresentation.objects.count()))
            docs = reverse("ietf.group.views.group_documents", kwargs={"acronym": group.acronym})
            self.assertEqual(Client().get(docs).status_code, 404)
            self.assertEqual(Client().post(page).status_code, 405)
            self.assertEqual(self.manager_client(person).delete(manage).status_code, 405)

    def test_dedicated_curator_roles_and_legacy_team_separation(self):
        cases = [("area", "ad", True), ("area", "chair", False), ("team", "chair", True), ("team", "delegate", True), ("team", "member", False), ("wg", "chair", True), ("wg", "delegate", True), ("wg", "secr", True), ("wg", "ad", True)]
        for index, (kind, role, allowed) in enumerate(cases):
            with self.subTest(kind=kind, role=role):
                group, person, page, manage = self.reference_fixture(kind, role, str(index))
                client = self.manager_client(person)
                self.assertEqual(client.get(manage).status_code, 200 if allowed else 403)
                response = client.post(manage, {"action": "add_materials", "materials": [self.shared.pk]})
                self.assertEqual(response.status_code, 302 if allowed else 403)
                self.assertEqual(bool(self.reference_ids(group)), allowed)
                if kind == "team" and allowed:
                    old = reverse("ietf.community.views.manage_list", kwargs={"acronym": group.acronym})
                    self.assertEqual(client.get(old).status_code, 403)
                    self.assertEqual(client.post(old, {"action": "add_rule", "rule_type": "group"}).status_code, 403)

    def test_dedicated_secretariat_and_unrelated_denials(self):
        for kind in ("area", "team", "wg"):
            group, person, page, manage = self.reference_fixture(kind)
            self.assertEqual(Client().post(manage, {"action": "add_materials", "materials": [self.shared.pk]}).status_code, 302)
            for outsider in (self.participant, self.other_manager, self.owner_manager):
                self.assertEqual(self.manager_client(outsider).post(manage, {"action": "add_materials", "materials": [self.shared.pk]}).status_code, 403)
            secretary = self.manager_client(Person.objects.get(user__username="secretary"))
            self.assertEqual(secretary.post(manage, {"action": "add_materials", "materials": [self.shared.pk]}).status_code, 302)
            self.assertEqual(self.reference_ids(group), {self.shared.pk})

    def test_dedicated_add_search_remove_and_revision_links_for_all_types(self):
        other = CommunityList.objects.create(group=self.other)
        other.added_docs.add(self.shared)
        for kind in ("area", "team", "wg"):
            group, person, page, manage = self.reference_fixture(kind, "ad" if kind == "area" else "chair")
            client = self.manager_client(person)
            before = (Document.objects.count(), StoredObject.objects.count(), SessionPresentation.objects.count())
            for _ in range(2):
                self.assertEqual(client.post(manage, {"action": "add_materials", "materials": [self.shared.pk, self.minutes.pk]}).status_code, 302)
            self.assertEqual(before, (Document.objects.count(), StoredObject.objects.count(), SessionPresentation.objects.count()))
            response = Client().get(page)
            self.assertContains(response, self.shared.title)
            self.assertContains(response, self.minutes.title)
            self.assertNotContains(response, self.control.title)
            self.assertNotContains(response, "Manage material references")
            self.assertContains(client.get(page), "Manage material references")
            self.assertEqual(set(self.search_ids(group=group.acronym, include_material_references="on")), {self.shared.pk, self.minutes.pk})
            self.assertEqual(self.search_ids(group=group.acronym), [])
            self.shared._has_an_event_so_saving_is_allowed = True
            self.shared.rev = "01"
            self.shared.save()
            response = Client().get(page)
            self.assertContains(response, reverse("ietf.doc.views_doc.document_main", kwargs={"name": self.shared.name}))
            self.assertContains(response, "01")
            self.assertEqual(client.post(manage, {"action": "remove_material", "document": self.shared.pk}).status_code, 302)
            self.assertEqual(self.reference_ids(group), {self.minutes.pk})
            self.assertEqual(self.search_ids(group=group.acronym, include_material_references="on"), [self.minutes.pk])
            self.assertEqual(set(other.added_docs.values_list("pk", flat=True)), {self.shared.pk})

    def test_dedicated_csrf_on_add_and_remove(self):
        group, person, page, manage = self.reference_fixture()
        client = self.manager_client(person, csrf=True)
        client.get(manage, secure=True)
        token = client.cookies[settings.CSRF_COOKIE_NAME].value
        add = {"action": "add_materials", "materials": [self.shared.pk]}
        self.assertEqual(client.post(manage, add, secure=True, HTTP_ORIGIN="https://testserver").status_code, 403)
        self.assertEqual(client.post(manage, add, secure=True, HTTP_ORIGIN="https://unrelated.example", HTTP_X_CSRFTOKEN=token).status_code, 403)
        self.assertFalse(self.reference_ids(group))
        self.assertEqual(client.post(manage, add, secure=True, HTTP_ORIGIN="https://testserver", HTTP_X_CSRFTOKEN=token).status_code, 302)
        remove = {"action": "remove_material", "document": self.shared.pk}
        self.assertEqual(client.post(manage, remove, secure=True, HTTP_ORIGIN="https://testserver").status_code, 403)
        self.assertEqual(self.reference_ids(group), {self.shared.pk})
        self.assertEqual(client.post(manage, remove, secure=True, HTTP_ORIGIN="https://testserver", HTTP_X_CSRFTOKEN=token).status_code, 302)
        self.assertFalse(self.reference_ids(group))

    def test_dedicated_rejects_bad_batches_own_materials_and_nonmaterial_actions(self):
        group, person, page, manage = self.reference_fixture()
        client = self.manager_client(person)
        own = ProceedingsMaterialDocFactory(type_id="slides", group=group, states=[("slides", "active")])
        for ids in ([self.shared.pk, self.draft.pk], [self.shared.pk, self.deleted.pk], [self.shared.pk, own.pk], ["invalid"], [99999999], []):
            response = client.post(manage, {"action": "add_materials", "materials": ids})
            self.assertEqual(response.status_code, 200)
            self.assertTrue(response.context["material_form"].errors)
            self.assertFalse(CommunityList.objects.filter(group=group).exists())
        self.assertEqual(client.post(manage, {"action": "add_rule"}).status_code, 400)
        self.assertEqual(client.post(manage, {"action": "remove_material", "document": "invalid"}).status_code, 400)
        self.assertEqual(client.post(manage, {"action": "remove_material", "document": self.shared.pk}).status_code, 404)

    def test_dedicated_removal_cannot_touch_drafts_or_other_lists(self):
        group, person, page, manage = self.reference_fixture()
        clist = CommunityList.objects.create(group=group)
        clist.added_docs.add(self.draft, self.shared)
        client = self.manager_client(person)
        self.assertEqual(client.post(manage, {"action": "remove_material", "document": self.draft.pk}).status_code, 404)
        self.assertEqual(client.post(manage, {"action": "remove_material", "document": self.control.pk}).status_code, 404)
        self.assertEqual(self.manager_client(self.other_manager).post(manage, {"action": "remove_material", "document": self.shared.pk}).status_code, 403)
        self.shared.set_state(State.objects.get(type_id="slides", slug="deleted"))
        self.assertEqual(client.post(manage, {"action": "remove_material", "document": self.shared.pk}).status_code, 302)
        self.assertEqual(set(clist.added_docs.values_list("pk", flat=True)), {self.draft.pk})

    def test_dedicated_unsupported_types_and_parent_references_do_not_leak(self):
        group, person, page, manage = self.reference_fixture("rg")
        self.assertEqual(Client().get(page).status_code, 404)
        self.assertEqual(self.manager_client(Person.objects.get(user__username="secretary")).get(manage).status_code, 404)
        child = GroupFactory(parent=self.recipient)
        CommunityList.objects.create(group=self.recipient).added_docs.add(self.shared)
        child_page = reverse("ietf.community.views.related_materials", kwargs={"acronym": child.acronym})
        self.assertNotContains(Client().get(child_page), self.shared.title)

    def recipient_documents(self):
        return Client().get(reverse("ietf.group.views.group_documents", kwargs={"acronym": self.recipient.acronym}))

    def test_related_materials_empty_state_preserves_existing_message(self):
        response = self.recipient_documents()
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, 'id="related-materials"')
        self.assertContains(response, "No documents match your query.")

    def test_recipient_reader_sees_shared_material_and_owner_without_control(self):
        self.post(self.manager_client(), [self.shared])
        response = self.recipient_documents()
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'id="related-materials"')
        self.assertContains(response, self.shared.title)
        self.assertContains(response, self.owner.name)
        self.assertContains(response, "Revision")
        self.assertNotContains(response, self.control.title)
        self.assertNotContains(response, "No documents match your query.")
        self.assertEqual([doc.pk for doc in response.context["related_materials"]], [self.shared.pk])
        detail = reverse("ietf.doc.views_doc.document_main", kwargs={"name": self.shared.name})
        self.assertContains(response, 'href="' + detail + '"')
        self.assertEqual(Client().get(detail).status_code, 200)
        self.assertFalse(Session.objects.filter(group=self.recipient).exists())

    def test_related_materials_include_minutes_and_hide_ineligible_records(self):
        clist = CommunityList.objects.create(group=self.recipient)
        clist.added_docs.add(self.shared, self.minutes, self.deleted, self.archived, self.draft)
        response = self.recipient_documents()
        self.assertEqual(response.status_code, 200)
        ids = {doc.pk for doc in response.context["related_materials"]}
        self.assertEqual(ids, {self.shared.pk, self.minutes.pk})
        self.assertContains(response, self.shared.title)
        self.assertContains(response, self.minutes.title)
        self.assertNotContains(response, self.deleted.title)
        self.assertNotContains(response, self.archived.title)
        self.assertIn(self.draft.pk, [doc.pk for doc in response.context["docs_related"]])

    def test_personal_references_do_not_appear_on_group_page(self):
        personal = CommunityList.objects.create(person=self.manager)
        personal.added_docs.add(self.control)
        self.post(self.manager_client(), [self.shared])
        response = self.recipient_documents()
        self.assertEqual([doc.pk for doc in response.context["related_materials"]], [self.shared.pk])
        self.assertNotContains(response, self.control.title)

    def test_automatic_draft_tracking_remains_separate(self):
        clist = CommunityList.objects.create(group=self.recipient)
        clist.searchrule_set.create(rule_type="group", group=self.owner, state=State.objects.get(type_id="draft", slug="active"))
        response = self.recipient_documents()
        self.assertEqual(response.status_code, 200)
        self.assertIn(self.draft.pk, [doc.pk for doc in response.context["docs_related"]])
        self.assertFalse(response.context["related_materials"].exists())
        self.assertNotContains(response, 'id="related-materials"')

    def test_owned_material_is_not_duplicated_in_related_section(self):
        clist = CommunityList.objects.create(group=self.owner)
        clist.added_docs.add(self.shared)
        path = reverse("ietf.group.views.group_documents", kwargs={"acronym": self.owner.acronym})
        response = Client().get(path)
        self.assertEqual(response.status_code, 200)
        self.assertIn(self.shared.pk, [doc.pk for doc in response.context["docs"]])
        self.assertFalse(response.context["related_materials"].exists())
        self.assertNotContains(response, 'id="related-materials"')

    def test_related_display_reads_current_record_revision(self):
        self.post(self.manager_client(), [self.shared])
        before_count = Document.objects.count()
        self.shared._has_an_event_so_saving_is_allowed = True
        self.shared.title = "T158 Revised Shared Presentation"
        self.shared.rev = "01"
        self.shared.save()
        response = self.recipient_documents()
        self.assertContains(response, self.shared.title)
        document = response.context["related_materials"].get()
        self.assertEqual((document.pk, document.rev, document.group_id), (self.shared.pk, "01", self.owner.pk))
        self.assertEqual(Document.objects.count(), before_count)

    def test_removed_reference_disappears_from_related_display(self):
        client = self.manager_client()
        self.post(client, [self.shared])
        client.post(self.url, {"action": "remove_document", "document": str(self.shared.pk)})
        response = self.recipient_documents()
        self.assertNotContains(response, 'id="related-materials"')
        self.assertTrue(Document.objects.filter(pk=self.shared.pk).exists())

    def test_related_title_is_html_escaped(self):
        self.shared._has_an_event_so_saving_is_allowed = True
        self.shared.title = '<img src=x onerror="alert(1)"> T158'
        self.shared.save()
        self.post(self.manager_client(), [self.shared])
        response = self.recipient_documents()
        self.assertContains(response, escape(self.shared.title))
        self.assertNotContains(response, self.shared.title)

    def test_related_material_can_have_no_owning_group(self):
        self.shared._has_an_event_so_saving_is_allowed = True
        self.shared.group = None
        self.shared.save()
        self.post(self.manager_client(), [self.shared])
        response = self.recipient_documents()
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.shared.title)
        self.assertContains(response, "No owning group assigned")

    def material_search(self, **overrides):
        query = {
            "name": "T158", "by": "group", "group": self.recipient.acronym,
            "doctypes": ["slides", "minutes"],
        }
        query.update(overrides)
        response = Client().get(reverse("ietf.doc.views_search.search"), query)
        self.assertEqual(response.status_code, 200)
        return response

    def search_ids(self, **overrides):
        return [doc.pk for doc in self.material_search(**overrides).context["docs"]]

    def test_group_search_remains_owner_only_by_default(self):
        self.post(self.manager_client(), [self.shared])
        self.assertEqual(self.search_ids(), [])
        self.assertEqual(self.search_ids(include_material_references="false"), [])
        self.assertEqual(set(self.search_ids(group=self.owner.acronym)), {self.shared.pk, self.control.pk, self.minutes.pk, self.deleted.pk, self.archived.pk})

    def test_opt_in_search_finds_same_record_from_each_recipient_and_globally_once(self):
        self.post(self.manager_client(), [self.shared])
        other_list = CommunityList.objects.create(group=self.other)
        other_list.added_docs.add(self.shared)
        for group in (self.recipient, self.other):
            with self.subTest(group=group.acronym):
                self.assertEqual(self.search_ids(group=group.acronym.upper(), include_material_references="on"), [self.shared.pk])
        self.assertEqual(self.search_ids(by="", group="", name=self.shared.title), [self.shared.pk])

    def test_search_owned_and_referenced_union_does_not_duplicate_records(self):
        clist = CommunityList.objects.create(group=self.owner)
        clist.added_docs.add(self.shared)
        ids = self.search_ids(group=self.owner.acronym, include_material_references="on", name=self.shared.title)
        self.assertEqual(ids, [self.shared.pk])

    def test_reference_search_ignores_personal_rules_foreign_lists_and_ineligible_materials(self):
        clist = CommunityList.objects.create(group=self.recipient)
        clist.added_docs.add(self.shared, self.minutes, self.deleted, self.archived, self.draft)
        clist.searchrule_set.create(rule_type="group", group=self.owner, state=State.objects.get(type_id="draft", slug="active"))
        CommunityList.objects.create(person=self.manager).added_docs.add(self.control)
        CommunityList.objects.create(group=self.other).added_docs.add(self.control)
        ids = self.search_ids(include_material_references="on", activedrafts="on")
        self.assertEqual(set(ids), {self.shared.pk, self.minutes.pk})

    def test_reference_search_preserves_title_and_type_filters(self):
        self.post(self.manager_client(), [self.shared, self.minutes])
        self.assertEqual(self.search_ids(include_material_references="on", doctypes=["minutes"]), [self.minutes.pk])
        self.assertEqual(self.search_ids(include_material_references="on", doctypes=["slides"]), [self.shared.pk])
        self.assertEqual(self.search_ids(include_material_references="on", name="does-not-exist"), [])
        self.assertEqual(self.search_ids(include_material_references="on", doctypes=[]), [])

    def test_reference_search_does_not_expand_unsupported_or_combined_group_filters(self):
        for kind in ("rg",):
            group = GroupFactory(acronym="t158-search-" + kind, type_id=kind, parent=None)
            CommunityList.objects.create(group=group).added_docs.add(self.shared)
            self.assertEqual(self.search_ids(group=group.acronym, include_material_references="on"), [])
        for value in ("unknown-t158", self.recipient.acronym + "," + self.other.acronym):
            self.assertEqual(self.search_ids(group=value, include_material_references="on"), [])

    def test_reference_option_is_ignored_without_a_group_filter(self):
        for query in (
            {"by": "", "group": self.recipient.acronym},
            {"by": "group", "group": ""},
            {"by": "area", "area": self.owner.parent_id},
        ):
            with self.subTest(query=query):
                response = self.material_search(include_material_references="on", **query)
                self.assertFalse(response.context["form"].cleaned_data["include_material_references"])

    def test_reference_search_recomputes_add_remove_and_deleted_membership(self):
        query = {"include_material_references": "on"}
        self.assertEqual(self.search_ids(**query), [])
        manager = self.manager_client()
        self.post(manager, [self.shared])
        self.assertEqual(self.search_ids(**query), [self.shared.pk])
        manager.post(self.url, {"action": "remove_document", "document": str(self.shared.pk)})
        self.assertEqual(self.search_ids(**query), [])
        self.post(manager, [self.shared])
        self.shared.set_state(State.objects.get(type_id="slides", slug="deleted"))
        self.assertEqual(self.search_ids(**query), [])

    def test_reference_scope_bypasses_cache_but_default_search_retains_it(self):
        self.post(self.manager_client(), [self.shared])
        with patch("ietf.doc.views_search.retrieve_search_results", wraps=retrieve_search_results) as retrieve:
            for _ in range(2):
                self.assertEqual(self.search_ids(), [])
            self.assertEqual(retrieve.call_count, 1)
            for _ in range(2):
                self.assertEqual(self.search_ids(include_material_references="on"), [self.shared.pk])
            self.assertEqual(retrieve.call_count, 3)

    def test_reference_option_has_distinct_cache_key(self):
        common = {"by": "group", "group": self.recipient.acronym, "doctypes": ["slides"]}
        default = SearchForm(common)
        inclusive = SearchForm({**common, "include_material_references": "on"})
        self.assertTrue(default.is_valid(), default.errors)
        self.assertTrue(inclusive.is_valid(), inclusive.errors)
        self.assertNotEqual(_search_cache_key(default), _search_cache_key(inclusive))

    def test_related_material_search_link_selects_material_types_and_scope(self):
        self.post(self.manager_client(), [self.shared])
        page = self.recipient_documents()
        link = re.search(r'href="([^\"]+include_material_references=on)"', page.content.decode()).group(1)
        response = Client().get(unescape(link))
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].cleaned_data["include_material_references"])
        self.assertEqual({kind.pk for kind in response.context["form"].cleaned_data["doctypes"]}, {"slides", "minutes"})
        self.assertEqual([doc.pk for doc in response.context["docs"]], [self.shared.pk])
        self.assertContains(response, "Include materials explicitly referenced by this group")
        self.assertNotContains(response, self.control.title)

    def test_reference_search_keeps_multivalued_lists_out_of_outer_query(self):
        form = SearchForm({"by": "group", "group": self.recipient.acronym, "doctypes": ["slides"], "include_material_references": "on"})
        self.assertTrue(form.is_valid(), form.errors)
        queryset = retrieve_search_results(form)
        sql = str(queryset.query)
        outer_from = sql[sql.index(" FROM "):sql.index(" WHERE ")]
        self.assertNotIn("community_communitylist", outer_from)
        self.assertFalse(queryset.query.distinct)
