"""Run selected Django meeting suites with native fixtures in a clean test DB."""

import sys
import unittest
from unittest.mock import patch

from django.conf import settings
from django.db import connection
from django.test import TestCase, TransactionTestCase
from django.test.runner import reorder_tests
from django.test.utils import iter_test_cases, setup_databases, setup_test_environment, teardown_databases, teardown_test_environment

from ietf.utils.test_runner import load_and_run_fixtures


assert settings.DATATRACKER_DISPOSABLE_RECONSTRUCTION and settings.SERVER_MODE == "test"
assert connection.settings_dict["HOST"] == "/socket"
assert connection.settings_dict["TEST"]["NAME"] == "test_reconstruction_editor"
assert connection.settings_dict["NAME"] != connection.settings_dict["TEST"]["NAME"]

test_modules = globals().get("test_modules", [
    "ietf.meeting.tests_grid_editor",
    "ietf.meeting.test_material_manager_editor_access",
])
old_databases = None
setup_test_environment()
try:
    with patch("ietf.utils.mail.send_smtp"):
        old_databases = setup_databases(verbosity=0, interactive=False, aliases={"default"},
                                       serialized_aliases=set())
        assert connection.settings_dict["NAME"] == "test_reconstruction_editor"
        load_and_run_fixtures(1)
        discovered = unittest.defaultTestLoader.loadTestsFromNames(test_modules)
        suite = unittest.TestSuite(reorder_tests(iter_test_cases(discovered), (TestCase, TransactionTestCase)))
        result = unittest.TextTestRunner(verbosity=2).run(suite)
finally:
    if old_databases is not None:
        teardown_databases(old_databases, verbosity=0)
    teardown_test_environment()
sys.exit(not result.wasSuccessful())
