# Local Grid Editor notes workflow and retired import proof

December 23, 2026 · Related TODO 122

**The main port-8000 notes workflow uses the local Grid Editor.** The separate
legacy external importer has been retired rather than relabeled.

## Implementation

| Surface | Implemented behavior |
|---|---|
| Existing minutes controls | **Open Grid Editor** opens the existing permission-checked minutes workspace. **Upload revision** remains available through its existing policy. |
| Two former import buttons | Removed; neither offers the retired external import. A session without minutes retains its local Upload minutes/setup path. |
| Regular meeting desktop/mobile shortcuts and interim shortcut | A shared `grid_editor_notes_button.html` includes only the existing authorized workspace destination. No fallback to an external editor. |
| `Session.notes_url()` | Existing root-relative Grid Editor workspace for the session's minutes, or empty when there are no minutes. It no longer builds an external service URL. |
| Old `/meeting/<meeting>/session/<id>/import/minutes` GET | Requires sign-in and materials/editor authorization, validates that the session belongs to the supplied meeting, then redirects locally. Without minutes it redirects authorized managers to the existing upload/setup form; it creates nothing. |
| Old import POST/other methods | Rejected with 405 after login; there is no old hidden-form publication implementation or network fetch. Existing CSRF protection remains. |
| Legacy HedgeDoc setting/client | Default service URL unset. An unconfigured legacy client raises an error before making a network request. Its isolated utility tests explicitly mock a fictional test host. |
| Reviewed snapshot | Download its Markdown and use the existing local **Upload revision** action. Workspace guidance now links directly to that form. Freeze/download does not publish or formally approve minutes. |

The compatibility route preserves old bookmarks without preserving the retired
integration. Existing document identities, posted revisions, and editor mapping
are retained. The old import preview template is retired explanatory content,
not a new publication form or external service link.

## Verification

- **42 focused tests passed**, with zero failures/errors, in a unique disposable
  database that was removed afterward. Existing manager access, ownership,
  workspace, search, and download tests remain included.
- A fixture workflow imported fictional minutes into the mocked editor backend,
  froze reviewed content, downloaded the frozen Markdown, and uploaded it through
  the real Datatracker upload view. The existing minutes record advanced from
  revision 00 to 01, the original bytes remained retrievable, and no second
  document association was created. Freeze/export alone left revision 00 intact.
- Old-route tests verify zero outgoing requests for navigation and rejected POST,
  no revision creation, matching-meeting validation, anonymous/other-group denial,
  disabled-editor behavior, and local setup for missing minutes.
- **22 actual signed-in browser checks passed on each local origin**:
  `http://127.0.0.1:8000` and `http://localhost:8000`. The real MCP 503 session and
  workspace show local editor controls, no retired notes-service URL/import label,
  and no `grid.example` test address. The embedded real editor reports `ready`
  and survives reload. The old GET redirects to that exact workspace; an actual
  signed-in, CSRF-valid old POST returns 405. Anonymous workspace access requires
  login. These are assistant-run checks, not JJ's personal review.
- A temporary verification session for the existing JJ account was created and
  then removed. No account role or password was changed. No actual notes were
  typed, frozen, or uploaded during this browser proof. The revision upload test
  used fictional records in the disposable database only.
- Main MCP 503 published Markdown retained SHA-256
  `86a9020e0f54d21ac6d20fb1f391c82ec401247697a11549d89656d219fef21b`.

The main local web process was reloaded using the existing local settings profile
and environment. The editor helper and separate port-18443 proof were not
reconfigured. No Vesta, DNS, TLS, production deployment, or database migration
was performed.

## Evidence and reproduction

See [regression result](evidence/local-notes-only/regression-results.json),
[numeric-loopback browser result](evidence/local-notes-only/loopback-browser-results.json),
[localhost browser result](evidence/local-notes-only/localhost-browser-results.json),
and [temporary-session cleanup receipt](evidence/local-notes-only/session-cleanup.json).

The guarded [test runner](evidence/local-notes-only/run_t122_local_notes.py)
uses the same isolated configuration as the earlier local editor proof. Copy
it and [its settings](evidence/local-notes-only/settings_t122_navigation.py)
to the existing app container's `/tmp`, set `T122_NAVIGATION_CONFIRM=1`,
`DJANGO_SETTINGS_MODULE=settings_t122_navigation`, and `PYTHONPATH=/tmp:/workspace`.
The runner refuses the ordinary shared database settings and removes its test DB.

The [browser checker](evidence/local-notes-only/check-local-notes-browser.cjs)
uses the earlier documented local Playwright/Chrome environment and a temporary
authorized cookie file in the ignored private directory. Do not commit that
file or reuse a personal browser session. Remove the backend session and cookie
file afterward. The checker rejects old-form publication; it does not upload a
revision to the real meeting. Its inherited Start collaboration branch can
create a mapping if one is absent, so it is not a universally read-only script.

## Scope boundary

This fixes the notes workflow. It does **not** claim every inherited IETF/IRTF
link, footer entry, integration, source citation, or seeded database record has
been removed. The requested [hard-coded URL register](../LIST%20OF%20HARD%20CODED%20URLS.md)
lists remaining destinations and distinguishes test fixtures, real local
development addresses, and release configuration work. Fictional test origins
must never be copied into runtime configuration or generated user output.
