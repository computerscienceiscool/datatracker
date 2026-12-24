# Notepad navigation to the existing collaborative workspace


Current follow-through: [all notes controls and retired import behavior](local-grid-editor-notes-workflow.md) are now verified separately.

December 23, 2026 · Personal TODO 122

**Current status: the main port-8000 editor is now enabled and browser-verified.**
See [local setup, selected permission policy, and current proof](main-local-editor-setup.md).
The sections below retain the earlier code-only checkpoint and its original test scope.
JJ approved replacing the inherited “Notepad for note-takers” destination with
the existing local collaborative workspace while preserving its access checks.

## What changed

Both occurrences in `ietf/templates/meeting/session_details_panel.html` now
include `ietf/templates/meeting/collaborative_notes_link.html`. This covers the
upcoming/live meeting-tools section and the post-meeting notes section.

The shared partial uses the existing `Session.minutes()` selection, which
excludes deleted minutes, and the existing `can_use_minutes_workspace` filter.
Eligible users receive the existing named route:

```text
ietf.meeting.grid_editor_views.collaborative_minutes
```

The route takes that minutes record's ID and produces a root-relative path.
For the observed main-instance MCP 503 record, that path is:

```text
/meeting/meeting-minutes/164737/collaboration/workspace
```

No new endpoint, group role, editor instance, record, import, snapshot, or URL
identity was created. `Session.notes_url()` and the old notes importer were
not globally changed: other consumers/import actions need their separate review.

## Reader and setup behavior

| Situation | Result |
|---|---|
| Existing minutes and workspace permission | Notepad opens the local workspace for those exact minutes. The workspace continues to enforce each existing action permission. |
| Anonymous reader | No editor action link. The published minutes link remains available; directly requesting the workspace requires local login. |
| Signed-in user without permission, including another group's chair | No editor action link; the workspace endpoint still returns 403. |
| Material manager, minutes present, editor unavailable | Plain “Collaborative notes are unavailable.” status; no false working editor link. |
| Material manager, no minutes record | Plain “Notes have not been set up for this session.” status; clicking/browsing the session creates nothing. |
| No imported editor mapping yet | Authorized users reach the existing workspace's explicit Start collaboration action. GET navigation itself does not import or allocate a document. |
| Reviewed snapshots | Existing workspace snapshot handling is retained; no published artifact was modified. |

## Important runtime distinction — earlier checkpoint

The read-only configuration inspection found **two different Datatracker instances**:

| Instance | Existing source/runtime | Observed editor configuration |
|---|---|---|
| Main site, `http://127.0.0.1:8000` | `datatracker-app-1`, mounted development repository | Editor base disabled; all five editor role lists empty. MCP 503 minutes ID is 164737. |
| Existing editor proof, `http://127.0.0.1:18443` | `ex35-datatracker-proof-app`, separate source copy at `/tmp/ex35-datatracker-proof/datatracker-source`, `demo_settings` | Editor enabled against the existing local service on port 17025; import/open/freeze/list/export policy is WG Chair. |

The proof container/source copy was not changed or restarted. This repository
change does not automatically update that separate source copy. No credentials
were printed, copied, changed, or committed during the configuration inspection.

**At that earlier checkpoint the main editor was disabled.** That limitation
is now resolved by the explicitly selected local material-manager profile in
the linked setup guide; the old WG Chair-only proof was not blindly copied.
The existing proof policy is not automatically appropriate for every main-site
group: `WG Chair` in `ietf/ietfauth/utils.py:91` is scoped to groups of type `wg`;
the inspected MCP 503 document identifies CSWG as an Area. Do not silently
grant a new role, change that hierarchy, or broaden authorization to make a
button appear. Role policy is team configuration, not a new personal task for JJ.

[Non-secret configuration observations](evidence/collaborative-notes-navigation/configuration-observations.json).

## Verification

**16 focused tests passed** in a uniquely named disposable database, which was
removed. These include eight new notes-navigation tests, the existing embedded
workspace authorization/handoff regression, and the seven previous material
navigation/download tests.

The new tests verify exact per-session minutes mapping before/after meetings,
root-relative links under localhost and Vesta-style Host headers, authorized
workspace access, anonymous and wrong-group denials, signed-in users without
roles, missing minutes, disabled configuration, cross-group association safety,
and no document/mapping creation by GET. The existing editor regression uses
its fixture client/handoff; this is not a new two-user live-editor browser proof.

[Final test result](evidence/collaborative-notes-navigation/regression-results.json).
The initial attempt created a bare test User without the Person profile
expected by the existing menu. That fixture was corrected to a normal
Person/User without roles; the application was not changed to bypass that
unrelated menu assumption. [Initial result](evidence/collaborative-notes-navigation/initial-regression-results.json).

**Seven actual anonymous Chrome checks passed** against the main instance:
session HTTP 200, no IETF notepad anchor, no anonymous editor action, retained
root-relative published-minutes link, accessible unchanged Markdown, and local
login required for the workspace.
[Browser result](evidence/collaborative-notes-navigation/browser-results.json).
This main-instance browser run does not establish signed-in editing while its
editor configuration is disabled. No fresh Vesta reachability claim is made.

Only the verified main Django web process was reloaded to load templates
(PID 30338 → 45762 at that time). Settings, database records, permissions,
containers, the editor service, the existing proof instance, and Vesta were not
changed. PIDs describe that reload, not permanent identifiers.

## Reproduction

Using the existing development container from the Datatracker repository:

```sh
docker cp docs/evidence/collaborative-notes-navigation/settings_t122_navigation.py datatracker-app-1:/tmp/settings_t122_navigation.py
docker cp docs/evidence/collaborative-notes-navigation/run_t122_notes.py datatracker-app-1:/tmp/run_t122_notes.py
docker exec -e T122_NAVIGATION_CONFIRM=1 -e DJANGO_SETTINGS_MODULE=settings_t122_navigation -e PYTHONPATH=/tmp:/workspace -w /workspace datatracker-app-1 python /tmp/run_t122_notes.py
```

The guarded runner refuses non-test setup, uses a unique database name,
disables blob replication, mocks outgoing requests/mail, and removes its database.
It writes `/tmp/t122-notes-results.json` inside the container. It runs focused
unittest modules after Django setup, not the entire repository's check suite.

The [anonymous browser checker](evidence/collaborative-notes-navigation/check-notepad-navigation.cjs)
uses installed Chrome, the existing temporary Playwright package under
`/tmp/dtmap-download-browser`, and the recorded main-instance MCP 503 IDs.
It allows only local GET browser requests and writes its result to
`/tmp/t122-notepad-browser-results.json` on the host. Reconfirm those source/target
identities before running it against another dataset.

Next: use the main port-8000 workspace; consult the linked current setup guide
for its activation proof and remaining local/remote boundaries.
