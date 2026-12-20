"""Serve only fictional fixtures in a disposable database; always clean up."""
import datetime
import json
import os
from pathlib import Path
import secrets
import socketserver
import tempfile
import time
import uuid
from wsgiref.simple_server import make_server, WSGIServer, WSGIRequestHandler

import requests_mock
from django.conf import settings
from django.core.management import call_command
from django.core.wsgi import get_wsgi_application
from django.db import connection, connections
from django.test.utils import setup_databases, teardown_databases, setup_test_environment, teardown_test_environment
from django.urls import reverse

assert settings.SETTINGS_MODULE.endswith("settings_t158_browser")
assert settings.BLOBDB_DATABASE == "default" and not settings.DATABASE_ROUTERS
assert not settings.BLOBDB_REPLICATION["ENABLED"]
run_dir = Path(os.environ.get("T158_BROWSER_RUN_DIR", "/tmp/t158-browser-run"))
run_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
name = "test_jj_t158_browser_" + uuid.uuid4().hex[:8]
connection.settings_dict["TEST"]["NAME"] = name
settings.DATABASES["default"]["TEST"]["NAME"] = name
old = None
server = None
setup_test_environment()
cleanup = {"database": name, "scope": "Fictional browser fixtures; no live deployment"}
try:
    with tempfile.TemporaryDirectory(prefix="t158-browser-materials-") as materials, requests_mock.Mocker():
        settings.AGENDA_PATH = materials
        old = setup_databases(verbosity=0, interactive=False, aliases={"default"}, serialized_aliases=set())
        assert connection.settings_dict["NAME"] == name
        call_command("loaddata", "names", verbosity=0)
        from ietf.utils.test_data import make_immutable_base_data
        make_immutable_base_data()
        from ietf.group.factories import GroupFactory, RoleFactory
        from ietf.group.models import Group
        from ietf.meeting.factories import MeetingFactory, SessionFactory
        from ietf.person.factories import PersonFactory
        from ietf.utils.timezone import date_today

        area = Group.objects.get(acronym="farfut")
        owner = GroupFactory(acronym="jj-demo-owner", name="JJ Demo Owner", parent=area)
        recipients = [GroupFactory(acronym="jj-demo-a", name="JJ Demo Recipient A", parent=area), GroupFactory(acronym="jj-demo-b", name="JJ Demo Recipient B", parent=area)]
        typed_recipients = os.environ.get("T158_BROWSER_TYPED_RECIPIENTS") == "1"
        if typed_recipients:
            recipients = [GroupFactory(acronym="jj-demo-" + kind, name="JJ Demo " + kind.title(), type_id=kind, parent=None) for kind in ("area", "team", "wg")]
        accounts = {}
        for key, groups in (("owner", [owner]), ("manager", recipients)):
            username = f"jj.browser.{key}@example.test"
            person = PersonFactory(name=f"JJ Browser {key.title()}", user__username=username, user__email=username)
            password = secrets.token_urlsafe(24)
            person.user.set_password(password)
            person.user.save()
            for group in groups:
                RoleFactory(group=group, person=person, name_id="ad" if group.type_id == "area" else "chair")
            accounts[key] = {"username": username, "password": password}
        future = date_today(datetime.UTC) + datetime.timedelta(days=30)
        meeting = MeetingFactory(number=f"interim-{future.year}-jj-browser-01", type_id="interim", date=future, city="Virtual", venue_name="JJ isolated browser demo", group_conflicts=[])
        session = SessionFactory(meeting=meeting, group=owner)
        manifest = {
            "base_url": settings.IDTRACKER_BASE_URL, "accounts": accounts,
            "database": name, "owner_group": owner.acronym,
            "recipient_groups": [group.acronym for group in recipients],
            "upload_path": reverse("ietf.meeting.views.upload_session_slides", kwargs={"num": meeting.number, "session_id": session.pk}),
            "revision_path_template": reverse("ietf.meeting.views.upload_session_slides", kwargs={"num": meeting.number, "session_id": session.pk, "name": "T158_DOCUMENT_NAME"}),
            "meeting_number": meeting.number, "session_id": session.pk,
            "recipient_manage_paths": [reverse("ietf.community.views.manage_list", kwargs={"acronym": group.acronym}) for group in recipients],
            "recipient_document_paths": [reverse("ietf.group.views.group_documents", kwargs={"acronym": group.acronym}) for group in recipients],
            "login_path": reverse("ietf.ietfauth.views.login"),
        }
        manifest["typed_recipients"] = typed_recipients
        manifest["recipient_types"] = [group.type_id for group in recipients]
        if typed_recipients:
            manifest["recipient_manage_paths"] = [reverse("ietf.community.views.manage_material_references", kwargs={"acronym": group.acronym}) for group in recipients]
            manifest["recipient_document_paths"] = [reverse("ietf.community.views.related_materials", kwargs={"acronym": group.acronym}) for group in recipients]
        manifest_path = run_dir / "manifest.json"
        manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
        manifest_path.chmod(0o600)
        from ietf.community.tests_material_revision_uploads import sample_pdf
        for filename, label in (("shared-00.pdf", "JJ Shared presentation revision 00"), ("shared-01.pdf", "JJ Shared presentation revision 01"), ("control.pdf", "JJ Owner only presentation")):
            (run_dir / filename).write_bytes(sample_pdf(label))

        class ThreadedServer(socketserver.ThreadingMixIn, WSGIServer):
            daemon_threads = True

        class ClosingHandler(WSGIRequestHandler):
            def finish(self):
                try:
                    super().finish()
                finally:
                    connections.close_all()

        host = os.environ.get("T158_BROWSER_BIND", "127.0.0.1")
        server = make_server(host, int(os.environ.get("T158_BROWSER_PORT", "18081")), get_wsgi_application(), server_class=ThreadedServer, handler_class=ClosingHandler)
        server.timeout = 1
        print("T158_BROWSER_READY " + str(manifest_path), flush=True)
        deadline = time.monotonic() + 900
        while not (run_dir / "stop").exists() and time.monotonic() < deadline:
            server.handle_request()
        cleanup["stop_requested"] = (run_dir / "stop").exists()
finally:
    if server is not None:
        server.server_close()
    if old is not None:
        assert connection.settings_dict["NAME"] == name
        teardown_databases(old, verbosity=0)
        cleanup["test_database_removed"] = True
    teardown_test_environment()
    cleanup["temporary_materials_removed"] = not Path(settings.AGENDA_PATH).exists()
    (run_dir / "cleanup.json").write_text(json.dumps(cleanup, indent=2) + "\n")
    print("T158_BROWSER_CLEANUP " + json.dumps(cleanup), flush=True)
