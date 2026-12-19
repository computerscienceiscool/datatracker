# T158 material-reference prototype checkpoint

Status: selection/reference slice tested in isolation; not deployed.
Updated December 19, 2026. The original December 18 shutdown checkpoint was
work in progress with runtime tests pending.

Implemented an active slides/minutes picker, matching submitted-ID validation,
group-list add action, and management-page owner/revision display. Initial scope
is working-group recipients. Existing document records and their owning groups
are retained.

Validation: 17 Django request/form tests passed in a disposable PostgreSQL
database. Coverage includes authenticated lookup, eligible/ineligible IDs,
mixed batches, deleted/archived slides, WG managers and non-managers,
Secretariat, CSRF and Origin enforcement, repeated adds, removal, unchanged
document/session/storage counts, and no grant of owner-session management.

Testing exposed and corrected eligibility handling: slide and minutes lifecycle
states use their own type IDs, not the generic proceedings-material state.
The tests now use the states set by the normal upload code.

Remaining boundaries:

- Check the management template and autocomplete response in a browser.
- Review transaction/locking behavior when creating a group's first list.
- Add the recipient-facing related-materials display and search inclusion in
  later slices; those are not implemented here.

The live demonstration checkout, homepage, hierarchy, and database were not
changed by this prototype work. The code lives on a separate branch/checkout.

## Reproduce the request tests

Use a separate checkout with the project's dependencies and a PostgreSQL test
role allowed to create databases. Configure that checkout's ignored
`ietf/settings_local.py` for testing, including a nonproduction secret key,
`SERVER_MODE = "test"`, `ALLOWED_HOSTS = ["testserver"]`, and
`DJANGO_VITE = {"default": {"dev_mode": True}}` before Django starts.
Do not overwrite the settings of a running installation.

```sh
python ietf/manage.py shell --settings=settings_test < scripts/test-material-references-isolated.py
```

The runner loads standard reference fixtures in a uniquely named test database
and removes that database afterward. Vite emits development asset links for
framework template rendering; these tests do not execute browser JavaScript.

The runner also records a legacy behavior separately: the old draft picker
excludes slides from selection lookup, while its inherited form cleaner accepts
an existing slide ID. The new materials field explicitly checks submitted types
and states. This does not change or fully test the legacy submission workflow.

Next: review the isolated results, then implement recipient-facing material
display and search in a later slice before considering deployment.
