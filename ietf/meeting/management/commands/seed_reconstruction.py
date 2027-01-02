"""Reconcile explicitly reviewed metadata on a disposable developer database."""

import json
from collections import Counter
from pathlib import Path

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import IntegrityError, connection, transaction
from django.utils.dateparse import parse_date, parse_datetime

from ietf.doc.models import Document, DocumentAuthor, State
from ietf.group.models import Group, GroupFeatures, Role
from ietf.meeting.models import Meeting, Session, SessionPresentation
from ietf.name.models import MeetingTypeName
from ietf.person.models import Email


def read_json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise CommandError(f"Cannot read JSON input {Path(path).name}") from exc


def unique(rows, key, section):
    result = {}
    for row in rows:
        identity = key(row)
        if identity in result:
            raise CommandError(f"Duplicate {section} key: {identity}")
        result[identity] = row
    return result


def session_key(row):
    return row["meeting"], row["group"], row["short"]


def association_key(row):
    return row["meeting"], row["group"], row["session_short"]


class SeedReconciler:
    def __init__(self):
        self.changes = Counter()

    def exact(self, model, lookup, label):
        matches = list(model.objects.select_for_update().filter(**lookup)[:2])
        if len(matches) > 1:
            raise CommandError(f"Ambiguous {label}")
        return matches[0] if matches else None

    def require(self, model, lookup, label):
        result = self.exact(model, lookup, label)
        if result is None:
            raise CommandError(f"Missing {label}")
        return result

    def known(self, parent, field, slug):
        model = parent._meta.get_field(field).remote_field.model
        return self.require(model, {"pk": slug}, f"{model.__name__} lookup {slug}")

    def check(self, obj, desired, label):
        mismatches = [field for field, value in desired.items() if getattr(obj, field) != value]
        if mismatches:
            raise CommandError(f"Conflicting {label}: {', '.join(mismatches)}")

    def ensure(self, model, lookup, desired, label):
        current = self.exact(model, lookup, label)
        if current is not None:
            self.check(current, desired, label)
            return current, False
        current = model(**lookup, **desired)
        # Let the native fields validate the supplied data and FK choices.
        current.full_clean()
        current.save(force_insert=True)
        self.changes[model._meta.label_lower] += 1
        return current, True

    def groups(self, rows):
        waiting = unique(rows, lambda row: row["acronym"], "group")
        while waiting:
            ready = [key for key, row in waiting.items() if row["parent"] not in waiting]
            if not ready:
                raise CommandError("Cycle in input group parents")
            for key in ready:
                row = waiting.pop(key)
                parent = self.group(row["parent"]) if row["parent"] else None
                self.known(Group, "state", row["state"])
                self.known(Group, "type", row["type"])
                self.ensure(Group, {"acronym": key}, {
                    "name": row["name"], "parent_id": parent.pk if parent else None,
                    "state_id": row["state"], "type_id": row["type"],
                }, f"group {key}")

    def group(self, acronym):
        return self.require(Group, {"acronym": acronym}, f"group {acronym}")

    def meeting(self, number):
        return self.require(Meeting, {"number": number}, f"meeting {number}")

    def session(self, key):
        meeting, group, short = key
        return self.require(Session, {"meeting": self.meeting(meeting), "group": self.group(group),
                                      "short": short}, f"session {key}")

    def document(self, name):
        return self.require(Document, {"name": name}, f"document {name}")

    def records(self, data, abstracts):
        for slug, row in unique(data.get("meeting_types", []), lambda r: r["slug"], "meeting type").items():
            self.ensure(MeetingTypeName, {"slug": slug},
                        {field: row[field] for field in ("name", "desc", "used", "order")}, f"meeting type {slug}")
        # All other required lookups must exist in the developer baseline.
        for row in data.get("meetings", []):
            self.known(Meeting, "type", row["type"])
        for key, row in unique(data.get("features", []), lambda r: r["type"], "features").items():
            obj = self.require(GroupFeatures, {"type_id": key}, f"GroupFeatures {key}")
            self.check(obj, {"default_parent": row["default_parent"]}, f"GroupFeatures {key}")
            if obj.need_parent != row["need_parent"]:
                if row["need_parent"] is not False:
                    raise CommandError(f"Only the reviewed optional-parent adjustment is supported for {key}")
                obj.need_parent = False
                obj.save(update_fields=["need_parent"])
                self.changes["group.groupfeatures"] += 1
        self.groups(data.get("groups", []))
        for number, row in unique(data.get("meetings", []), lambda r: r["number"], "meeting").items():
            self.ensure(Meeting, {"number": number}, {
                "date": parse_date(row["date"]), "type_id": row["type"], "days": row["days"],
                "city": row["city"], "country": row["country"], "time_zone": row["time_zone"],
            }, f"meeting {number}")
        for key, row in unique(data.get("sessions", []), session_key, "session").items():
            scheduled = parse_datetime(row["scheduled"])
            if scheduled is None or scheduled.utcoffset() is None:
                raise CommandError(f"Session {key} requires a timezone-aware scheduled time")
            self.known(Session, "type", row["type"])
            self.known(Session, "purpose", row["purpose"])
            meeting, group, short = key
            self.ensure(Session, {"meeting": self.meeting(meeting), "group": self.group(group), "short": short},
                        {"name": row["name"], "purpose_id": row["purpose"], "type_id": row["type"],
                         "scheduled": scheduled}, f"session {key}")
        for name, row in unique(data.get("documents", []), lambda r: r["name"], "document").items():
            abstract = row.get("abstract", abstracts.get(name))
            if not isinstance(abstract, str):
                raise CommandError(f"Missing reviewed abstract for {name}")
            self.known(Document, "type", row["type"])
            doc, created = self.ensure(Document, {"name": name}, {
                "title": row["title"], "type_id": row["type"], "group_id": self.group(row["owner"]).pk,
                "rev": row["rev"], "uploaded_filename": row["filename"], "abstract": abstract,
            }, f"document {name}")
            for family, slug in row.get("states", []):
                state = self.require(State, {"type_id": family, "slug": slug}, f"state {family}={slug}")
                if created:
                    doc.states.add(state)
                elif set(doc.states.filter(type_id=family).values_list("pk", flat=True)) != {state.pk}:
                    raise CommandError(f"Conflicting document {name}: state {family}")
        seen_orders = set()
        for (key, name), row in unique(data.get("associations", []),
                                      lambda r: (association_key(r), r["document"]), "association").items():
            session, doc = self.session(key), self.document(name)
            order_key = (key, row["order"])
            if order_key in seen_orders or SessionPresentation.objects.filter(
                    session=session, order=row["order"]).exclude(document=doc).exists():
                raise CommandError(f"Conflicting association order for session {key}")
            seen_orders.add(order_key)
            if doc.rev != row["rev"]:
                raise CommandError(f"Association revision does not match current document {name}")
            self.ensure(SessionPresentation, {"session": session, "document": doc},
                        {"rev": row["rev"], "order": row["order"]}, f"association {key}/{name}")

    def identities(self, data, bindings):
        def email_for(key):
            if not isinstance(bindings.get(key), str) or not bindings[key].strip():
                raise CommandError(f"Missing explicit target email binding for {key}")
            return self.require(Email, {"address__iexact": bindings[key], "active": True},
                                f"active target email binding for {key}")

        for name, row in unique(data.get("authors", []), lambda r: r["document"], "authors").items():
            doc = self.document(name)
            emails = [email_for(key) for key in row["people"]]
            person_ids = [email.person_id for email in emails]
            if None in person_ids or len(set(person_ids)) != len(person_ids):
                raise CommandError(f"Invalid or duplicate author identity for {name}")
            existing = list(DocumentAuthor.objects.select_for_update().filter(document=doc).order_by("order", "pk"))
            if existing:
                if [(row.person_id, row.email_id) for row in existing] != [(e.person_id, e.pk) for e in emails]:
                    raise CommandError(f"Conflicting existing authors for {name}")
                continue
            for order, email in enumerate(emails):
                self.ensure(DocumentAuthor, {"document": doc, "person_id": email.person_id},
                            {"email_id": email.pk, "order": order}, f"author {name}/{order}")
        for group, role, person in unique(data.get("roles", []),
                  lambda r: (r["group"], r["role"], r["person"]), "role"):
            email = email_for(person)
            if not email.person_id or not email.person.user_id or not email.person.user.is_active:
                raise CommandError(f"Role binding {person} requires an active local account")
            self.known(Role, "name", role)
            self.ensure(Role, {"group": self.group(group), "name_id": role, "person_id": email.person_id},
                        {"email_id": email.pk}, f"role {group}/{role}/{person}")


