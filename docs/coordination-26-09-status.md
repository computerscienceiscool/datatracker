# 26-09 coordination — Datatracker

January 1, 2027 · Central TODO 168 · Repo-local TODO 001

**Result:** The bounded disposable MCP 503 material-route checkpoint passed.
The existing Datatracker installation and application code were preserved.
Full reproduction from upstream and Steve's independent run remain open.

## Source and isolation

- Repository `/home/jj/lab/cswg/datatracker`, branch
  `jj/datatracker-grid-editor-integration`. The tested fork commit was
  `3c2e694501f4e159ea3241ed37180eaedce45747`. Git verified the original
  upstream commit `c73247410eeb6b79cb4f1b24938ab671385cec36` is an ancestor.
  The tests used `git archive` of the fork pin, without local settings,
  credentials, local builds, or uncommitted source.
- Tool image `sha256:4cdb3f3bbb3a3ba0f280b8b8c07783a0a0d7017c864372cd864f522de6d7a07f`.
  Populated December 6 development database image
  `sha256:56c69286b73fabe601ac259d38ee09061b41cb5ed89763a5a490f624b398cbf8`.
  Both were present locally. Registry retrieval was outside this check.
- Each run created its own app, database container, database volume, Unix
  socket, source copy, assets, and npm cache. Network access was confined to
  `npm ci`. The app was disconnected before database and material setup, the
  database had no network, and no host ports were published. HTTP requests ran
  inside the app container at `127.0.0.1:18080`. The runs had already started
  under unique `dt168-material-*` prefixes in `/tmp` when the replacement
  package specified a `jjparallel-dt` prefix and lab-drive build cache.
  The existing isolated runs were retained through cleanup.
- The initial repo had a modified Stream A report and untracked instruction,
  presentation, upload-script, and catalog files. Before and after the test,
  the source HEAD, tracked diff hash, and status matched. The only new repo
  files for this task are this report and `TODO/TODO.md`.

## Bootstrap and fixture

Both fresh runs used the commands below. The archive requires the existing
private handoff at `/home/jj/lab/26-09/local-artifacts/todo-168/mcp-503-rev00/`.
The source fixture, collision query, snapshot query, and material settings are
under `/home/jj/lab/26-09/reports/research/evidence/todo-168/material-routes-20270101/`.
The base settings example is in that evidence tree under
`migration-apply-20270101/settings-local-example.py`.

1. Check the source package and lockfile hashes, then run `npm ci --no-audit
   --no-fund --fetch-retries=0 --fetch-timeout=30000` with a private cache and
   distinct empty user/global npm config files. Disconnect the app network,
   then run `npm run build` and `npm run legacy:build`. Both builds exited `0`;
   the input hashes still matched.
2. Create a fresh volume with the pinned database image. Point the temporary
   Django settings at the private `/socket` directory, with a disposable secret,
   one database alias, BlobDB replication off, and local material serving on.
   Run the prepared collision query in a read-only transaction. Both fixture
   IDs and canonical keys were clear before loading.
3. Run `bash docker/scripts/app-create-dirs.sh`, then
   `python -u -m django check --database default --verbosity 2` before migration.
   Previous evidence shows that native `datatracker.E0022` can apply dependency
   patches and require a rerun. In these runs the first check and the normal
   recheck both exited `0` with no issues and three existing source silences.
   No skip-check flag or new suppression was used.
4. Run `python -u -m django migrate --plan --noinput`,
   `python -u -m django migrate --noinput`, and
   `python -u -m django migrate --check --noinput`. The existing
   `meeting.0022_grid_editor_minutes` applied successfully, and the remaining
   migration check exited `0`.
5. Check `sha256sum --check archive.sha256` and the allowlisted three regular
   members before extraction. Extract only to the empty disposable `/assets`
   tree, then run `sha256sum --check files.sha256` there. The private archive
   SHA-256 was `b3f010085926a28224a96cc9620a9423b9f856c258c62e836b4766c22684f1f8`.
   No approved material bytes were copied into Git or published.
6. Run `python -u -m django loaddata /input/native-fixture.json` twice. Both
   loads reported `Installed 9 object(s) from 1 fixture(s)`. Pay attention to
   the storage state correction below when recreating the passing fixture.
7. Run `python -u -m django runserver 127.0.0.1:18080 --noreload --nothreading`.
   Use anonymous local `curl` GETs, compare response bytes with the restored
   files and their SHA-256 manifest, and rerun the read-only snapshots.

