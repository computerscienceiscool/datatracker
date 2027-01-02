# 26-09 coordination — Datatracker

## Worklist status

The bounded checkpoint below remains complete. The expanded worklist is in progress.

| ID | Local TODO | Status | Evidence / next action |
| --- | --- | --- | --- |
| DT-01 | 002 | complete | [Versioned runner and guide](datatracker-reconstruction.md), with [sanitized evidence](evidence/reconstruction/mcp503-checkpoint.json). No temporary code required. |
| DT-02 | 002 | complete | Guide pins the 26-commit range, locked build and images. Exact registry lookup returned `manifest unknown`; local export yielded both images. Transfer/load on Steve's machine remains an external step. |
| DT-03 | 002 | complete | Versioned single-DB settings passed native startup and checks in the fresh versioned run. |
| DT-04 | 003 | complete | Reviewed inventory applied to a fresh target: 21 groups, two feature rows, six meetings, the MCP session, three documents and associations. NoMCON lookup sourced read-only. |
| DT-05 | 003 | complete | Native seeder resolved stable keys. Identical second and post-restart runs changed zero records. Four isolated tests cover preview rollback, stable IDs, timestamps/history, conflicts, ambiguity and explicit identity binding. |
| DT-06 | 002 | complete | Caller-supplied package and fixture checksums verified; all three approved material responses matched after restart. No upload or public archive. |
| DT-07 | 003 | blocked | Fictional presenter without an account and operator with a chair role passed. Applying confirmed JJ and Steve credits and CSWG chair/delegate requires the four reviewed active target Email bindings; no source Person IDs are reused. |
| DT-08 | 002 | complete | Qualified local filesystem routing and a distinct disposable native BlobDB alias with replication off. Verified exact native BlobDB contents and SHA-384 after restart. Deployment topology and replication are outside this developer proof. |
| DT-09 | 004 | complete | The joined stable seed, native routes, associations, states and exact material bytes survived owned app/DB restart. The rerun changed zero rows. BlobDB persistence passed in its separate profile. |
| DT-10 | 004 | blocked | Chromium passed the recorded hierarchy, expanded abstracts, session links and exact PDFs. Fictional presenter search/display and exact historical PDF also passed. Real-record coverage requires prior-revision metadata/bytes and target presenter bindings. |
| DT-11 | 004 | complete | Native views and the pinned real local editor passed access, import/retry, opaque handoff, freeze/list/export and restart. The 19 native fixture-based editor tests separately passed retry, snapshot stability after simulated later edits and authorization. Other origins and multi-host collaboration need a private receiving environment. |
| DT-12 | 004 | complete | Fresh clone of pushed `7110e92bb` ran the written browser/editor and seed/BlobDB procedures. Both passed with cleanup; Steve's independent run remains DT-19. |
| DT-13 | 005 | blocked | Verified six fictional role menus, chair CSV and configured identity on four iCalendar producers and password-reset mail. A release-wide audit still needs actual origins/providers, representative target roles and the selected dataset and content policy. |
| DT-14 | 005 | deferred | JSON/proceedings, media and optional services require specific approval or real provider inputs. |
| DT-15 | 005 | needs decision | Related materials prototype proof is complete. Verified separate fork tip `f2f60955c23814fca9ff5c99ce514ce7224814d0`. Branch adoption and curator policy require a decision. |
| DT-16 | 005 | blocked | Shared target, JJ's access and pilot agreement are needed for the team workflow trial. |
| DT-17 | 005 | blocked | Team must select the private repository, audience and public metadata policy. |
| DT-18 | 005 | deferred | Legacy conversion and capture/hosting policy remain separate. |
| DT-19 | 004 | blocked | Independent acceptance requires the completed guide and Steve's own feedback. |

### Versioned checkpoint milestone

Recipe commit `2cb049fe92f72948b5da45a57c010a902e04247b` is present at
`refs/heads/jj/datatracker-grid-editor-integration` in
`https://github.com/computerscienceiscool/datatracker.git`.

