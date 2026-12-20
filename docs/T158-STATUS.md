# T158 material-reference prototype checkpoint

Status: selection/reference, recipient display, and optional reference search
tested in isolation, followed by a nine-step real-browser walkthrough; not deployed.
Updated December 19, 2026. The original December 18 shutdown checkpoint was
work in progress with runtime tests pending.

Implemented an active slides/minutes picker, matching submitted-ID validation,
group-list add action, and management-page owner/revision display. Initial scope
is working-group recipients. Existing document records and their owning groups
are retained.

Framework checkpoint: 50 tests passed in a disposable PostgreSQL database: 42 prototype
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
That earlier metadata test is now supplemented by two normal-upload integration
tests in `ietf/community/tests_material_revision_uploads.py`.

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

## Normal PDF revision scenarios

An owner WG chair uploads an initial shared PDF and an unrelated control PDF
through the existing slide form route with CSRF enforcement. Two recipient WGs
reference the shared record without extra sessions, documents, or stored files.
The owner then uploads a second PDF through the named document's revision route.
The same record reaches 01; both recipient pages and searches show that record
and revised title, and the original detail URL now links to the new PDF. The
00 detail snapshot still links to the exact old bytes. Both downloads return
HTTP 200 with application/pdf; filesystem and isolated blob-database bytes match the
uploads. The control remains at 00. Revision events record 00 and 01.

A recipient WG chair can propose a revision in this future unscheduled test
session, but submitting `approved=on` does not publish it. The server creates a
pending SlideSubmission, keeps the published record at 00, and serves its old
PDF unchanged. Approval of that proposal is not exercised.

These scenarios use temporary AGENDA_PATH directories, the disposable database
for blob storage, disabled blob replication, and the project's blocked external
requests/locmem email test setup. No upload, revision, storage, or download helper
is mocked. This slice adds tests and documentation only, not application code.
It does not prove production-backend deduplication, MinIO replication, browser
behavior, minutes revision behavior, or a team-approved MCP publication policy.

## Identical uploads versus references

A third integration scenario uploads the exact same 618-byte PDF with the same
title through two groups' sessions in different meetings. It creates two
Document records, two StoredObject metadata rows, two Blob rows each containing
the complete payload, and two filesystem files. Equal checksums do not merge
those uploads. Each layer has 1,236 logical payload bytes for the two initial
copies; physical storage consumption is not measured. Adding references to the
first record creates no additional document/session/storage rows. Revising it
to 01 leaves the independently uploaded record at 00 with its original PDF.

Source inspection agrees: Blob is unique by bucket/name, StoredObject by
store/name, and the replication path saves by name with checksum metadata.
Non-secret runtime inspection confirms StoredObjectBlobdbStorage backed by
PostgreSQL and a configured MetadataS3Storage replica. These storage source
files match the live checkout. The experiment disables replication and does
not measure S3/MinIO, PostgreSQL, or filesystem physical deduplication.

Testing exposed and corrected eligibility handling: slide and minutes lifecycle
states use their own type IDs, not the generic proceedings-material state.
The tests now use the states set by the normal upload code.

## Real-browser checkpoint

A fresh disposable instance passed nine headless Chrome walkthrough steps with
JavaScript enabled: actual owner/recipient logins, two PDF form uploads, Select2
selection and reference forms for two WGs, anonymous related-materials pages,
Bootstrap search criteria and opt-in scope toggles, a revision-01 form upload,
updated recipient links, and current/old PDF link clicks. No JavaScript errors
or local HTTP errors were recorded. External fonts/opaque browser requests were
blocked deliberately. The server, database, and temporary meeting files were
disposed after the run.

The initial browser run exposed a real search-control bug in doc-search.js:
String.prototype.trim(this.value) trims the empty prototype string, ignoring
the field value. Consequently the top Search button stayed disabled when the
name was empty even though a WG was selected. Changing it to this.value.trim()
fixed the behavior in the final fresh browser run. The browser script asserts
that button's enabled state before submitting a group-only search.

The corrected script was served directly from a temporary static overlay and
its served hash matched the checkout. Other assets came from an existing build
read-only. A production asset rebuild was not tested. Chrome exposed its inline
PDF-viewer HTML to automation, so the harness verifies the link click/status
and checks exact PDF bytes separately with its browser-context HTTP client.

Reproduction helpers: ietf/settings_t158_browser.py (explicit opt-in required),
scripts/run-material-reference-browser-server.py, and
scripts/check-material-reference-browser.cjs. Temporary account credentials
belong only in the private run manifest, never in committed evidence.
The nine browser steps are separate from the earlier 50 framework tests; the
framework suite was not rerun for this JavaScript-only application fix.

Remaining boundaries:

- JJ/team review of labels, owner/recipient roles, and the demonstrated flow.
- Review transaction/locking behavior when creating a group's first list.
- Other browsers, viewport sizes, production asset build, and external Vesta
  login/CSRF remain outside the completed isolated Chrome walkthrough.
- Decide whether combined-group search and recipient labels are required.
- Evaluate large lists; the browser fixture contains only two decks.
- Expand revision coverage to other formats, recipient/session arrangements, or
  pending-proposal approval if required; two PDF scenarios are verified above.
- Measure physical-backend deduplication only if needed; logical separate-upload
  behavior is verified above and must not be confused with physical disk usage.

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

Next: review a concise findings/decisions handoff with JJ and Steve; team
workflow decisions remain open before deployment.