class Command(BaseCommand):
    help = "Apply or preview exact stable-key seed metadata in an explicitly disposable PostgreSQL profile."

    def add_arguments(self, parser):
        parser.add_argument("manifest", help="Reviewed stable-key metadata JSON")
        parser.add_argument("--document-fixture", help="Private Django fixture supplying abstracts only")
        parser.add_argument("--bindings", help="Private logical-person to target-email JSON object")
        parser.add_argument("--without-identities", action="store_true", help="Run the metadata-only milestone")
        parser.add_argument("--apply", action="store_true", help="Commit the transaction; default rolls it back")

    def handle(self, *args, **options):
        if (not getattr(settings, "DATATRACKER_DISPOSABLE_RECONSTRUCTION", False)
                or settings.SERVER_MODE != "test" or connection.vendor != "postgresql"
                or not str(connection.settings_dict.get("HOST", "")).startswith("/")):
            raise CommandError("Use the explicit disposable PostgreSQL socket profile")
        if options["without_identities"] and options["bindings"]:
            raise CommandError("Choose private bindings or --without-identities")
        data = read_json(options["manifest"])
        if not isinstance(data, dict) or set(data) - {"groups", "features", "meeting_types", "meetings", "sessions",
                                                         "documents", "associations", "authors", "roles"}:
            raise CommandError("Unsupported seed manifest sections")
        if any(not isinstance(rows, list) for rows in data.values()):
            raise CommandError("Each seed manifest section must be an array")
        bindings = read_json(options["bindings"]) if options["bindings"] else {}
        if not isinstance(bindings, dict):
            raise CommandError("The private bindings file must be an object")
        if not options["without_identities"] and not bindings and (data.get("authors") or data.get("roles")):
            raise CommandError("Provide reviewed target identity bindings or --without-identities")
        try:
            abstracts = {}
            if options["document_fixture"]:
                supplied = unique([row["fields"] for row in read_json(options["document_fixture"])
                                   if row["model"] == "doc.document"], lambda r: r["name"], "fixture document")
                for doc in data.get("documents", []):
                    source = supplied.get(doc["name"])
                    if source is None:
                        continue
                    pairs = (("title", "title"), ("type", "type"), ("rev", "rev"), ("filename", "uploaded_filename"))
                    if any(doc[left] != source[right] for left, right in pairs):
                        raise CommandError(f"Private abstract fixture does not match {doc['name']}")
                    abstracts[doc["name"]] = source["abstract"]
            recon = SeedReconciler()
            with transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute("SELECT pg_advisory_xact_lock(%s)", [1680503])
                recon.records(data, abstracts)
                if not options["without_identities"]:
                    recon.identities(data, bindings)
                if not options["apply"]:
                    transaction.set_rollback(True)
        except (KeyError, TypeError, ValueError, ValidationError, IntegrityError) as exc:
            raise CommandError(f"Seed rejected ({type(exc).__name__}); no transaction committed") from exc
        self.stdout.write(json.dumps({"applied": options["apply"], "changes": dict(recon.changes),
                                      "identities_skipped": options["without_identities"]}, sort_keys=True))