Ran `bash -n scripts/reconstruction/verify-mcp503.sh scripts/reconstruction/probe-mcp503.sh`
and the guide's runner with the private archive directory, prepared metadata
fixture, `/home/jj/lab` work root, and new evidence directory
`/home/jj/lab/jjparallel-dt-evidence-versioned-20270101`. Exit `0`.
The app and database restarted with the owned volume and assets retained.
The post-restart HTTP results, stored file hashes, scoped records and states
matched. The runner removed its `jjparallel-dt.*` runtime, containers, and
database volume; no host ports or live services were used. It preserved the
source HEAD, diff and status. Temporary command or settings files from the
earlier `/tmp` proof are no longer prerequisites.

The registry lookup `docker manifest inspect ghcr.io/ietf-tools/datatracker-db@sha256:56c69286b73fabe601ac259d38ee09061b41cb5ed89763a5a490f624b398cbf8`
exited `1` (`manifest unknown`). A local `docker image save` stream parsed as
two image records and exited `0`; the stream was discarded without retaining
material or image bytes. The guide records the approved private export route.

### Stable-key seed and storage evidence

- `scripts/reconstruction/test-seed.sh` took the checksummed private fixture,
  the lab filesystem work root and a new evidence directory. In
  `/home/jj/lab/jjparallel-dt-evidence-seed-recorded-20270101`, preview
  passed, the first apply created the recorded rows and the second returned
  `changes: {}`. The first combined storage attempt exited 1 because
  `blobdb_blob` is absent from the populated main schema. Four seed tests
  passed. The early bootstrap attempts also caught an invalid Docker argument
  list and a fictional Email missing its required `origin`; both were
  corrected before the passing run.
- The initial preview found the missing `MeetingTypeName(nomcon)`. An explicit
  read-only transaction queried that one existing lookup in the current
  source database. The native row was `nomcon`, `NoMCON`, description
  “Nation of Makers Convention meeting series.”, `used=true`, `order=30`.
  The seed now supplies that recorded row. The current hierarchy and database
  received no writes.
- In `/home/jj/lab/jjparallel-dt-evidence-seed-blob-restart-20270101`,
  the versioned harness ran native Django check, migration, and four tests.
  It then ran `migrate blobdb --database=blobdb --check --noinput` and
  checked a native 35-byte fictional blob before/after restart with
  the same SHA-384 and `blobdb` routing. The no-frontend seed test mode logs
  expected missing Vite/Parcel build outputs. The full browser runner
  builds both. The recorded post-restart apply returned `changes: {}`.
  `runtime-result.txt` reports exit 0 and cleanup true.
- Chromium's fixed checkpoint run
  `/home/jj/lab/jjparallel-dt-evidence-browser-20270101` recorded both
  downloads in `chromium-downloads.stdout`. The IETF 127 trip report was
  686,027 bytes and the Datatracker tour was 385,319 bytes. Both digests
  matched the private package. Native probes also rechecked the minutes
  Markdown bytes after restart. Exit 0, cleanup true, original source
  preserved, no Docker host ports.
- The first stable-key browser run, `jjparallel-dt-evidence-joined-browser-20270101`,
  reached the recorded hierarchy and document links. Its test incorrectly
  compared the collapsed 25-word preview to the full abstract. The new
  checker expands the existing UI control. The failed run exited 1,
  verified cleanup, and preserved the checkout.

### Joined browser and editor milestone

`/home/jj/lab/jjparallel-dt-evidence-joined-editor-20270101` records
`DT_STABLE_PROOF=1 DT_BROWSER_PROOF=1 DT_EDITOR_BUILD_DIR=<private-build>
bash scripts/reconstruction/verify-mcp503.sh <private-package> <private-fixture>
/home/jj/lab <new-evidence-dir>`. The native dependency check, migration,
seed and all three route bodies passed. Chromium opened `/area/cswg/about/`
with its recorded child groups, followed the MCP session and PDF document
links, expanded the reviewed abstracts and downloaded both exact PDFs.
The post-restart seed returned zero changes and the native HTTP output,
session association order, document revisions and hashes matched.

