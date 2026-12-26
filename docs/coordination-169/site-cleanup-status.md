# Datatracker site cleanup — Stream A

Status: ready for coordinator review. Scope: 26-09 TODO 122, coordinated by
26-09 TODO 169.

## Baseline

- Git root and working directory `/home/jj/lab/cswg/datatracker`.
- Branch `jj/datatracker-grid-editor-integration`, starting HEAD
  `35400aa281ea9b5ce05722b79b54815db13a7652`.
- Five pre-existing untracked files are outside this batch: `AGENTS.md`,
  `PRESENTATION-CONTEXT.md`, `docs/cswg-menu-customization-mockup.md`,
  `docs/datatracker-integration-spec.md`, and `scripts/upload-presentation.sh`.
  Starting status showed no tracked modifications.
- The configured branch remote is `https://github.com/computerscienceiscool/datatracker.git`.

## First batch

Compare the hard-coded URL register with current menu and material code,
including group-menu generation and site-owned links that still depend on an
absolute base URL. Preserve approved mailing-list and team chat status text.
Separate already implemented behavior from open configuration, citations and
paused work. Use source manifests to reconcile the two Datatracker-tour
checkouts and record unresolved attribution explicitly.

## Changes and checks

- `ietf/templates/meeting/upload_session_slides.html` uses the canonical
  root-relative document route for the title of an existing deck in the
  proposal form. Previously the title used `get_href()`, which generates a
  content link and can depend on the configured absolute base URL. The
  separate Propose revision action still uses its existing named route.
- `ietf/doc/test_local_material_navigation.py` verifies the login gate, the
  document link, and the proposal link on both simulated Host headers.
- `LIST OF HARD CODED URLS.md` records current dispositions and the split
  between the Groups template, the database query and the cached child-menu
  endpoint. Its old URLs remain evidence of the original baseline.
- The guarded `docs/evidence/local-material-navigation/run_t122_navigation.py`
  ran eight tests successfully in a new PostgreSQL container on internal
  Docker network `jj169a-35400aa-nav`. The first attempt exposed a missing
  `citext` extension. After adding `citext`, `pg_trgm`, and `btree_gin` to
  the disposable `template1`, the rerun exited 0. It covered four existing
  search/session tests, the new proposal test, and three download URL tests.
- Isolated headless Chrome exited 0. Through `127.0.0.1:40117`, the test-only
  server supplied a fictional signed-in session and rendered the proposal page
  with HTTP 200. Chrome observed `/doc/slides-jj169a-browser-check/` for the deck
  title and `/meeting/80/session/1/slides/slides-jj169a-browser-check` for Propose
  revision. Clicking the title opened the document on the same origin with
  HTTP 200 and showed its expected title. The group submenu endpoint also
  returned HTTP 200 from this fixture. An earlier browser attempt reached the
  login form because the fixture session did not carry through the redirect.
  The final check exercised authenticated rendering and navigation, not the
  normal browser login flow. The isolated server did not serve two font URLs.
  No visual or deployment signoff is implied.
- The test containers, their in-memory PostgreSQL data, the internal Docker
  network and the loopback relay were removed. The local test port, named
  containers and network no longer appeared in follow-up checks. No demo app,
  editor, Vesta tunnel, or shared database was restarted or written to.

## MCP 503 source reconciliation

| Checkout | Observed evidence |
| --- | --- |
| `/home/jj/lab/cswg/workshop-2026-12-03-datatracker` | `main` at `4b32f99`, with an untracked PDF. The manifest says IETF Datatracker, `2026-12-03`, `presenters: []`, and `meeting_context.source_name: mcp-503-cswg-workshop-status`. |
| `/home/jj/lab/workshops/workshop-2026-12-03-datatracker` | `main` at `1fc4b3b`, with a modified `index.html` and untracked PDF. The README presents the same titled tour, but this checkout has no `presentation.json` or matching MCP metadata comment. Its relationship to JJ's actual presented/exported version is unconfirmed. |
| `/home/jj/lab/cswg/workshop-2026-12-03-ietf-trip-report-stevegt` | The manifest says IETF 127, `2026-12-03`, presenter Steve Traugott, and the same MCP 503 context. Presenter credit in a source manifest does not verify the destination author field. |

`diff -u` on the two tour READMEs showed only the MCP 503 metadata comment and
surrounding whitespace. That identifies the same slide text in both sources,
without establishing that the generated files or delivery history match.

26-09 TODO 122 records the prior Dec 3, 3 p.m. PST official-slot check for both
MCP-linked manifests. The present source check confirms the date and source
name in both manifests without issuing requests to the shared demo. To close
the remaining identity gap, JJ needs to confirm the presenter or presenters of
the Datatracker tour, which checkout supplied the presented deck, and whether
the older checkout represents a separate presentation with a separate date.
Before applying trip-report credit, confirm the intended Datatracker author
credit and use an authorized account. No publication or metadata writes were
performed.

## Remaining decisions

- `ietf/templates/meeting/session_materials.html` frames fetch agenda and
  minutes content and the slide list uses versionless file links. Keep those
  file semantics. A future change can generate the equivalent local material
  routes after verifying legacy format, revision and explicit external URL
  behavior. The JSON and proceedings references need the same review.
- `ietf/templates/base/menu.html` still has local IETF workflow links such as
  Past IETF meetings and IESG agenda. If the team wants an independent default
  menu, one option is a local **Past conferences** entry linking to the
  existing past-meetings route in that profile, with IETF governance links
  accessible in the IETF profile. That requires a team-menu decision because
  the current past-meetings route lists IETF meeting records. The BOF and
  media reviews remain paused.
- Real site and editor origins, optional services and inherited outbound jobs
  need separate decisions before production use. The source inventory cannot
  establish effective production settings, database-stored link contents or
  outgoing email/export behavior. The complete presenter discovery catalog
  remains outside this navigation batch.

## Commit and handoff

Scoped cleanup commit `ffcf601dd` was pushed successfully to
`https://github.com/computerscienceiscool/datatracker.git`, branch
`jj/datatracker-grid-editor-integration`. Before the change, `git ls-remote`
verified that exact fork branch at `35400aa281ea9b5ce05722b79b54815db13a7652`.
The push advanced the fork from `35400aa28` to `ffcf601dd`. `origin` points to
`ietf-tools/datatracker`.

Next: confirm the tour presenter and delivery source, then resolve the team
menu and service choices separately from the paused BOF and media work.
