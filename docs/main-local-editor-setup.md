# Main Datatracker: local collaborative editor setup and proof


Current follow-through: [all notes controls and retired import behavior](local-grid-editor-notes-workflow.md) are now verified separately.

December 23, 2026 · Personal TODO 122

**Working and browser-verified on the main Datatracker, port 8000.**
JJ accepted using the owning group's existing materials managers for initial
editor access. No account roles or passwords were changed.

Open the [MCP 503 session](http://127.0.0.1:8000/meeting/mcp-503-cswg-workshop-status/session/cswg),
sign in with the existing account, and choose **Notepad for note-takers**.
The direct [workspace](http://127.0.0.1:8000/meeting/meeting-minutes/164737/collaboration/workspace)
is also available to authorized users. Localhost works too.

## Which process does what

| Component | Local address | Purpose |
|---|---|---|
| Main Datatracker | `http://127.0.0.1:8000` or `http://localhost:8000` | Meetings, published records, login, authorization, and editor workspace. This is the site to open. |
| Main site's editor helper | `http://127.0.0.1:3000` | Existing Ex3.5 editor software, embedded inside the main workspace. Its already-existing Docker port mapping publishes only to laptop loopback. |
| Earlier editor proof | `http://127.0.0.1:18443` | Separate earlier Datatracker source/database. It was not changed or used as the main site. |

The helper runs inside `datatracker-app-1`. Its private state is independent
of the earlier proof instance, preventing document/participant IDs from two
Datatracker databases being mixed. The original editor repository was not
modified. The helper imports its existing service library from pinned commit
`9364d0694291fadbc32176533ff76e5d69d94f7f`.

## Source changes and permission policy

- `ietf/meeting/grid_editor_views.py`: explicit authorization mode
  `material-managers` delegates to existing `can_manage_materials(user, group)`.
  The previous checks that all minutes associations share the owning group and
  meeting remain in place. UI visibility and all five existing actions use the
  same policy. Unknown modes deny access.
- `ietf/settings.py`: the default mode remains `roles`, retaining the existing
  per-action role allowlists. Other instances are not implicitly enabled.
- `ietf/local_editor_settings.py`: opt-in local profile enables the helper,
  the selected material-manager mode, and a server-only credential resolver.
  It includes a development static-source fallback for the existing workspace
  JavaScript while keeping built assets first.
- `scripts/local-grid-editor/main.go`: small local launcher around the existing
  service, using WebSocket browser transport, private state, the existing Node
  document initializer, and the two allowed local parent origins. It reads the
  credential from a file, not from a command-line token argument.
- `.gitignore`: excludes `/.local-grid-editor/`, including credentials, binary,
  Node dependencies, state, logs, and transient browser session material.

The observed main CSWG group is an Area whose existing material roles include
`ad`, `chair`, `delegate`, and `secr`. JJ's existing account already holds
`delegate` and qualifies under that existing policy. No hierarchy or role
assignment was changed to make the editor work. Another group's delegate or
an ordinary signed-in participant does not gain access through this mode.

The selected initial mode uses the same manager policy for import, open,
freeze, list, and export. Freezing an editor snapshot remains distinct from
formal approval/publication of meeting minutes; no new team approval policy
was established by this setup.

## What happened to MCP 503

The existing minutes document is ID **164737**, attached to session **36233**.
The authorized import created its live editor copy and persisted the existing
mapping model. The editor document ID is
`document-24be0a8eb0ba56ea1529a529`.

The successful import used the existing endpoint and existing account. Its
audit remains in Datatracker. Earlier failed attempts remain as failed audit
entries; they were not deleted or presented as successes.

Published Markdown, document identity, and its existing file/revision URLs
remain unchanged. Original published Markdown SHA-256:

```text
86a9020e0f54d21ac6d20fb1f391c82ec401247697a11549d89656d219fef21b
```

This setup did create the live-copy mapping/import/audit state. It was not a
read-only investigation. No browser test typed edits into the real minutes.

## Verification and limits

- **26 focused regression tests passed** in a uniquely named disposable
  database, which was removed. Ten new tests cover existing area delegates/WG
  chairs, other-group and ordinary-user denial, revocation through the existing
  group policy, unknown-mode denial, role-list compatibility, cross-group
  association safety, and actual fixture import/open/freeze views. Earlier
  notepad, workspace, search, and download checks also passed.
- **13 actual signed-in browser checks passed on each local origin**:
  `127.0.0.1:8000` and `localhost:8000`. The real notepad link opens the exact
  MCP 503 workspace; the embedded editor displays its notes with an editable
  control and status `ready`; reload reopens it; the published bytes stay the
  same; and an anonymous request still requires login.
- Tests used a temporary, administratively issued session for the existing JJ
  account. They are assistant-run evidence, not a claim JJ personally logged
  in or reviewed the UI. The temporary session and private cookie file were
  deleted; JJ's pre-existing browser sessions were not logged out.
- The final two browser runs opened an already imported live copy. The earlier
  successful-import attempt is preserved separately and the import audit was
  checked. Do not read `existing_minutes_imported: false` in a final run as
  evidence that no live copy exists.
- The helper was built from committed editor source with Go 1.24.13,
  `CGO_ENABLED=0`, and the pinned Node initializer's lockfile. This does not
  claim a fresh-machine installation or the whole Datatracker test/lint suite.
- Vesta editing was not configured or verified in this step. The current helper
  URL and allowed embedding origins are local. No DNS, TLS deployment, external
  exposure, or SSH-tunnel change was performed.

Evidence in [the main-editor evidence folder](evidence/main-local-editor/):
[regressions](evidence/main-local-editor/regression-results.json),
[127.0.0.1 browser run](evidence/main-local-editor/loopback-browser-results.json),
[localhost browser run](evidence/main-local-editor/localhost-browser-results.json),
[earlier successful import before the missing-JS fix](evidence/main-local-editor/initial-browser-results.json),
and [final mapping/configuration receipt](evidence/main-local-editor/activation-result.json).

## Issues found by the real browser run

1. The compiled service initially lacked the Node initializer at its default
   relative path. Its import endpoint rejected the request. The local launcher
   now receives an explicit path to the existing pinned initializer and its
   locked dependencies. No editor source change was needed.
2. The main development static build did not contain
   `ietf/js/grid_editor_workspace.js`, returning 404. The opt-in local settings
   now provide that existing source through Django's static finder. The actual
   resource returned 200 and the real browser flow then passed.

## Local reproduction and restart

This is an explicit local development profile, not a production deployment or
automatic container-startup installation. The private directory is bind-mounted
with the repository, but helper/web processes must be started again after
container recreation. Broader packaging/reconstruction remains TODO 168.

From the Datatracker repository, prepare the **committed** editor module in a
temporary build directory:

```sh
mkdir -p /tmp/dtmap-editor-source
git -C ../grid-examples archive 9364d0694291fadbc32176533ff76e5d69d94f7f ex3.5-grid-editor-dtls | tar -x -C /tmp/dtmap-editor-source
```

Build `scripts/local-grid-editor/main.go` from that extracted module directory
so Go resolves the existing service library, writing the result to
`<datatracker-repo>/.local-grid-editor/grid-editor`:

```sh
env CGO_ENABLED=0 go build -mod=readonly -trimpath -o <datatracker-repo>/.local-grid-editor/grid-editor <datatracker-repo>/scripts/local-grid-editor/main.go
```

Create `.local-grid-editor` with mode 0700 and a cryptographically random
bootstrap credential file with mode 0600 **only if absent**; retain both the
credential and editor state across ordinary restarts. Do not put the value in
commands, settings, browser URLs, Git, or logs. The tracked settings contain a
reference/resolver, never the value.

Copy the pinned module's `cmd/grid-nvim-sidecar` directory into private
`.local-grid-editor/sidecar`, then run `npm ci --ignore-scripts --no-audit --no-fund`
there. Node is already available in the tested app container. Do not change the
lockfile or copy an editor state directory from the old independent proof.

The helper's actual launch arguments, inside the existing app container, are:

```sh
/workspace/.local-grid-editor/grid-editor --listen 0.0.0.0:3000 --data-root /workspace/.local-grid-editor/state --credential-file /workspace/.local-grid-editor/bootstrap-token --initializer-script /workspace/.local-grid-editor/sidecar/src/document-initializer.mjs
```

Confirm the Docker mapping remains `127.0.0.1:3000 -> 3000/tcp`. This listener
command is for the container, with its existing loopback-only host publication.
Retain the exact two configured local embedding origins from the launcher.

The **main web process's** startup command is:

```sh
python ietf/manage.py runserver 0.0.0.0:8000 --noreload --settings=ietf.local_editor_settings
```

Use it as the replacement launch for the verified existing web process; do not
start another server on the occupied port. Preserve the existing process
environment/database configuration. Starting the normal settings module instead
leaves editor integration disabled by default. Private logs/PIDs for this setup
are under `.local-grid-editor/`.

The guarded [regression runner](evidence/main-local-editor/run_t122_main_editor.py)
uses the same isolated test settings as the earlier navigation proof. Copy the
runner and settings to the existing container's `/tmp` and use
`T122_NAVIGATION_CONFIRM=1`, `DJANGO_SETTINGS_MODULE=settings_t122_navigation`,
and `PYTHONPATH=/tmp:/workspace`. It writes `/tmp/t122-main-editor-results.json`
inside the container and exits nonzero on failure.

The [browser checker](evidence/main-local-editor/check-main-editor.cjs) requires
the documented local environment plus a short-lived authorized test-session
cookie in the ignored private directory. It never contains a password or
credential value in source. Do not commit that session file; remove its backend
session and file after testing. It can create the live copy via explicit Start
collaboration if no mapping exists, so rerunning is not a read-only operation.

Next: use the main port-8000 workspace for local development. Remaining IETF
reference replacements, wider participant access, and remote-editor pass-through
are separate work; no team governance decision was silently adopted here.