The editor helper was built with Go 1.24.13 and the locked Node initializer
from `grid-examples` commit `9364d0694291fadbc32176533ff76e5d69d94f7f`.
Its browser transport is WebSocket with a separate local DTLS listener.
From Django, the fictional delegate opened the native workspace, imported once
with an idempotent retry, and froze a reviewed snapshot. An ordinary user was
denied for import, open, list, freeze and export. The safe handoff exchanged once
and refused reuse. The selected snapshot exported the same 2,560 Markdown
bytes before and after restart. The API proof did not drive the editor UI or
edit live minutes. The test script's required synthetic Email fixture was
corrected in the disposable copy before execution; the committed checker
contains the same correction. A preceding attempted editor regression run
without frontend assets exited 1 with 11 errors, including missing
`client/embedded.js` in the Vite manifest. Its cleanup was verified.

The joined run exited 0, removed its labeled containers, volume, browser
profile, downloads and work directory, and verified source preservation.
Its [sanitized evidence](evidence/reconstruction/recorded-seed-checkpoint.json)
contains routing results and content digests. Chrome and the editor used
loopback in this run. No deployment or shared workflow was attempted.

The work above was committed as `7110e92bb1ab89edd5d1d8f9c8a3b2a7b5fed848`;
the JJ-fork branch resolved to that exact hash after push. A fresh GitHub
clone at that revision followed the written guide with a new locked editor
build, two new disposable databases and the private fixture/archive. Both
the joined runner and seed/storage runner exited 0. The joined runner
verified source preservation and its restart returned the exact reviewed
Markdown again. The separate seed/storage run again passed four Django tests,
native BlobDB verification and zero changes after restart. Its app, database,
volume and scratch state were removed, and the outer replay removed the
new clone and editor build. Evidence is in
`/home/jj/lab/jjparallel-dt-evidence-guide-20270101`, including
`commit.txt`, `checks.txt`, `guide-result.txt` and both runtime receipts.
The replay confirmation and Minutes proposal were pushed as
`88631afdbbc314b6fdad9da407df8d3016bcf693`.

The independent fictional history run used `DT_STABLE_PROOF=1
DT_FICTIONAL_BROWSER_PROOF=1` with the same private input paths. After the
recorded materials and native post-restart checks passed, it added a fictional
meeting, slide and presenter in its own database. Chromium found the slide
by presenter email, displayed the presenter, opened revision 00 from the
revision list, and downloaded the exact 14,791 historical PDF bytes.
[Sanitized receipt](evidence/reconstruction/fictional-browser-checkpoint.json).
Raw evidence is under
`/home/jj/lab/jjparallel-dt-evidence-fictional-history-native-20270101`.
Exit 0, cleanup true, source preserved. An earlier isolated run at
`/home/jj/lab/jjparallel-dt-evidence-fictional-history-20270101` exited 1
when an ordinary save triggered Datatracker's history assertion. The
corrected fixture used native `Document.save_with_history()` for both
versions. The approved MCP 503 archive supplies revision 00; the fictional
result does not establish an earlier version of either approved deck.

### Remaining runtime references and decisions

The approved navigation, About/footer, mailing placeholder, local notes,
and chat changes remain covered by the existing proofs linked from the
[reference removal plan](datatracker-ietf-reference-removal-plan.md) and
[hard-coded URL register](../LIST%20OF%20HARD%20CODED%20URLS.md).
Additional source-confirmed routes and dependencies:

The role/reference audit first observed three inherited identities on a
disposable target. The Secretariat menu used the IETF label, iCalendar used
`datatracker.ietf.org` in its producer metadata, and password-reset mail
claimed the IETF Secretariat. The corrected audit at
`/home/jj/lab/jjparallel-dt-evidence-role-editor-20270101`
returned an exit-0 `role-reference-audit` step. Its preceding calendar
attempt hit the IETF-meeting-only agenda route. The native interim route is
`/meeting/{number}/sessions/{acronym}.ics`.

With the approved cleanup, the menu presents the existing Secretariat role
without an organization qualifier. The four native calendar producers use
`DATATRACKER_SITE_NAME` and the hostname of `IDTRACKER_BASE_URL`. Agenda
event UIDs remain compatible with existing subscribers. The password-reset
signature comes from `DATATRACKER_SITE_NAME`; the HTTPS reset link still
uses the configured Django Site domain. The captured email was generated
for a fictional account and did not use SMTP. The optional reference runner
overlays the three scoped source files onto the pinned fixture runtime.

