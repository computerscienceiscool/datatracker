# Local slide and minutes navigation — approved change and proof

December 23, 2026 · Personal TODO 122

**Later update:** JJ subsequently accepted an informational mailing-list
placeholder. That separate search-page change is recorded in the
[change plan](datatracker-ietf-reference-removal-plan.md). The proof below
retains the scope of the original navigation implementation.

**December 25 follow-up:** The existing deck title on the slide proposal
page now uses the canonical record route too. The separate **Propose
revision** action still points to the existing revision form. See the
[Stream A report](coordination-169/site-cleanup-status.md) for the focused
test results and verification limits of that follow-up.

JJ explicitly approved opening slide search results, session slide titles,
and session minutes titles on their existing local document-record pages.
Internal navigation must be root-relative; the explicit PDF button must
continue downloading the file. Existing document URLs and revisions must survive.

## Change

- `ietf/templates/doc/search/search_result_row.html`: slide rows use the existing
  `ietf.doc.views_doc.document_main` named route. Other document types still
  use their existing destinations. The shared model URL builder was not changed.
- `ietf/templates/meeting/session_details_panel.html`: slide titles use the
  canonical route already generated for the adjacent document identifier.
  Minutes titles use that route; other artifact types retain their old behavior.
- `ietf/doc/test_local_material_navigation.py`: four regression tests exercise
  real HTTP search/session rendering, slide/minutes titles under localhost and
  Vesta-style Host headers, draft/RFC search controls, and unchanged agenda links.

No URL pattern, setting, permission, record, summary, author list, revision,
PDF, or minutes Markdown was changed. No mailing-list signup or placeholder
has been added yet. Inherited search buttons, footer, and other IETF links
remain for the separate decisions in the [change plan](datatracker-ietf-reference-removal-plan.md).

## Seven regression tests passed

The four new navigation tests and the three existing
`ietf.doc.test_material_downloads` tests all passed: seven tests, zero failures
or errors. The existing tests retain configured external-serving behavior and
avoid rewriting unrelated URLs.

The guarded runner created its own database, loaded names and immutable base
fixtures, ran the real test modules, and removed its database. It uses test
settings with blob replication disabled and blob data directed into that test
database. Requests and outbound mail are mocked. No roles/accounts or data were
written into the shared development database.

[Exact regression result](evidence/local-material-navigation/regression-results.json).
This was a focused unittest suite after Django database setup; it is not a
claim that the repository's entire lint/system-check/test suite was run.

## Thirty-one real local browser checks passed

An isolated anonymous Chrome profile performed actual navigation and downloads:

- Both exact MCP 503 slide searches return root-relative record links; clicking
  each reaches the right page and its complete approved summary can be expanded.
- Both session slide-title links and the minutes-title link reach their
  canonical records on localhost.
- Both explicit PDF buttons trigger browser download events. Downloaded bytes
  match the two original source-manifest hashes.
- Existing revision `00` and history URLs still return HTTP 200 for both decks.
- Minutes Markdown remains accessible with its original hash.
- Before/after GET snapshots show unchanged document metadata, revision metadata,
  document identities, and all three existing session-material associations.
  This is not a comprehensive audit of every historical database field.
- Temporary downloads are removed. Nothing is saved in JJ's Downloads folder.

[Full browser result and before/after snapshots](evidence/local-material-navigation/browser-results.json).
The browser harness blocks external and non-GET browser requests. These were
assistant-run checks; they do not imply JJ personally reran them.

The first browser-check attempt expected the full summary to be visible without
expansion. The page intentionally shows a collapsed snippet. The harness was
corrected to click the existing Expand button and still require the complete
summary to become visible. The application was not changed to bypass that check.
[Initial attempt](evidence/local-material-navigation/browser-initial-summary-attempt.json).

## Origins and runtime boundary

The regression tests exercised two Host headers: `localhost:8000` and
`vesta.example:3050`. The actual Chrome run used `http://127.0.0.1:8000`.
An actual connection attempt to `http://vesta.d4.t7a.org:3050/` was refused.
This run therefore does not prove live external Vesta navigation. The SSH
tunnel was not changed or re-created as part of this task.

Only the verified local Django Python web process was reloaded to load
templates: old PID `27983`, new PID `30139` at that time. Container services,
settings, database, editor service, and Vesta were not restarted. PIDs are a
record of this reload, not permanent process identifiers. Local startup log:
`/tmp/t122-navigation-web-refresh.log` inside the app container.

## Reproduction

From the Datatracker repository, using its already running development container:

```sh
docker cp docs/evidence/local-material-navigation/settings_t122_navigation.py datatracker-app-1:/tmp/settings_t122_navigation.py
docker cp docs/evidence/local-material-navigation/run_t122_navigation.py datatracker-app-1:/tmp/run_t122_navigation.py
docker exec -e T122_NAVIGATION_CONFIRM=1 -e DJANGO_SETTINGS_MODULE=settings_t122_navigation -e PYTHONPATH=/tmp:/workspace -w /workspace datatracker-app-1 python /tmp/run_t122_navigation.py
```

The runner writes `/tmp/t122-navigation-results.json` inside the container and
exits nonzero if a test fails. Its database is uniquely named for each run.

The [browser harness](evidence/local-material-navigation/check-local-navigation.cjs)
uses installed Google Chrome and the existing temporary Playwright package
at `/tmp/dtmap-download-browser/node_modules/playwright`. It also reads the two
local MCP 503 source manifests at their recorded `/home/jj/lab/cswg/...` paths.
Those are explicit environment prerequisites, not dependencies bundled into
Datatracker. With those prerequisites available:

```sh
node docs/evidence/local-material-navigation/check-local-navigation.cjs
```

The browser harness writes `/tmp/t122-navigation-browser-results.json` on the
host. Re-running checks does not automatically replace the saved evidence files
in this repository. Verify the current MCP 503 source/target records before
reusing this exact real-record harness against a different dataset.

Next: choose a mailing-list placeholder or provider and discuss the remaining
IETF-reference replacements. Real presenter attribution/discovery stays open.
