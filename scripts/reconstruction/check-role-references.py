"""Audit native role navigation and generated references with fictional users."""

import csv
import json
from datetime import UTC, datetime, timedelta
from html.parser import HTMLParser
from io import StringIO
from unittest.mock import patch
from urllib.parse import urlsplit

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.sites.models import Site
from django.test import Client, RequestFactory
from django.urls import reverse
from icalendar import Calendar

from ietf.group.models import Group, Role
from ietf.meeting.models import Meeting, Schedule, SchedTimeSessAssignment, Session, TimeSlot
from ietf.meeting.views import generate_agenda_ical_precomp, render_important_dates_ical
from ietf.person.models import Email, Person


class Links(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.urls = set()
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            href = dict(attrs).get("href")
            if href:
                self.urls.add(href)


def client_for(key, role=None, group=None):
    address = f"zz-dt-reference-{key}@example.test"
    user = get_user_model().objects.create_user(username=address)
    person = Person.objects.create(name=f"Fictional {key.title()} Audit", ascii=f"Fictional {key.title()} Audit", user=user)
    email = Email.objects.create(person=person, address=address, active=True, origin="test")
    if role:
        Role.objects.create(person=person, group=group, name_id=role, email=email)
    client = Client(SERVER_NAME="127.0.0.1", SERVER_PORT="18080")
    client.force_login(user)
    return client, person


def role_reference_matrix():
    area = Group.objects.create(acronym="zz-dt-audit-area", name="Fictional audit area",
                                type_id="area", state_id="active")
    wg = Group.objects.create(acronym="zz-dt-audit-wg", name="Fictional audit group",
                              type_id="wg", state_id="active", parent=area)
    secretariat = Group.objects.get(acronym="secretariat")
    llc, _ = Group.objects.get_or_create(acronym="llc-staff", defaults={
        "name": "Fictional audit LLC staff", "type_id": "team", "state_id": "active",
    })
    cases = {
        "participant": (None, None, None),
        "director": ("ad", area, reverse("ietf.iesg.views.agenda_documents")),
        "chair": ("chair", wg, reverse("ietf.submit.views.approvals")),
        "reviewer": ("reviewer", wg, reverse("ietf.ietfauth.views.review_overview")),
        "secretariat": ("secr", secretariat, reverse("admin:iesg_telechatdate_changelist")),
        "staff": ("member", llc, reverse("ietf.stats.views.annual_report_inputs")),
    }
    protected_links = {link for _, _, link in cases.values() if link}
    observations = {}
    for key, (role, group, expected) in cases.items():
        client, person = client_for(key, role, group)
        response = client.get("/release/about")
        assert response.status_code == 200, (key, response.status_code)
        page = response.content.decode()
        links = Links(page).urls
        actual = links & protected_links
        assert actual == ({expected} if expected else set()), (key, sorted(actual))
        assert "Mailing list coming soon" in page, key
        assert not any("mailman3." in link or "mailarchive.ietf.org" in link for link in links), key
        observations[key] = {"role_link": expected, "unconfigured_mailing_placeholder": True}
        if key == "secretariat":
            assert "Secretariat" in page and "IETF secretariat" not in page
            observations[key]["menu_label"] = "Secretariat"
        if key == "chair":
            chair = person
    return observations, wg, chair


def exports(client, wg, chair):
    csv_url = reverse("ietf.group.views.group_leadership_csv", kwargs={"group_type": "wg"})
    response = client.get(csv_url)
    assert response.status_code == 200 and response["Content-Type"].startswith("text/csv")
    rows = list(csv.DictReader(StringIO(response.content.decode())))
    assert any(row["Groups"] == wg.acronym and row["Name"].startswith("Audit,") for row in rows)
    start = datetime(2099, 1, 2, 12, tzinfo=UTC)
    meeting = Meeting.objects.create(number="interim-2099-zz-dt-audit-01", type_id="interim",
                                     date=start.date(), time_zone="UTC")
    schedule = Schedule.objects.create(meeting=meeting, name="Fictional-audit", owner=chair)
    meeting.schedule = schedule
    meeting.save(update_fields=["schedule"])
    session = Session.objects.create(meeting=meeting, group=wg, name="Fictional reference audit",
                                     type_id="regular", purpose_id="regular", scheduled=start)
    slot = TimeSlot.objects.create(meeting=meeting, type_id="regular", name="Fictional slot",
                                   time=start, duration=timedelta(hours=1))
    SchedTimeSessAssignment.objects.create(schedule=schedule, session=session, timeslot=slot)
    calendar_url = reverse("ietf.meeting.views.agenda_ical",
                           kwargs={"num": meeting.number, "acronym": wg.acronym})
    response = client.get(calendar_url)
    assert response.status_code == 200 and response["Content-Type"].startswith("text/calendar"), (
        calendar_url, response.status_code, response["Content-Type"],
    )
    calendar = Calendar.from_ical(response.content)
    event, = calendar.walk("VEVENT")
    session_url = str(event["URL"])
    assert urlsplit(session_url).netloc == urlsplit(settings.IDTRACKER_BASE_URL).netloc, session_url
    assert urlsplit(session_url).path == reverse("ietf.meeting.views.session_details",
                                                kwargs={"num": meeting.number, "acronym": wg.acronym})
    product_id = str(calendar["PRODID"])
    assert str(event["UID"]) == f"ietf-{meeting.number}-{slot.pk}-{wg.acronym}"
    expected_prefix = f"-//{settings.DATATRACKER_SITE_NAME}//127.0.0.1 ical"
    assert product_id == f"{expected_prefix} agenda//EN"
    precomputed = Calendar.from_ical(generate_agenda_ical_precomp({"meeting": {}, "schedule": []}))
    assert str(precomputed["PRODID"]) == product_id
    request = RequestFactory().get("/", SERVER_NAME="127.0.0.1", SERVER_PORT="18080")
    important_dates = Calendar.from_ical(render_important_dates_ical([], request))
    assert str(important_dates["PRODID"]) == f"{expected_prefix} importantdates//EN"
    upcoming = client.get(reverse("ietf.meeting.views.upcoming_ical"))
    assert upcoming.status_code == 200 and upcoming["Content-Type"].startswith("text/calendar")
    upcoming_calendar = Calendar.from_ical(upcoming.content)
    assert str(upcoming_calendar["PRODID"]) == f"{expected_prefix} upcoming//EN"
    return {"leadership_csv": csv_url, "fictional_chair_in_csv": True,
            "icalendar": calendar_url, "calendar_material_url": session_url,
            "calendar_prodids": {"traditional": product_id, "precomputed": str(precomputed["PRODID"]),
                                 "important_dates": str(important_dates["PRODID"]),
                                 "upcoming": str(upcoming_calendar["PRODID"])},
            "agenda_event_uid_preserved": True}


def account_email(client):
    site = Site.objects.get_current()
    site.domain = "reconstruction-mail.example.test"
    site.save(update_fields=["domain"])
    Site.objects.clear_cache()
    reset = reverse("ietf.ietfauth.views.password_reset")
    with patch("ietf.utils.mail.test_mode", True), patch("ietf.utils.mail.send_smtp") as delivery:
        response = client.post(reset, {"username": "zz-dt-reference-participant@example.test"})
        assert response.status_code == 200
        delivery.assert_called_once()
    message = delivery.call_args.args[0]
    body = message.get_payload(decode=True).decode()
    reset_origin = f"https://{site.domain}"
    assert f"{reset_origin}{reset}confirm/" in body
    signature = f"The {settings.DATATRACKER_SITE_NAME} login manager"
    assert signature in body and "IETF Secretariat" not in body
    return {"reset_route": reset, "reset_link_origin": reset_origin,
            "configured_signature": signature, "captured_without_smtp": True}


assert settings.DATATRACKER_DISPOSABLE_RECONSTRUCTION and settings.SERVER_MODE == "test"
roles, group, chair = role_reference_matrix()
anonymous = Client(SERVER_NAME="127.0.0.1", SERVER_PORT="18080")
print(json.dumps({"role_navigation": roles, "exports": exports(anonymous, group, chair),
                  "account_email": account_email(anonymous)}, sort_keys=True))