`/home/jj/lab/jjparallel-dt-evidence-configured-identity-20270101` records
`DT_STABLE_PROOF=1 DT_REFERENCE_PROOF=1 bash scripts/reconstruction/verify-mcp503.sh`
with the standard private arguments. The [sanitized receipt](evidence/reconstruction/configured-identity-checkpoint.json)
contains the six role observations, the CSV, calendar product IDs, configured
origins and reset signature. The basic seed, exact material bytes and owned
restart checks also ran. The final runtime receipt records exit 0, removal of
owned resources and preserved original source. The native outbound sender
still comes from `DEFAULT_FROM_EMAIL`, which has an inherited upstream
default. A team sender requires its actual configured mailbox. IETF meeting
summaries remain accurate to their records. The inherited registration link
inside the important-dates description is tracked with the deferred
registration provider work.

Separately, `DT_STABLE_PROOF=1 DT_EDITOR_REGRESSION_PROOF=1` passed all 19
existing Django tests in a clean native test database with the standard names
and immutable fixtures. Exact log:
`/home/jj/lab/jjparallel-dt-evidence-editor-clean-tests-20270101/editor-regressions.stderr`.
The earlier attempt under the custom test runner raised a `NoneType` iteration
error before discovery. The corrected harness invokes Django’s test database
setup and the existing fixture loader directly. It removed the test database,
app, volume and scratch state; the final runtime receipt records exit 0.

| Surface | Effective behavior to verify or decision needed |
| --- | --- |
| Static, CDN, archive, absolute material URLs | `ietf/settings.py` defines `STATIC_IETF_ORG`, `IETF_HOST_URL`, `MEETING_DOC_LOCAL_HREFS` and `MEETING_DOC_CDN_HREFS`. `ietf/doc/models.py:Document._get_ref` combines URL dictionaries and base origins. The isolated local file proof qualifies the configured routes. Remaining CDN and proceedings behavior awaits approved destinations and review of consumers. |
| JSON, interactive agenda and proceedings | `ietf/meeting/urls.py`, `ietf/templates/meeting/proceedings/`, `ietf/api/` and the agenda client may emit independent destinations. The approved agenda notes route stays local. Unapproved JSON/proceedings changes remain deferred. |
| Role-specific navigation and emails/exports | `ietf/templates/base/menu_user.html`, role-specific views, `ietf/templates/doc/mail/` and generated exports need checks with actual receiving roles and the intended canonical origin. A local anonymous page audit does not qualify these paths. |
| Media, optional integrations and workers | The [media review](media-destination-review.md) covers inherited streaming/player and attached recordings. Registration, IANA sync, mail archive, YANG, author-tools and RFC Editor settings need actual team provider/workflow choices. The disposable run keeps workers off and does not contact these services. |
| Existing database URLs and public data scope | URLs in abstracts, external resources, group/session metadata and archived material need the selected target dataset and team visibility policy. Existing information and source/license attribution require preservation during any scoped cleanup. |
| Editor and network | `ietf/local_editor_settings.py` and `scripts/local-grid-editor/main.go` describe the existing explicitly local configuration. The runtime proof below uses its own scratch state. Approved nonlocal embedding origins, service endpoint and public/private network exposure remain operator-owned. |

### Remaining acceptance inputs

