"""Supply an isolated historical slide and presenter for native browser checks."""

import hashlib
import json
from datetime import date
from pathlib import Path

from django.conf import settings
from django.db import transaction
from django.urls import reverse

from ietf.doc.models import Document, DocumentAuthor, NewRevisionDocEvent, State
from ietf.group.models import Group
from ietf.meeting.models import Meeting, Session, SessionPresentation
from ietf.person.models import Email, Person


assert settings.DATATRACKER_DISPOSABLE_RECONSTRUCTION
assert settings.SERVER_MODE == "test"
with transaction.atomic():
    group = Group.objects.get(acronym="cswg")
    meeting = Meeting.objects.create(number="interim-2099-cswg-recon-browser-01", type_id="interim",
                                     date=date(2099, 1, 1), time_zone="UTC")
    session = Session.objects.create(meeting=meeting, group=group, short="history",
                                     purpose_id="regular", type_id="regular")
    name = "slides-zz-disposable-reconstruction-browser-history"
    versions = {rev: f"{name}-{rev}.pdf" for rev in ("00", "01")}
    slides = Document.objects.create(name=name, type_id="slides", group=group, rev="00",
                                     title="Fictional reconstruction history", uploaded_filename=versions["00"])
    slides.states.add(State.objects.get(type_id="reuse_policy", slug="single"))
    presenter = Person.objects.create(name="Fictional History Presenter", ascii="Fictional History Presenter")
    email = Email.objects.create(person=presenter, address="zz-recon-browser-presenter@example.test",
                                 active=True, origin="test")
    DocumentAuthor.objects.create(document=slides, person=presenter, email=email)
    initial = NewRevisionDocEvent.objects.create(doc=slides, by=presenter, rev="00", type="new_revision")
    slides.save_with_history([initial])
    slides.rev = "01"
    slides.uploaded_filename = versions["01"]
    revised = NewRevisionDocEvent.objects.create(doc=slides, by=presenter, rev="01", type="new_revision")
    slides.save_with_history([revised])
    SessionPresentation.objects.create(session=session, document=slides, rev="01")

    target = Path(meeting.get_materials_path()) / "slides"
    target.mkdir(parents=True)
    previous_pdf = Path("ietf/meeting/test_procmat.pdf").read_bytes()
    (target / versions["00"]).write_bytes(previous_pdf)
    (target / versions["01"]).write_bytes(previous_pdf + b"\n% Fictional second revision.\n")

receipt = {
    "document": reverse("ietf.doc.views_doc.document_main", kwargs={"name": name}),
    "historical": reverse("ietf.doc.views_doc.document_main", kwargs={"name": name, "rev": "00"}),
    "download": f"/meeting/{meeting.number}/materials/{versions['00']}",
    "filename": versions["00"],
    "previous_sha256": hashlib.sha256(previous_pdf).hexdigest(),
    "presenter": presenter.name,
    "email": email.address,
}
Path(settings.MEDIA_ROOT, "reconstruction-fictional-browser.json").write_text(json.dumps(receipt))
