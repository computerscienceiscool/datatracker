import json
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from django.contrib.auth import get_user_model
from django.core.management import call_command, CommandError
from django.test import TestCase

from ietf.doc.models import Document, DocumentAuthor
from ietf.group.models import Group, Role
from ietf.meeting.models import Meeting, Session, SessionPresentation
from ietf.person.models import Email, Person


class ReconstructionSeedTests(TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.manifest = Path(self.directory.name, "fixture.json")
        self.bindings = Path(self.directory.name, "bindings.json")
        self.data = {
            "groups": [
                {"acronym": "zz-recon-wg", "name": "Fixture group", "parent": "zz-recon-area", "state": "proposed", "type": "wg"},
                {"acronym": "zz-recon-area", "name": "Fixture area", "parent": None, "state": "proposed", "type": "area"},
            ],
            "meetings": [{"number": "interim-2099-zz-recon", "type": "interim", "date": "2099-01-01",
                          "days": 1, "city": "Virtual", "country": "", "time_zone": "UTC"}],
            "sessions": [{"meeting": "interim-2099-zz-recon", "group": "zz-recon-wg", "short": "recon",
                          "name": "Fixture session", "purpose": "regular", "type": "regular",
                          "scheduled": "2099-01-01T18:00:00Z"}],
            "documents": [{"name": "slides-zz-recon-fictional", "type": "slides", "owner": "zz-recon-wg",
                           "title": "Fixture slides", "rev": "00", "filename": "slides-zz-recon-fictional-00.pdf",
                           "abstract": "Fictional metadata only.", "states": [["reuse_policy", "single"]]}],
            "associations": [{"meeting": "interim-2099-zz-recon", "group": "zz-recon-wg", "session_short": "recon",
                              "document": "slides-zz-recon-fictional", "rev": "00", "order": 0}],
            "authors": [{"document": "slides-zz-recon-fictional", "people": ["presenter"]}],
            "roles": [{"group": "zz-recon-wg", "role": "chair", "person": "operator"}],
        }
        self.presenter = Person.objects.create(name="Fictional Presenter", ascii="Fictional Presenter")
        account = get_user_model().objects.create_user(username="zz-recon-operator@example.test")
        self.operator = Person.objects.create(name="Fictional Operator", ascii="Fictional Operator", user=account)
        for suffix, person in (("presenter", self.presenter), ("operator", self.operator)):
            Email.objects.create(person=person, address=f"zz-recon-{suffix}@example.test", active=True, origin="test")
        self.bindings.write_text(json.dumps({"presenter": "zz-recon-presenter@example.test",
                                             "operator": "zz-recon-operator@example.test"}), encoding="utf-8")

    def seed(self, *, apply=True, **options):
        self.manifest.write_text(json.dumps(self.data), encoding="utf-8")
        stdout = StringIO()
        call_command("seed_reconstruction", str(self.manifest), bindings=str(self.bindings),
                     apply=apply, stdout=stdout, **options)
        return json.loads(stdout.getvalue())

    def test_preview_and_repeat_preserve_ids_timestamps_and_credit(self):
        self.assertFalse(self.seed(apply=False)["applied"])
        self.assertFalse(Group.objects.filter(acronym="zz-recon-wg").exists())
        self.assertEqual(self.seed()["changes"]["group.group"], 2)
        session = Session.objects.get(short="recon", group__acronym="zz-recon-wg")
        doc = Document.objects.get(name="slides-zz-recon-fictional")
        group = session.group
        original = (group.pk, group.time, session.pk, session.modified, doc.pk, doc.time,
                    doc.docevent_set.count(), group.groupevent_set.count())
        self.assertEqual(self.seed()["changes"], {})
        for record in (group, session, doc):
            record.refresh_from_db()
        self.assertEqual(original, (group.pk, group.time, session.pk, session.modified, doc.pk, doc.time,
                                    doc.docevent_set.count(), group.groupevent_set.count()))
        self.assertEqual(SessionPresentation.objects.filter(session=session, document=doc).count(), 1)
        self.assertEqual(doc.get_state_slug("reuse_policy"), "single")
        self.assertEqual(list(DocumentAuthor.objects.filter(document=doc).values_list("person_id", flat=True)),
                         [self.presenter.pk])
        self.assertEqual(list(Role.objects.filter(group=group, name_id="chair").values_list("person_id", flat=True)),
                         [self.operator.pk])
        self.assertIsNone(self.presenter.user_id)

    def test_ambiguous_existing_session_is_refused(self):
        self.seed()
        original = Session.objects.get(short="recon", group__acronym="zz-recon-wg")
        Session.objects.create(meeting=original.meeting, group=original.group, short=original.short,
                               purpose_id="regular", type_id="regular")
        with self.assertRaisesMessage(CommandError, "Ambiguous session"):
            self.seed()

    def test_missing_binding_rolls_back_prior_rows(self):
        self.bindings.write_text('{"operator":"zz-recon-operator@example.test"}', encoding="utf-8")
        with self.assertRaisesMessage(CommandError, "Missing explicit target email binding"):
            self.seed()
        self.assertFalse(Meeting.objects.filter(number="interim-2099-zz-recon").exists())
        self.assertFalse(Document.objects.filter(name="slides-zz-recon-fictional").exists())

    def test_collision_does_not_overwrite_metadata(self):
        self.seed()
        self.data["documents"][0]["title"] = "Different fixture title"
        with self.assertRaisesMessage(CommandError, "Conflicting document"):
            self.seed()
        self.assertEqual(Document.objects.get(name="slides-zz-recon-fictional").title, "Fixture slides")
