"""Run actual navigation/download tests against a disposable database only."""
import json
import os
from pathlib import Path
import unittest
from unittest.mock import patch
import uuid

import django
import requests_mock

assert os.environ.get("T122_NAVIGATION_CONFIRM") == "1"
assert os.environ.get("DJANGO_SETTINGS_MODULE") == "settings_t122_navigation"
django.setup()

from django.conf import settings
from django.core.management import call_command
from django.db import connection
from django.test.utils import setup_databases, setup_test_environment, teardown_databases, teardown_test_environment

assert settings.SERVER_MODE == "test"
assert settings.BLOBDB_DATABASE == "default" and not settings.DATABASE_ROUTERS
assert not settings.BLOBDB_REPLICATION["ENABLED"]
name = "test_jj_t122_team_chat_" + uuid.uuid4().hex[:8]
settings.DATABASES["default"].setdefault("TEST", {})["NAME"] = name
connection.settings_dict.setdefault("TEST", {})["NAME"] = name
result = {"scope": "Notepad mapping/access tests, existing embedded-workspace regression, and prior navigation/download regressions in disposable database",
          "database": name, "shared_records_changed": False, "database_removed": False}
old = None
setup_test_environment()
try:
    with requests_mock.Mocker(), patch("ietf.utils.mail.send_smtp"):
        old = setup_databases(verbosity=0, interactive=False, aliases={"default"}, serialized_aliases=set())
        assert connection.settings_dict["NAME"] == name
        call_command("loaddata", "names", verbosity=0)
        from ietf.utils.test_data import make_immutable_base_data
        make_immutable_base_data()
        suite = unittest.defaultTestLoader.loadTestsFromNames([
            "ietf.meeting.test_team_chat_navigation",
            "ietf.meeting.tests_models.SessionTests.test_chat_archive_url",
            "ietf.release.tests",
            "ietf.meeting.tests_views.ImportNotesTests",
            "ietf.utils.tests_hedgedoc.NoteTests",
            "ietf.meeting.test_material_manager_editor_access",
            "ietf.meeting.test_collaborative_notes_navigation",
            "ietf.meeting.tests_grid_editor.GridEditorMinutesIntegrationTests.test_collaborative_minutes_workspace_authorizes_embedded_handoff",
            "ietf.doc.test_local_material_navigation",
            "ietf.doc.test_material_downloads",
        ])
        outcome = unittest.TextTestRunner(verbosity=2).run(suite)
        result.update(tests_run=outcome.testsRun, failures=len(outcome.failures), errors=len(outcome.errors),
                      successful=outcome.wasSuccessful())
finally:
    if old is not None:
        teardown_databases(old, verbosity=0)
        result["database_removed"] = True
    teardown_test_environment()
    Path("/tmp/t122-team-chat-results.json").write_text(json.dumps(result, indent=2) + "\n")

raise SystemExit(0 if result.get("successful") else 1)