| Item | Minimum dependency |
| --- | --- |
| DT-07 | Privately supplied active target Email bindings for `jj`, `steve`, `cswg-chair` and `cswg-delegate`. Role bindings need active target accounts. |
| DT-10 | The DT-07 bindings for real presenter checks. Real historical verification needs a designated multi-revision workshop document with verified prior/current revision metadata and exact material bytes. The approved package contains revision 00 only. |
| DT-11 receiving environments | A designated private two-host test environment, reachable Datatracker/editor origins, their allowed embedding configuration and server-side secret reference. The local software and native lifecycle proof are already qualified. |
| DT-13 | The representative target roles, canonical origin/provider settings, approved dataset and visibility policy for a release-wide audit. Any change to retained role labels, export identifiers or mail copy needs a scoped decision. |
| DT-14 | Explicit scope for JSON/proceedings changes and real media/optional-provider inputs. |
| DT-15 | Decision on adopting the separate Related materials prototype and its curator permissions. |
| DT-16 | A selected shared Datatracker, JJ's assigned workflow role and an agreed pilot. |
| DT-17 | A selected private GitHub/Gitea repository, owner/access list and public-metadata policy before fictional direct-link trials. |
| DT-18 | A legacy conversion decision and the recording capture/hosting policy. |
| DT-19 | Authorized private transfer of the pinned images and private inputs if needed, and Steve's own guide replay and feedback. |

DT-15 branch history was fetched into a temporary Git repository and removed
after inspection. At the recipe milestone the branches diverged by 27
reconstruction commits and 12 prototype commits after
`481154748cf6113efe7af48940074adab1a3bdb8`. The separate prototype tip is
`f2f60955c23814fca9ff5c99ce514ce7224814d0`. No integration decision was made.

The coordinator also requested a separate mapper handoff review of native
sanitizer preview, existing-state lookup and conditional submission.
JJ explicitly authorized the standalone implementation. The
[native v1 contract](datatracker-minutes-mapper-contract.md) has state and
preview routes plus an opt-in header on the ordinary upload route. Both
writers take the meeting lock. The guarded path validates the existing
native form, binds actor/target/state and input/output fingerprints, stages
exclusive revision files, and preserves the ordinary form and notices.
Shared and replacement scopes and format changes remain outside the
initial guarded interface.

`DT_STABLE_PROOF=1 DT_MINUTES_GUARD_PROOF=1 bash
scripts/reconstruction/verify-mcp503.sh` used the standard private
fixture/archive, lab work root and a new evidence directory. The first
attempt `/home/jj/lab/jjparallel-dt-evidence-minutes-guard-20270101` reached
the guarded write and found a missing Blob model import. Its test-class
order also allowed a transactional suite to flush fixtures used by
earlier-style TestCases. Cleanup and original-source preservation passed.
The corrected native run is at
`/home/jj/lab/jjparallel-dt-evidence-minutes-guard-rerun-20270101`.
All six tests passed. The native bootstrapping and checks, stable seed,
recorded files and owned restart also passed. The runner exited 0 and
removed its resources. The [native receipt](evidence/reconstruction/minutes-guard-checkpoint.json)
records the two outcomes and tested limits.

The implementation was pushed to the JJ fork at
`608c56add9b5da0a8a46f854f9bc5b0eac61baab`. The tested storage rollback
uses one PostgreSQL alias for metadata and BlobDB, so separate database
commit atomicity is outside that result. The follow-up at
`/home/jj/lab/jjparallel-dt-evidence-minutes-compatibility-20270101` reran the six
guarded tests together with seven existing legacy Minutes/agenda tests,
including shared revisions/replacements, reclaiming a document name,
unscheduled sessions, interims and narrative minutes. The runner exited 0
and verified cleanup and source preservation. The preceding compatibility
attempt reached 12 successful tests and exposed a missing `agenda` alias
in the disposable test settings. The fix used a dedicated in-memory cache
in that overlay. Application settings stayed outside the test adjustment.