### First failure and passing correction

The unmodified nine-object fixture loaded twice. The session and minutes
pages worked, and the Markdown bytes matched. The run stopped at the first
slide's local download-link assertion. The fixture omitted `reuse_policy=single`,
which Datatracker uses to resolve slides to meeting storage. The first probe's
HTML pattern also required an extra character before `download`.

A separate scoped `BEGIN READ ONLY` check against the existing local database
confirmed both source slide documents have `reuse_policy=single`. No source
database rows changed. On a fresh retry, the GET assertion accepted the actual
HTML spacing, and the disposable fixture copy carried both verified state
relationships. The nine object IDs, their fields, and the source fixture
remained intact apart from adding `fields.states` on the two copy entries.
Resolve the state PK in the disposable target with native Django:

```sh
python -u -m django shell --verbosity 0 -c \
  'from ietf.doc.models import State; print(State.objects.get(type_id="reuse_policy", slug="single").pk)'
```

Set each slide's `fields.states` to an array containing that target PK. Do not
copy the source state's numeric ID. The retry independently verified the two
stored M2M relationships after each load and after serving HTTP.

## Passing results

The target contained three revision-`00` documents owned by `cswg`, all on
the same `regular` MCP 503 session. Association order was minutes `0`, IETF
127 trip report `1`, Datatracker tour `2`. The first load increased the scoped
counts by 1 group, 1 meeting, 1 session, 3 documents, and 3 associations.
Counts, canonical filenames, owners, revisions, ordered associations and the
two slide states matched byte for byte after the second load and after HTTP.

All three canonical `/doc/<name>/` pages and
`/meeting/mcp-503-cswg-workshop-status/session/cswg` returned HTTP 200. The
session linked to all three document records. Each slide page had a
root-relative link to the existing revisioned PDF route with its HTML
`download` attribute. The three direct material responses returned HTTP 200,
the expected Markdown/PDF content types, and the existing inline disposition
with the exact filename. File responses matched both the restored files and
the approved SHA-256 values:

| Revision-00 file | HTTP bytes | SHA-256 |
| --- | ---: | --- |
| `minutes-mcp-503-cswg-workshop-status-202612032300-00.md` | 2,560 | `86a9020e0f54d21ac6d20fb1f391c82ec401247697a11549d89656d219fef21b` |
| `slides-mcp-503-cswg-workshop-status-sessa-ietf-trip-report-00.pdf` | 686,027 | `fc8c0d4495112f936d99893e791b3558d5c58a900ce57941d72f3f828054f492` |
| `slides-mcp-503-cswg-workshop-status-sessa-datatracker-00.pdf` | 385,319 | `91fda8baac740e8cf8963cdea08010a952a7aa11bddc111a07720c294fe026c8` |

## Evidence, cleanup, and limits

- First run: `/tmp/dt168-material.ZmcNbJOs/`. Retry: `/tmp/dt168-material.HRwQFhLv/`.
  Each contains the exact `run-material-proof.sh` and `probe.sh`, and an
  `evidence/` directory with per-command exits, `http-routes.stdout`,
  `runtime-result.json`, SQL snapshots, and checksum results. The first run
  ended at `http-routes`, exit `1`; the retry reached `complete`, exit `0`.
- Both cleanups were verified. The owned app, database and volume, copied
  source, caches, build outputs, disposable materials and response bodies were
  removed. Only the private command and evidence directories remain in `/tmp`.
  Existing app, database rows, assets, accounts, hierarchy, services and Vesta
  were preserved. The separate check of the two original slide states was
  read-only.
- This verifies an anonymous HTTP download and its HTML control. No browser
  click, full hierarchy or presenter seeding, wider observer qualification,
  restart/portable stable-key seeding, two-database storage parity, or Steve
  reproduction was tested. The scope did not require a mapper or editor change.
  Later mapper/editor behavior needs proof from their owning repositories.
- Scope for the report/tracker commit: this report and `TODO/TODO.md` only.
  Verified destination: `https://github.com/computerscienceiscool/datatracker.git`,
  branch `jj/datatracker-grid-editor-integration`. The push advanced the fork
  from `3c2e69450` to checkpoint commit `63b857047`. `git ls-remote` confirmed
  the new tip. `origin` remains the upstream IETF repository.

Next: JJ should bring `/home/jj/lab/cswg/datatracker/docs/coordination-26-09-status.md`
back to the 26-09 coordinator to record this checkpoint and keep central TODO
168 open for full reproduction.
