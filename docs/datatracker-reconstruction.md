# Isolated Datatracker reconstruction

This procedure reconstructs the recorded CSWG metadata and MCP 503 materials
on Linux/amd64. Start
with a fresh clone of the [JJ-owned fork](https://github.com/computerscienceiscool/datatracker)
containing this guide and `scripts/reconstruction/`. The runner archives the
tested source `3c2e694501f4e159ea3241ed37180eaedce45747`. The original IETF
baseline is `c73247410eeb6b79cb4f1b24938ab671385cec36`. Inspect the 26 ordered
commits or the full diff with native Git:

```sh
git log --reverse --oneline c73247410eeb6b79cb4f1b24938ab671385cec36..3c2e694501f4e159ea3241ed37180eaedce45747
git diff c73247410eeb6b79cb4f1b24938ab671385cec36 3c2e694501f4e159ea3241ed37180eaedce45747
```

## Required private inputs

| Input | Pin or verification |
| --- | --- |
| App tool image | `sha256:4cdb3f3bbb3a3ba0f280b8b8c07783a0a0d7017c864372cd864f522de6d7a07f` |
| Populated December 6, 2026 development DB image | `sha256:56c69286b73fabe601ac259d38ee09061b41cb5ed89763a5a490f624b398cbf8` |
| Nine-object metadata JSON from the coordinator | SHA-256 `223085e4cf89381602ea5588790be67471338e5e6807c03a41ce45384b4ca11c` |
| Approved private package directory with `materials.tar` | Archive SHA-256 `b3f010085926a28224a96cc9620a9423b9f856c258c62e836b4766c22684f1f8` and the three member digests in [materials.sha256](../scripts/reconstruction/materials.sha256) |

Prepare private copies of the fixture and material package. On JJ's machine,
the fixture is `reports/research/evidence/todo-168/material-routes-20270101/native-fixture.json`
under the coordinating repo, and the archive is under
`local-artifacts/todo-168/mcp-503-rev00/` there. The receiving machine can place
them anywhere private and pass their paths explicitly. The fixture contains
source-derived metadata and is supplied separately from Git. The package
contains exact approved bytes, so regenerating presentations would change the
test input. No material or populated image bytes belong in public Git.

The reported database registry digest returned `manifest unknown` when checked.
The app image has a local repository tag. Obtain the exact images from an
authorized holder by private Docker export, or verify equivalent authorized
retrieval by image ID before running. The populated image contains upstream
development data. Its clean volume is the baseline for this checkpoint; a
blank database has different migration prerequisites. Do not substitute `latest`.

The local `docker image save` stream contained two archive manifest entries
(54 tool layers and 14 DB layers). No image archive was retained. Return import
and authorized delivery to another machine have not been tested.

```sh
# Sender, in a new private directory on the lab filesystem
docker image save -o datatracker-inputs.tar \
  sha256:4cdb3f3bbb3a3ba0f280b8b8c07783a0a0d7017c864372cd864f522de6d7a07f \
  sha256:56c69286b73fabe601ac259d38ee09061b41cb5ed89763a5a490f624b398cbf8
sha256sum datatracker-inputs.tar > datatracker-inputs.tar.sha256

# Receiver, after an approved private transfer
sha256sum --check datatracker-inputs.tar.sha256
docker image load -i datatracker-inputs.tar
docker image inspect --format '{{.Id}} {{.Os}}/{{.Architecture}}' \
  sha256:4cdb3f3bbb3a3ba0f280b8b8c07783a0a0d7017c864372cd864f522de6d7a07f \
  sha256:56c69286b73fabe601ac259d38ee09061b41cb5ed89763a5a490f624b398cbf8
```

## Run the MCP 503 checkpoint

From the clone, supply a lab work directory on the same filesystem and a new
private evidence directory outside the clone. The host needs Docker, Bash,
Git, GNU core utilities and tar, jq, and OpenSSL. The tool image supplies the
native Python/Django, Node/npm, Vite, Parcel, and HTTP client.

```sh
bash scripts/reconstruction/verify-mcp503.sh \
  /private/mcp-503-package /private/native-fixture.json \
  /path/on/lab/filesystem /private/new-run-evidence
```

The runner qualifies the pinned build-input checksums, bootstraps native
Django checks before normal migration, and refuses fixture ID or key
collisions. It loads nine native objects twice. For each slide it binds
`reuse_policy=single` by looking up the state in the disposable target.
The runner checks local session and document pages, download controls, file
response bytes, unchanged scoped snapshots, and an owned app/DB restart.
Success is exit `0` with `cleanup_verified: true` in the evidence directory's
`runtime-result.json`. Only that new run's resources are removed.

## Stable-key reconstruction and browser verification

Use Node 22 or later and Google Chrome for the optional browser check. This
run uses an ephemeral host loopback relay to the networkless app container,
then removes the browser profile, download directory and relay.

```sh
DT_STABLE_PROOF=1 DT_BROWSER_PROOF=1 bash scripts/reconstruction/verify-mcp503.sh \
  /private/mcp-503-package /private/native-fixture.json \
  /path/on/lab/filesystem /private/new-stable-evidence
```

The reviewed inventory in `scripts/reconstruction/seed-inventory.json`
specifies 21 groups, two existing `GroupFeatures` adjustments, six meetings,
one session, three documents and their three revision-00 associations. It
includes the recorded NoMCON meeting-type row because the pinned starting
database lacks it. Target IDs are resolved by stable keys. The private
fixture contributes reviewed abstracts after the document keys, titles,
types, revisions and filenames match. The runner checks the first change
counts, a zero-change rerun, local response bytes and another zero-change
run after the owned restart. The browser visits the CSWG hierarchy,
follows session-to-document links and compares both downloaded PDF hashes.

To verify presenter search and a historical PDF with fictional records, use
`DT_STABLE_PROOF=1 DT_FICTIONAL_BROWSER_PROOF=1` with the same runner
arguments and a new evidence directory. This optional check adds a test
meeting, one test presenter without a login, and a two-revision slide only
after the recorded metadata and routes have passed restart checks.
Chromium searches by the fictional presenter's email and downloads the
previous revision through its document page. The approved MCP 503 package
supplies revision 00 for each real artifact. Real earlier versions and
presenter bindings require separately supplied, reviewed inputs.

`DT_REFERENCE_PROOF=1` adds the optional signed-in navigation, calendar,
CSV and account email checks after the recorded checkpoint. It creates only
fictional accounts and a fictional scheduled interim in the owned database.
The reset message is captured inside the test process. The evidence includes
the configured link origins, calendar producer identities and signature.

For a manually retained **disposable** native runtime, use
`python -m django seed_reconstruction /input/seed-inventory.json --document-fixture /input/native-fixture.json --without-identities`
to preview in a rolled-back transaction. Add `--apply` to persist the
reviewed changes. The command rejects conflicting records and ambiguous
matches. The guard requires the explicit disposable test profile and a
PostgreSQL Unix socket. The automated runner owns and removes its runtime.

### Explicit target identities

In an intentionally retained disposable runtime, create or select each
target Person and associated Email using the local Django administration
workflow. Use the application's standard account creation/password process
for operators who need to sign in. Authors can be Person records without
login accounts. Set any account credentials interactively and keep them
outside the seed file and Git.

Replace `--without-identities` with `--bindings /input/private-bindings.json`.
The private object supplies target Email addresses for the distinct
logical keys `jj`, `steve`, `cswg-chair` and `cswg-delegate`.
For a fictional fixture, an address such as `presenter@example.test` can
identify a Person without a login. The same address may serve multiple keys
only when the operator confirms that the target Person holds those roles.
The command resolves the existing active Email and uses its target Person.
Roles require an active user account. Confirmed author credit and upload or
operator permissions are independent. Real target bindings are supplied
privately by the receiving operator.

## Developer storage verification

The standard route proof reads the three material bytes from the disposable
filesystem. The main DB uses one alias and no custom router. The populated
image's main schema has no `blobdb_blob` table. Cache and mail run in-process,
the broker is in memory, and no worker runs. The runner supplies a disposable
Django secret through a private file.

```sh
bash scripts/reconstruction/test-seed.sh /private/native-fixture.json \
  /path/on/lab/filesystem /private/new-seed-storage-evidence
```

The seed/storage runner creates a separate empty `reconstruction_blobdb`
database on its own PostgreSQL instance. It configures the native
`BlobdbStorageRouter`, runs `migrate blobdb --database=blobdb`, and verifies
a fictional minutes object's exact contents, native SHA-384 checksum,
content type and routed alias before and after restarting the owned app
and database. Replication is disabled in both profiles. The proof covers
developer storage and the filesystem routes. Production replication and
service parity require separate configuration and evidence.

## Isolated editor lifecycle

The editor build takes Go 1.24.13, Node/npm and read access to the owner’s
committed Grid Editor source. Use a new private directory on the lab
filesystem. Start from the Datatracker clone and provide these absolute
paths:

```sh
dt_repo=$(pwd -P)
editor_repo=/path/to/grid-examples
editor_build=$(mktemp -d /path/on/lab/filesystem/jjparallel-dt.editor.XXXXXXXX)
git -C "$editor_repo" archive 9364d0694291fadbc32176533ff76e5d69d94f7f ex3.5-grid-editor-dtls |
  tar -xf - -C "$editor_build"
(
  cd "$editor_build/ex3.5-grid-editor-dtls"
  GOCACHE="$editor_build/go-cache" CGO_ENABLED=0 go build -mod=readonly -trimpath \
    -o "$editor_build/grid-editor" "$dt_repo/scripts/local-grid-editor/main.go"
  cd cmd/grid-nvim-sidecar
  npm ci --ignore-scripts --no-audit --no-fund --cache "$editor_build/npm-cache"
)
DT_STABLE_PROOF=1 DT_BROWSER_PROOF=1 DT_EDITOR_BUILD_DIR="$editor_build" \
  bash scripts/reconstruction/verify-mcp503.sh /private/mcp-503-package \
  /private/native-fixture.json /path/on/lab/filesystem /private/new-editor-evidence
```

Remove this run's editor build directory after collecting evidence. The
runner mounts that build read-only, generates a private server credential
for the run, and binds the editor to port 3000 inside the networkless app
container. The helper supports browser WebSocket and starts a local DTLS
peer listener. Datatracker exercises its own workspace and lifecycle
views using a fictional material manager. It uses the editor’s documented
HTTP API for create, one-time handoff, freeze and export. The published
minutes remain the source. Review state lives in the disposable app/DB
and editor storage and is checked again after restart.

Browser coverage in this run is for Datatracker’s hierarchy and materials.
The editor proof verifies HTTP handoff and replay rejection without
driving Grid Editor’s browser UI. The helper’s allowed embedding origins
remain the two existing port-8000 development origins. Multi-host
collaboration and a receiving installation’s actual browser origin require
separate verification in that environment.

For the existing Django editor regressions, add
`DT_EDITOR_REGRESSION_PROOF=1` to the standard runner. This mode uses the
normal Datatracker test settings and named fixtures on the isolated
PostgreSQL socket, with its own test database. It needs the usual frontend
build from the reconstruction runner. The remote editor is replaced with
the lifecycle test doubles used by the existing Django suites.

## Guarded standalone Minutes

Set `DT_STABLE_PROOF=1 DT_MINUTES_GUARD_PROOF=1` on the standard
`verify-mcp503.sh` command with a new private evidence directory. The
runner overlays the approved Minutes source files onto the pinned source,
builds the frontend and runs the guarded suite in its owned native Django
test database. Evidence is in `minutes-guard.stderr` and the final runtime
receipt. See the [native v1 contract](datatracker-minutes-mapper-contract.md)
for routes, guard conditions and independent mapper conformance.

See [the coordination report](coordination-26-09-status.md) for evidence,
failed attempts, pending input and independent acceptance.
