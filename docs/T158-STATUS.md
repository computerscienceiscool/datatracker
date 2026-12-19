# T158 material-reference prototype checkpoint

Status: selection/reference, recipient display, and optional reference search
tested in isolation; not deployed.
Updated December 19, 2026. The original December 18 shutdown checkpoint was
work in progress with runtime tests pending.

Implemented an active slides/minutes picker, matching submitted-ID validation,
group-list add action, and management-page owner/revision display. Initial scope
is working-group recipients. Existing document records and their owning groups
are retained.

Validation: 47 tests passed in a disposable PostgreSQL database: 39 prototype
request/form tests plus 8 existing search regressions. Coverage includes
authenticated lookup, eligible/ineligible IDs,
mixed batches, deleted/archived slides, WG managers and non-managers,
Secretariat, CSRF and Origin enforcement, repeated adds, removal, unchanged
document/session/storage counts, and no grant of owner-session management.

The recipient group's Documents page now has a separate Related materials
section for explicitly referenced active slides and minutes owned elsewhere.
It shows title, type, owning group, and current record revision, and links to
the original document-detail page. No recipient meeting or session is needed.
Personal lists and automatic draft-tracking rules do not feed this section.
Owned materials remain in the existing document display. Deleted/archived
materials are omitted; removing a reference removes its related listing.

Ten display tests cover anonymous rendering, original-detail HTTP 200, the
unrelated-deck control, minutes, lifecycle exclusions, personal-list isolation,
automatic draft tracking, own-group duplication, current revision metadata,
reference removal, HTML escaping, and records without an owning group.
The revision test updates record metadata; it is not an upload/download test.

Search now offers an explicit `include_material_references` checkbox for the
WG filter. Default search remains owner-only. Opting in adds explicitly
referenced active slides/minutes to the existing ownership query, while keeping
title/type filters. References are matched in a primary-key subquery so a
document appears once. Personal lists and automatic draft rules do not extend
this scope. The Related materials section links to a search with both material
types and this option selected. Comma-separated groups and Area/Team recipient
references are not enabled.

Reference-inclusive searches bypass the ID cache so adds, removals, and lifecycle
changes are reflected on the next request. Ordinary searches keep caching.
This is a prototype correctness choice; large-data performance is unmeasured.
Twelve added tests cover search behavior, cache boundaries, exclusions, and the
group-to-search link. Eight existing tests cover the ordinary search, author,
RFC, duplicate-row, SQL-join, cache-key, query-count, and cached-order paths.

Testing exposed and corrected eligibility handling: slide and minutes lifecycle
states use their own type IDs, not the generic proceedings-material state.
The tests now use the states set by the normal upload code.

Remaining boundaries:

- Check the management template and autocomplete response in a browser.
- Review transaction/locking behavior when creating a group's first list.
- Review the optional search UI in a browser; no browser scripts were executed.
- Decide whether combined-group search and recipient labels are required.
- Check the Related materials table in a browser and evaluate large lists.
- Test the full normal revision-upload workflow before claiming file propagation.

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

Next: test the normal revision-upload/download workflow in isolation, keeping
storage deduplication and browser review as separate checks before deployment.
