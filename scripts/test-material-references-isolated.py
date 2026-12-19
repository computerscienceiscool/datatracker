"""Run the prototype's Django tests in a uniquely named disposable database."""
import json
import unittest
import uuid

from django.conf import settings
from django.core.management import call_command
from django.db import connection
from django.test.utils import setup_databases, teardown_databases, setup_test_environment, teardown_test_environment

assert settings.SETTINGS_MODULE.endswith("settings_test")
assert settings.BLOBDB_DATABASE == "default" and not settings.DATABASE_ROUTERS
name = "test_jj_t158_proto_" + uuid.uuid4().hex[:8]
connection.settings_dict["TEST"]["NAME"] = name
settings.DATABASES["default"]["TEST"]["NAME"] = name
settings.SERVER_MODE = "test"
settings.EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
settings.CELERY_TASK_ALWAYS_EAGER = True
settings.CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "LOCATION": name}}
settings.DJANGO_VITE = {"default": {"dev_mode": True}}
results = {"database": name, "scope": "Isolated prototype framework requests; no live deployment or browser execution"}
old = None
setup_test_environment()
try:
    print("Creating isolated prototype test database...", flush=True)
    old = setup_databases(verbosity=0, interactive=False, aliases={"default"}, serialized_aliases=set())
    assert connection.settings_dict["NAME"] == name
    call_command("loaddata", "names", verbosity=0)
    from ietf.utils.test_data import make_immutable_base_data
    make_immutable_base_data()
    suite = unittest.defaultTestLoader.loadTestsFromNames([
        "ietf.community.tests_material_references",
        "ietf.community.tests_material_revision_uploads",
    ])
    results["prototype_test_count"] = suite.countTestCases()
    regression_methods = [
        "test_search", "test_search_became_rfc", "test_search_by_author",
        "test_search_results_are_not_duplicated",
        "test_search_does_not_join_multivalued_relations", "test_search_cache_key",
        "test_search_query_count_does_not_grow_with_results",
        "test_search_cache_hit_preserves_row_order",
    ]
    results["existing_search_regressions"] = regression_methods
    suite.addTests(unittest.defaultTestLoader.loadTestsFromNames([
        "ietf.doc.tests.SearchTests." + name for name in regression_methods
    ]))
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    results.update(tests_run=result.testsRun, failures=[str(t) for t, _ in result.failures], errors=[str(t) for t, _ in result.errors], successful=result.wasSuccessful())
    from ietf.community.tests_material_revision_uploads import REVISION_SCENARIOS, STORAGE_SCENARIOS
    results["revision_scenarios"] = REVISION_SCENARIOS
    results["identical_upload_scenarios"] = STORAGE_SCENARIOS

    # Observe the legacy path separately from the prototype's acceptance tests.
    from ietf.community.forms import AddDocumentsForm
    from ietf.doc.factories import ProceedingsMaterialDocFactory
    material = ProceedingsMaterialDocFactory(type_id="slides", name="slides-legacy-type-observation", title="Legacy type observation", group=None)
    field = AddDocumentsForm().fields["documents"]
    form = AddDocumentsForm({"documents": [str(material.pk)]})
    accepted = form.is_valid()
    results["legacy_draft_field"] = {"slide_in_selection_lookup": field.get_model_instances([str(material.pk)]).exists(), "form_clean_accepts_slide_id": accepted, "errors": dict(form.errors)}
finally:
    if old is not None:
        assert connection.settings_dict["NAME"] == name
        teardown_databases(old, verbosity=0)
        results["test_database_removed"] = True
    teardown_test_environment()
    print("T158_PROTOTYPE_JSON " + json.dumps(results), flush=True)
if not results.get("successful"):
    raise SystemExit(1)
