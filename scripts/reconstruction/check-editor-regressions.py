"""Run the existing Django editor suites with native fixtures in a clean test DB."""

import sys
import unittest
from unittest.mock import patch

from django.conf import settings
from django.db import connection
from django.test.utils import setup_databases, setup_test_environment, teardown_databases, teardown_test_environment

from ietf.utils.test_runner import load_and_run_fixtures


assert settings.DATATRACKER_DISPOSABLE_RECONSTRUCTION and settings.SERVER_MODE == "test"
assert connection.settings_dict["HOST"] == "/socket"
assert connection.settings_dict["TEST"]["NAME"] == "test_reconstruction_editor"
assert connection.settings_dict["NAME"] != connection.settings_dict["TEST"]["NAME"]

old_databases = None
setup_test_environment()
try:
    with patch("ietf.utils.mail.send_smtp"):
        old_databases = setup_databases(verbosity=0, interactive=False, aliases={"default"},
                                       serialized_aliases=set())
        assert connection.settings_dict["NAME"] == "test_reconstruction_editor"
        load_and_run_fixtures(1)
        suite = unittest.defaultTestLoader.loadTestsFromNames([
            "ietf.meeting.tests_grid_editor",
            "ietf.meeting.test_material_manager_editor_access",
        ])
        result = unittest.TextTestRunner(verbosity=2).run(suite)
finally:
    if old_databases is not None:
        teardown_databases(old_databases, verbosity=0)
    teardown_test_environment()
sys.exit(not result.wasSuccessful())