The mapper independently ran the compiled CLI at
`8dd436702fcc1a1e50214bf7d8f0d26f751e1604` against the exact native pin
in a separate database. Its 67 assertions verified HTML and HTM creation and
revision, ten non-mutating previews, four guarded writes, an ordinary writer
winning the interleave, and two stale 409 responses without partial effects.
The fixture replaced the successful HTM revision response with HTTP 503.
The client retained the uncertain outcome and reconciled with GET requests
only, confirming the selected native revision, actual actor, stable
association and prior and current bytes. The mapper reported removal of its
database and owned runtime. Its current-pin PDF/TXT adapter regression
also passed 67 assertions and six fixture uploads.
[Published mapper report](https://github.com/computerscienceiscool/datatracker-artifact-mapper/blob/903ec55d0591801a437924f12568e537e79036c7/docs/coordination-26-09-status.md#todo-030-native-guarded-acceptance).
Repo-local TODO 006 is complete.

### Standalone TXT-to-PDF transition

JJ approved the opt-in transition for one existing, unshared Minutes
document. The [v2 contract](datatracker-minutes-mapper-contract.md#standalone-txt-to-pdf-v2)
adds two dedicated routes while retaining the v1 state, preview and guarded
submit behavior. The transition requires an active TXT document with one
same-group session association and the existing scheduled-session,
material-manager and cutoff checks. The preview binds the old TXT bytes,
its exact route, the same document and link, the next PDF destination,
actual actor and expected effects. The current extensionless Minutes route
bypasses the page cache so the first post-commit GET selects the new PDF.

`DT_STABLE_PROOF=1 DT_MINUTES_GUARD_PROOF=1
bash scripts/reconstruction/verify-mcp503.sh` used the standard private
inputs and evidence root
`/home/jj/lab/jjparallel-dt-evidence-minutes-transition-20270101`.
All 18 native tests passed. They include five new v2 tests for prior TXT
preservation, exact PDF download and current resolution, distinct v1/v2
bindings, invalid and occupied destinations, signed state drift, ordinary
writer interleaving, v2 concurrency and storage failure. The suite also
refused external Minutes links and missing prior BlobDB bytes.
The latter test and associated check were added to the owned scratch
overlay before test execution. The committed implementation and test file
match the SHA-256 digests captured from that overlay.
Native setup, stable fixture, exact material reads and restart passed.
The runtime receipt records exit 0, cleanup and source preservation.
The native v2 pin is `2f4d8ad1bea98a678fffcbfbb3e98166876fedf1`.
The independent mapper compiled its client from `f105501415917cbc2674813fc35cffbd00a1675d` and
recorded its verification in the mapper coordination report under TODO 031. The fixture passed 29
assertions, with 156 GETs and six POSTs. Those POSTs included the original TXT,
three previews, one guarded commit and one stale refusal. It replaced the
successful guarded response with HTTP 503. The same document and association
remained attached to the fictional session. Authenticated GET-only recovery
verified the 391-byte old TXT, the exact 19,612-byte revisioned PDF and the
same PDF from the current URL. Repeating reconciliation issued no HTTP
requests. The mapper removed its separate database and owned runtime.
On the same native pin, the mapper also repeated the 67-assertion v1
HTML/HTM proof, the 67-assertion PDF/TXT regression and 42 Markdown checks.
Repo-local TODO 007 is complete for the approved standalone v2 scope.

### Native Minutes removal and schedule ordering

The disposable before run reproduced two ordering gaps. Ordinary Minutes
removal completed while another connection held the guarded writer's
Meeting row lock. Deleting the official assignment after review also
completed while a v2 writer was paused, and the writer committed against
the stale assignment. Cancellation already waited on the Session row lock.

Ordinary removal now takes the native Meeting lock and reloads the link
before checking permission and cutoff. Guarded preview and submit stabilize
the official schedule, existing assignments and slots under the writer lock.
The signed review now includes the relevant schedule coordinates. Moving an
official slot while the session is still scheduled invalidates v1 and v2
previews with `409 state_changed`. Completed cancellation returns `403`
under the existing permission check. A changed canonical filename is
refused before the staged writer opens the destination.

The standard private `verify-mcp503.sh` invocation with
`DT_STABLE_PROOF=1 DT_MINUTES_GUARD_PROOF=1` ran before and after the fix.
Evidence directories are
`/home/jj/lab/jjparallel-dt-evidence-minutes-ordering-before-20270102`
and `/home/jj/lab/jjparallel-dt-evidence-minutes-ordering-fixed-20270102`.
The before suite ran 21 tests with two failures. The corrected suite ran
23 tests and exited 0, including native upload and ordinary UI regressions.
The fixture, HTTP material checks and restart passed. Both runtimes
reported cleanup and source preservation. The tested fix was published and
the JJ-owned branch verified at `89db7543675f5ff3667fa419eea1621d9896f7ac`.
The independent mapper proof on that exact native commit used mapper
`2896026511a9dfd656c7b4800fee820f605340ab` and passed 28 checks over 20
requests. It observed PostgreSQL blocking ordinary removal behind the
Meeting lock, one native unlink, stale v1/v2 preview refusal after slot
moves and removal, and `403` after cancellation. It verified the original
bytes and revision event and removed its separate database and runtime.
[Mapper TODO 032 evidence](https://github.com/computerscienceiscool/datatracker-artifact-mapper/blob/85efb99e9a0b3b0e1938e3a1723ac7657817ff21/docs/coordination-26-09-status.md#todo-032-native-minutes-removal-and-schedule-freshness).
Repo-local TODO 008 is complete.

### Guarded shared PDF Minutes revision

JJ approved revising one active PDF across all its existing associations
in one scheduled meeting and owning group. The dedicated v3 preview and
submit routes check native material permission, cutoff and schedule for each
linked session. The signed preview binds the complete ordered set, schedule
fingerprint, current revision and exact old/new bytes. A successful write
updates only the reviewed link revision fields and records one native
revision event. V1 state recovery, v1/v2 writes and ordinary upload routes
remain available under their existing rules.

The standard private disposable reconstruction invocation with
`DT_STABLE_PROOF=1 DT_MINUTES_GUARD_PROOF=1` used
`/home/jj/lab/jjparallel-dt-evidence-minutes-shared-v3-20270102`.
All 29 native tests passed, including six new v3 tests for exact old/new and
current PDF routes, same document/link IDs, peer permission and
inactivity, foreign or ambiguous associations, peer slot drift and link
addition, distinct signing scopes and storage rollback. The fixture, HTTP
material checks and restart passed. The owned runtime was cleaned up and
the source was preserved.

The native implementation was published and the JJ-owned branch verified
at `7ef65eb385d896a3f5a39a875a772364bbcf07d5`. The initial concurrency run at
`/home/jj/lab/jjparallel-dt-evidence-minutes-shared-race-20270102`
returned the expected HTTP statuses, then failed a post-write assertion
that read the test Session's cached Minutes instance. After re-querying
the saved row, the same implementation passed all 30 native tests at
`/home/jj/lab/jjparallel-dt-evidence-minutes-shared-race-fixed-20270102`. Concurrent requests from opposite linked
sessions produced one HTTP 200 and one stale HTTP 409. The document
advanced by one revision with one event and both links advanced in place.
Ordinary removal then detached just one link and invalidated a fresh
preview. The suite also checked a peer-only slot move and a changed PDF
against the signed source. The native fixture and post-restart reads passed.
The runtime reported cleanup and source preservation.

The independent mapper built commit `cae3e99cb906054f5f5aecd17e3dc3d4542b6ece`
and passed 33 v3 assertions over 195 GETs and nine POSTs against the exact
native pin. A review obtained from the opposite link became stale after
the successful revision, and its submit returned 409 without partial effects.
The fixture replaced the native success response with a 503. Authenticated
GET-only recovery found the same document and both link IDs, the recorded
actor and revision event, and exact old, new and current PDF bytes. The
19,612-byte prior PDF matched SHA-256
`1758a5ba9f49c2f18df26618805d24021b76e7b2dbbeb763464c0c185359d3bf`.
The 19,625-byte revised and current PDF matched SHA-256
`0daa6d70390377a925eeabf257302f1b0a22801ffbcc8768ec3c6dc9b9631a49`.
The same pins passed the affected v1 and v2 suites (67 and 29 assertions)
and 25 targeted mapper Go checks. The mapper removed its separate runtime
and test databases.
[Mapper TODO 033 evidence](https://github.com/computerscienceiscool/datatracker-artifact-mapper/blob/4e3a9a002b7c5153c2235c3a2d570c693a0f178a/docs/coordination-26-09-status.md#todo-033-native-shared-pdf-mapper-proof).
Repo-local TODO 009 is complete for the authorized shared PDF scope.

### Bounded one-peer PDF Minutes replacement

JJ approved the v4 split for one owner and one peer in the same meeting
and owning group. The owner retains its document and revision history.
The peer retains its association ID and receives a distinct canonical
Document at revision `00` with the exact prior PDF and source provenance.
The [root README](../README.md#guarded-pdf-minutes-split) records the
supported scope, single-database storage profile, rollback, and GET-only
recovery. The [v4 contract](datatracker-minutes-mapper-contract.md#one-peer-pdf-replacement-v4)
specifies the three new routes and their wire fields.

Use the standard private `verify-mcp503.sh` invocation with
`DT_STABLE_PROOF=1 DT_MINUTES_GUARD_PROOF=1`. The initial evidence at
`/home/jj/lab/jjparallel-dt-evidence-minutes-replacement-v4-20270102`
showed five failed assertions and one setup error because the stock fixture
assigned both slots the same scheduled minute. The corrected fixture
assigns a distinct minute and has an explicit collision refusal test.
In the follow-up at
`/home/jj/lab/jjparallel-dt-evidence-minutes-replacement-corrected-20270102`,
the full split test passed both later standalone edits and all five
downloads, and staged-write, association and deferred-constraint failures
rolled back. The snapshot assertion assumed a successful state body
when testing denied and canceled peers and required a fixture correction.
Both disposable runs finished cleanup. The next run at
`/home/jj/lab/jjparallel-dt-evidence-minutes-replacement-final-20270102`
passed all ten v4 tests. An older v3 test saw another synthetic meeting's
PDF through a reused cached URL. Giving each test fixture a distinct
in-memory cache retained warm-cache assertions within each scenario.
The unchanged application at `32fde1866b0ec6ae904e02267f3fbaddb8c53bd0`
then passed all 40 native tests at
`/home/jj/lab/jjparallel-dt-evidence-minutes-replacement-isolated-cache-20270102`.
Its runtime reported cleanup and source preservation.

The independent mapper archive
`7d299e09a2c8b6466e91b594c749fc17cdf02148` passed 79 v4 checks and
67, 29, and 33 affected v1–v3 checks on `32fde1866`, including the
five exact downloads, GET-only recovery, and separate later edits.
[Mapper TODO 034 initial evidence](https://github.com/computerscienceiscool/datatracker-artifact-mapper/blob/56d7f43bff6d430eef2646475d9261b1dfeb0ca7/docs/coordination-26-09-status.md#todo-034-exact-native-one-peer-replacement-proof).
The final app commit `d400ab0c18133398da704616c1792933ab2a2e9b` adds
an exact-byte refusal in v4. Identical preview and submit returned
`409 unsupported_scope` with the original document, both links, history
and stored bytes intact. The distinct replacement still created two
independently editable documents. This check is confined to v4.

The final run used `DT_STABLE_PROOF=1 DT_MINUTES_GUARD_PROOF=1` and the
standard private reconstruction arguments. A temporary copy of
`verify-mcp503.sh` resolved the same source checkout and selected only
`ietf.meeting.test_minutes_replacement` for the native regression phase.
All 10 v4 tests passed. Exact fixture downloads and restart passed as well.
The disposable app, database, and temporary driver were removed. The
runtime confirmed cleanup and source preservation.
Evidence is at
`/home/jj/lab/jjparallel-dt-evidence-minutes-replacement-identical-20270102`.

The independent mapper archive
`2c45620e05f2b5c4bf3a302da42fc79809b16c07` ran the compiled v4 client
against exact native `d400ab0c1` and passed 94 assertions. The unchanged PDF
received HTTP 409 and CLI preview exit 2 with no review receipt, journal, or
submit. A distinct PDF still split the document, preserved the exact prior,
replacement, and copied bytes across five download routes, and recovered
with authenticated GETs after a simulated lost submit response. Later
owner and peer edits remained independent. The mapper removed its own
database and runtime.
[Mapper TODO 034 final evidence](https://github.com/computerscienceiscool/datatracker-artifact-mapper/blob/75f45dfca886b535b5796ae412adaa0bf922d10f/docs/coordination-26-09-status.md#identical-pdf-refusal-on-the-updated-v4-pin).
Repo-local TODO 010 is complete for the approved v4 PDF split.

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
