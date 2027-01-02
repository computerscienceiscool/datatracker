# Isolated Datatracker reconstruction

This procedure qualifies the local MCP 503 checkpoint on Linux/amd64. Start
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

The versioned settings profile is expressly single-database development:
main and BlobDB use the default alias, there are no custom DB routers,
replication is off, meeting bytes are on the disposable filesystem, cache and
mail are in-process, the broker is in memory, and no worker is started. The
runner provides a synthetic Django secret through a private file. There is no
public origin, external notes service, assumed editor credential, or login.
This checkpoint tests filesystem delivery and native reads; it does not prove
two-database, BlobDB artifact-store, or replication parity.

See [the coordination report](coordination-26-09-status.md) for full scope,
failures and pending inputs. The fixed-ID checkpoint is narrower than a
stable-key seed, browser/editor acceptance, and Steve's independent run.
