# List of hard coded URLs

December 23, 2026 · Datatracker fork · Related TODO 122

**Release requirement: no invented destinations or development placeholders in
production configuration, generated links, redirects, or browser requests. No
inherited IETF/IRTF navigation or notes-service connection in the finished site.**

This file is a work register, not a release approval. The installation is still
a local development instance. The entries below identify source locations and
required actions; they do not imply all these paths have been exercised.
The final hostname and several optional team services have not been selected.
Keep unknown destinations unset and omit unavailable actions rather than inventing
a working-looking URL.

## Navigation batch — implemented and verified

**Current result:** local Home/About footer; inherited organization and
unconfigured registration/status/support/list/privacy destinations removed;
local About/version information; no inherited website-search button. Optional
service URLs are empty settings, not fake addresses. Old release bookmarks now
stay local instead of redirecting upstream. The accepted mailing-list text is
informational. BOF/group tools and the hierarchy are preserved.

[Implementation, configuration names, and verification](docs/independent-navigation-cleanup.md):
53 focused tests, plus 29 anonymous and 24 signed-in browser checks on each local
origin passed. The later chat batch below preserves that feature with visible setup status; other integrations remain unfinished.

The following four-page review is the **before-change baseline**. Its table
records the reasoning for this batch, not a claim that removed links still appear.

Anonymous GETs of the local home, document search, MCP 503 session, and About
pages found **22 unique inherited destinations** across navigation, footer,
search references, session chat, and About content. This is not a count of
menu/footer links alone. The external links were inspected, not followed.
[Exact per-page destinations](docs/evidence/menu-footer-review/rendered-links.json)
and [repeatable local-only reader](docs/evidence/menu-footer-review/review-menu-footer-links.py).
No application code, configuration, or records changed in this review.

| Current item | Recommended next change | What is already known |
|---|---|---|
| Inherited footer organization block | Replace with local Home and About navigation; add CSSG navigation only using its verified real group route. | Home and About returned 200 locally. The group hierarchy and CSSG behavior are outside this navigation change. |
| Registration | Omit until a real team/conference registration destination is configured. | Current template links to IETF registration. No team registration URL has been selected. |
| System status, in menu and footer | Omit both while unconfigured; use one optional configuration source when available. | Both current entries point to IETF status. No team status destination has been selected. |
| User → List subscriptions | Remove inherited IETF, IRTF, IAB, and RFC Editor destinations. If retaining an informational menu item, use the already accepted plain “Mailing list coming soon” text. | No list exists yet; this must not be a fake signup link or form. |
| Report a bug, in header/menu/footer | Configure one verified team issue/support destination; omit unconfigured destinations. | The current GitHub URL belongs to upstream; default mailto is tools-help@ietf.org. The existence of a fork does not verify its Issues configuration. |
| Local About page and footer About label | Describe this installation and its actual local version; stop presenting upstream organizational history as the site's identity. | `/release/about` is local but currently describes IETF and contains upstream URLs. Preserve required source/license notices separately; changing this page does not authorize deleting provenance. |
| Search-page website-search button | Remove the inherited IETF website search; retain existing local document search and informational mailing-list text. | The current external button was observed in the search-page GET. |
| Session chat — earlier review | Subsequently implemented with visible “Team chat is not configured” text; real provider selection remains open. | The baseline generated an IETF Zulip URL. That inherited fallback has now been removed; see the completed chat batch below. |

Implemented approach: root-relative named routes for this installation's
pages; explicitly configured URLs for actual external team services; omit an
optional action when unconfigured. No fake `.example` target, guessed email
address, or `#` link pretending to be a real service. If new configuration is
added, templates should read a shared source so header/menu/footer stay aligned.
The optional-navigation settings are now implemented; their names and defaults are in the linked proof.

Keep BOF functions, local group navigation, roles, and the agreed hierarchy.
Removing an inherited external destination does not require disabling those
local mechanisms. Role-specific pages beyond the anonymous menu and conditional
production branches still require separate verification.

## Team chat — visible capability, real destination pending

JJ approved **“Team chat is not configured”** as visible informational text.
This now appears on active group pages, meeting controls, proceedings fallbacks,
and the wide/compact interactive agenda. It has no fake href and is not a working
chat action. The default live/archive URL patterns are empty; the inherited
Zulip and date-based Jabber fallback were removed. Existing configured chat and
uploaded chat-log records remain supported.

The interactive agenda's separate old Notepad URL was also removed from its
client URL map. List/modal controls now use the local workspace identity from
the agenda API, whose editor endpoint retains login/action checks. The agenda
cache version was bumped to invalidate old links.

[Implementation and evidence](docs/team-chat-status-and-agenda-links.md):
66 focused tests, successful local Vue build, 25 actual chat/agenda browser
checks per local origin, and 24 signed-in editor checks passed. Group flags,
hierarchy, published documents, and uploaded chat logs were not changed.

## Grid Editor and placeholders — start here

| URL or value | Exact source | What it is | Required disposition |
|---|---|---|---|
| `https://services.example.test/...`, `support@example.test` | `ietf/release/tests.py` | Explicit mocked settings used to verify optional navigation and email behavior. | Test fixtures only. All actual optional navigation settings default to empty strings; no test destination was configured in the running site. |
| `https://chat.example.test/...` | `ietf/meeting/test_team_chat_navigation.py` | Fictional configured-room/archive values used in isolated tests. | Test-only. The actual live/archive chat patterns are empty, and the UI displays the approved setup status until a real provider is chosen. |
| `https://grid.example` | `ietf/meeting/tests_grid_editor.py:21`, `ietf/meeting/tests_grid_editor.py:36`, `ietf/meeting/tests_grid_editor.py:47`, `ietf/meeting/tests_grid_editor.py:222`, `ietf/meeting/tests_grid_editor.py:241`, `ietf/meeting/tests_grid_editor.py:257`, `ietf/meeting/tests_grid_editor.py:329`, `ietf/meeting/tests_grid_editor.py:345` | Fake service responses and test settings, including the existing fake Grid Editor client. It is not the running editor. | Keep a clearly fictional test destination inside tests. Prove it cannot appear in effective runtime settings, live mappings, rendered links, redirects, or handoff payloads. |
| `https://grid.example` | `ietf/meeting/test_material_manager_editor_access.py:18` | Fake backend origin for permission regression tests. | Test-only; never copy the override into a deployment profile. |
| `https://grid.example` | `ietf/meeting/tests_views.py:9291` | Test-only origin for the replacement behavior of the retired notes-import route. Retired-route behavior is verified in the linked notes-workflow proof. | Test-only; verify the old route makes no external request and cannot publish posted text. |
| `https://editor.example`, `https://handoff.example/open/...`, `vesta.example` | `ietf/meeting/test_collaborative_notes_navigation.py:18`, `ietf/meeting/test_collaborative_notes_navigation.py:24`, `ietf/meeting/test_collaborative_notes_navigation.py:62` | Synthetic test origins and simulated host headers; the handoff fixture is also in tests_grid_editor.py. | Keep tests isolated. A simulated Vesta hostname is not evidence of actual pass-through. |
| `https://notes.example.test/` | `ietf/utils/tests_hedgedoc.py:11`, `ietf/utils/tests_hedgedoc.py:36`, `ietf/utils/tests_hedgedoc.py:44` | Mocked legacy-client unit-test endpoint; no actual service is implied. The mocked-client test and disabled-default behavior passed. | Test-only; do not configure it as the real notes backend. |
| `http://127.0.0.1:3000` | `ietf/local_editor_settings.py:10` | Actual local Grid Editor helper used inside the port-8000 workspace; this address is hard-coded in the explicit development profile. | Development-only. Before nonlocal use, configure a real reachable editor origin or a same-origin proxy; test backend access, browser access, and handoff validation together. |
| `http://127.0.0.1:8000`, `http://localhost:8000` | `scripts/local-grid-editor/main.go:38` | Allowed parent origins for local editor embedding. These are real development addresses, not public release destinations. | Make the intended allowed origins configurable before nonlocal use; retain explicit origin checks. Do not replace them with a wildcard. |
| `http://vesta.d4.t7a.org:3050` | `ietf/settings_local.py:183` | Absolute base URL in the local development settings. | Keep internal browser navigation root-relative. Configure the actual origin where absolute links are necessary; a Vesta development address must not become the release default. |
| `http://static`, `http://blobstore:9000`, `http://host.docker.internal:8808/api/rfc_metadata_update/` | `ietf/settings_local.py:77`, `ietf/settings_local.py:87`, `ietf/settings_local.py:179`, `ietf/settings_local.py:183` | Container/internal development service addresses. These are not all browser destinations. | Verify each service is needed and reachable in the intended environment. Internal service DNS may remain environment-specific; do not expose those addresses as public links. |

Test fixtures can intentionally contain fictional addresses. That does not make
them valid release configuration. A test that uses `grid.example` must stub the
network; copying its settings or fake response into the real application would
be a defect. Conversely, deleting fixture URLs alone would not fix runtime
destinations. Inspect the actual settings and generated output separately.

The working local setup documented at commit `82645ec84` uses Datatracker on
port **8000** and the real local Grid Editor helper on port **3000**. It does not
use `grid.example` as its backend. The separate earlier port-18443 proof is not
the main application.

## Remaining inherited or external destinations

The menu/footer/search/About and chat rows below retain **historical values** for entries
removed in the verified navigation batch above. Other integration defaults remain
open. These are source-verified occurrences and established audit findings. Presence
in a conditional setting/template does not establish current visibility.

| URL or pattern | Stored or generated in | Required change before release |
|---|---|---|
| `https://www.ietf.org/search` | `ietf/templates/doc/search/search_form.html` | Remove the inherited external-search button; retain working local document search. |
| `https://www.ietf.org/how/meetings/register/` | `ietf/templates/base/menu.html` | Use a real conference registration destination if provided; otherwise omit. |
| `https://status.ietf.org` | `ietf/templates/base/menu.html`, `ietf/templates/base.html` | Use an actual team status destination or omit both entries. |
| `https://mailman3.ietf.org/mailman3/lists/` | `ietf/templates/base/menu_user.html` | Remove inherited list navigation or configure actual team lists. |
| `https://mailman3.irtf.org/mailman3/lists/` | `ietf/templates/base/menu_user.html` | Remove inherited IRTF list navigation. |
| `https://mailman3.iab.org/mailman3/lists/`, `https://mailman3.rfc-editor.org/mailman3/lists/` | `ietf/templates/base/menu_user.html` | Remove inherited organization list destinations. |
| `https://www.ietf.org/`, `/iesg/`, `/llc/`, `/privacy-statement/` on that origin | `ietf/templates/base.html`, `ietf/templates/release/about.html` | Replace inherited identity/navigation. Use actual local CSSG navigation where appropriate; provide real policy content without fabricating it. |
| `www.irtf.org`, `www.iab.org`, `www.ietf-ipm.org`, `www.rfc-editor.org`, `www.iana.org` footer destinations | `ietf/templates/base.html` | Remove/replace inherited footer organization block, including domains that an ietf.org-only search misses. |
| `https://github.com/ietf-tools/datatracker/issues/new/choose` | `ietf/templates/base.html`, `ietf/templates/base/menu.html` | Use the team's selected, verified support destination; do not assume the fork has the same issue-template route. |
| `https://github.com/ietf-tools/datatracker/releases/tag/...` | `ietf/templates/base.html` | Decide how to present accurate fork version/provenance; an upstream tag is not a release of this fork. |
| `https://www.ietf.org/`, `https://datatracker.ietf.org`, static/media/archive/audio defaults | `ietf/settings.py`: `IETF_HOST_URL`, `IDTRACKER_BASE_URL`, `STATIC_URL`, `STATIC_IETF_ORG`, `MEDIA_URL`, archive/audio settings | Review callers and effective settings, not just literals. Use configured team origins or existing local routes; check browser resource requests and standalone exports. |
| `https://author-tools.ietf.org/...` | `ietf/settings.py`: `RFCDIFF_BASE_URL`, `IDNITS_BASE_URL`, `IDNITS3_BASE_URL`, `IDNITS_SERVICE_URL` | Decide which workflows are needed; replace/disable external integrations rather than creating fake local equivalents. |
| `https://zulip.ietf.org/#narrow/stream/{chat_room_name}` | `ietf/settings.py`: `CHAT_URL_PATTERN`; `Group.chat_room_url()`, `Session.chat_room_url()` | Use the actual selected team chat integration, or omit unavailable links. No team chat endpoint is selected here. |
| `https://www.ietf.org/jabber/logs/...` | `Session.chat_archive_url()` in `ietf/meeting/models.py` | Remove/replace old-date fallback; test older conferences as well as current meetings. |
| `https://mailarchive.ietf.org`, `/api/v1/message/search/` | `ietf/settings.py`: mailing-list archive settings | Review actual callers; no team mailing archive is configured. The search-page archive button has already been replaced by informational text. |
| `https://www.ietf.org/proceedings/...`, `/archive/id/...`, `/charter/...`, `/slides/...`, `/lib/dt/documents/LIAISON/` | `ietf/settings.py` document/material dictionaries; `ietf/doc/models.py`; older meeting/export helpers in `ietf/meeting/views.py` | Keep team documents/revisions local and preserve existing identities. The approved slide search/title correction covers selected views, not every generator or export. |
| `https://registration.ietf.org/api/v1/participants-dt/` | `ietf/settings.py`: `REGISTRATION_PARTICIPANTS_API_URL` | Disable/replace inherited registration integration; never send team data to this default. |
| `https://datatracker.iana.org:4443/data-tracker/changes`, `https://www.iana.org/protocols/` | `ietf/settings.py`: IANA sync settings | Decide whether these inherited sync jobs belong in this installation; disable if unused. |
| RFC Editor index, errata, queue, and info URLs | `ietf/settings.py`; `ietf/templates/doc/search/search_result_row.html`, `status_columns.html` | Review inherited workflow requirements. Do not imply external RFC records belong to this site's team dataset. |
| `https://yangcatalog.org/...`, `https://www.yangcatalog.org/...` | `ietf/settings.py`: YANG submission/checker URLs | Inventory callers; disable unused integrations or configure actual approved services. |
| `https://meetings.conf.meetecho.com/...`, `https://mp3.conf.meetecho.com/...`, `https://meetecho-meetings.ietf.org/recordings/...` | `ietf/settings.py`: Meetecho session/onsite/stream/recording settings | Use actual team meeting/video services, or omit unavailable actions; changing a label alone does not integrate another service. |
| `https://www.youtube.com/watch` | `ietf/settings.py`: `YOUTUBE_BASE_URL`; recording records | A real external media host, not a placeholder. Review actual team recording policy/records; do not automatically rewrite existing recordings. |

The detailed [IETF reference-removal plan](docs/datatracker-ietf-reference-removal-plan.md)
records baseline destinations, existing approvals, and additional implementation
context. Its earlier notes-import row is a historical baseline. The
[local notes-workflow proof](docs/local-grid-editor-notes-workflow.md) records
the completed retirement and its test/browser evidence.

## Notes workflow status at this document checkpoint

- The main Notepad link and embedded Grid Editor were already browser-verified.
- The old import buttons have been removed and the main local web process reloaded. The minutes
  control reads **Open Grid Editor** and targets the existing local workspace.
- The three additional notes shortcuts and `Session.notes_url()` now use local
  workspace destinations with existing authorization checks.
- The old import URL now has a GET-only compatibility redirect; it no longer
  contains the external fetch or minutes-revision creation implementation.
  The source edits reject POST instead of publishing an old import form body.
- The legacy `IETF_NOTES_URL` default is unset, and the
  unused legacy client refuses an unconfigured service. Its unit tests use a
  clearly fictional, mocked `notes.example.test` destination.
- **Verified: 42 focused tests and 22 signed-in browser checks per local origin
  passed.** The main process was reloaded. The old GET redirects locally and a
  signed-in, CSRF-valid old POST returns 405. Real published minutes stayed
  unchanged. This does not establish a complete application-wide URL cleanup.

The intended local workflow is **Grid Editor → reviewed snapshot → Markdown
download → Upload revision**. Freezing/downloading does not itself publish or
approve minutes. Existing document URLs and revision history must survive.

## Video/audio — reviewed, implementation still pending

The [media destination review](docs/media-destination-review.md) identifies four
inherited video/audio/onsite/player URL defaults, their conditions, room-resource
and calendar/API consumers, and actual local profile/session results. Meeting
990's two sessions currently generate the inherited stream/onsite URLs; MCP 503
does not. No replacement service or working stream was established by this check.

Recommended next batch: empty inherited provider defaults; retain configured
capabilities and attached recordings; show visible video/audio setup messages,
and distinguish **“No recording has been added”** from an unconfigured recording
player. The proposed messages are not implemented yet. No application behavior
changed during this review. The inherited YouTube channel constant is also
recorded for separate review, without claiming an active import job exists.

## Additional client URL-map references found

The source inventory now includes `client/` and JSON URL maps. Two inherited
destinations remain in `client/shared/urls.json`: `bofDefinition` points to
`https://www.ietf.org/how/bofs/`, and `hackathonWiki` points to
`https://wiki.ietf.org/meeting/{meetingNumber}/hackathon`. They were not silently
removed with chat. Review their replacement/informational behavior while keeping
BOF and event features available. Video/audio service defaults also remain open.

## Additional URL sources that literal scanning cannot settle

1. Effective settings and environment overrides can differ from repository
   defaults. A local override is not a verified production configuration.
2. `Document.external_url`, group mailing/archive fields, meeting instructions,
   recordings, imported source content, and other database records can store
   absolute URLs. The seeded development database is not the final team dataset.
3. Browser links can be root-relative while exports/emails still generate
   absolute external URLs. Check redirects, API responses, rendered HTML,
   downloaded content, resource requests, and WebSocket handoffs separately.
4. Test fixtures and historical/citation material are not runtime service
   configuration. Preserve source provenance and required notices; do not
   silently rewrite approved documents to make a URL counter reach zero.

## Stream A disposition — December 25

See the [site cleanup report](docs/coordination-169/site-cleanup-status.md) for
the current checkpoint. The earlier tables retain their original before-change
URLs. These dispositions govern the remaining work in this stream.

| Item | Disposition | Current source and intended behavior |
| --- | --- | --- |
| Local header, footer, About, search, and release bookmarks | Already fixed | `ietf/templates/base.html`, `ietf/templates/release/about.html`, `ietf/templates/doc/search/search_form.html`, `ietf/release/views.py`. The earlier navigation proof covers the removed inherited destinations. |
| Mailing-list and chat setup text | Already fixed | `ietf/templates/base/menu_user.html`, `ietf/templates/doc/search/search_form.html`, `ietf/templates/meeting/team_chat_link.html`. Keep both messages as text until their real services are configured. |
| Notes workspace, retired external import, agenda notes controls | Already fixed | `ietf/meeting/views.py`, `ietf/meeting/models.py`, `client/`; existing local notes and chat proofs cover these changes. |
| Slide search and session slide/minutes titles | Already fixed | `ietf/templates/doc/search/search_result_row.html` and `ietf/templates/meeting/session_details_panel.html` use canonical record links for the selected types. |
| Existing deck title on the slide proposal page | Approved cleanup | `ietf/templates/meeting/upload_session_slides.html` used `get_href` for the title. It now uses the same named document route as the session and search titles. The proposal/revision action remains separate. |
| Agenda preview frames and slide files | Approved cleanup | `ietf/templates/meeting/session_materials.html` uses browser-specific file references from `ietf/doc/models.py`. Local agenda and minutes previews keep their revisions and meeting-specific slides keep their versionless file URLs. Configured external references retain their origins. |
| Proceedings files and explicit downloads | Deferred | `ietf/templates/meeting/proceedings/` and the configured reference dictionaries. Distinguish file content from record navigation before any further change. Existing explicit PDF routes remain available. |
| Upstream project, copyright and license references, and source-presentation links | Source citation | Keep provenance and genuine citations. Stored links and imported records require separate review. |
| Absolute site/editor origins and trusted browser parent origins | Configuration pending | Local development settings and `scripts/local-grid-editor/main.go` describe the demo. Select reachable origins before nonlocal testing. Existing internal browser links should use named local routes. |
| Team registration, status, support, privacy, mailing lists and chat service links | Configuration pending | Optional public site links default empty in `ietf/settings.py`. Provide real values for the corresponding settings before adding those destinations. |
| Registration API, IANA sync, mail archive, author tools, YANG and RFC Editor workflows | Deferred | `ietf/settings.py` retains upstream service defaults. Callers include `ietf/meeting/utils.py`, `ietf/sync/tasks.py` and the document templates. Decide which integrations are needed and review effective configuration and outgoing requests separately. |
| Inherited labels on local IETF/IESG routes and BOF/Hackathon help links | Deferred | `ietf/templates/base/menu.html`, `ietf/templates/base/menu_user.html`, `client/shared/urls.json`. Preserve the underlying group tools. Decide wording and help destinations separately. |
| Video, audio, onsite tools, recording links and player defaults | Deferred | Paused. See `docs/media-destination-review.md` for the provider and caller inventory. |

The Groups menu combines template links with database data. The server renders
parents from `ietf/doc/templatetags/wg_menu.py` and an additional group-type list
from `ietf/doc/templatetags/active_groups_menu.py`. The parent tag calls
`parents.all()` before evaluating the queryset and applies the configured demo
roots/archives. The JavaScript submenu loads the separate `group_menu_data`
endpoint, which queries groups and uses a 30-minute page cache. A fixed rule
or route in either layer can still affect database-derived entries.

## Release checks — open, not completed by this document

- [ ] Select real deployment origins for Datatracker and Grid Editor; remove
  local development origin defaults from the chosen release configuration.
- [ ] Configure the editor/backend/browser handoff and parent-origin allowlist
  together; verify from another computer. This is not production deployment work
  assigned to JJ by creating this document.
- [ ] Remove inherited IETF/IRTF destinations from relevant visible navigation,
  service integrations, emails, and exports, using actual team destinations.
- [ ] Verify no `.example` / `.test` test addresses or development localhost/Vesta
  addresses escape into the selected release's settings or generated output.
- [ ] Verify anonymous and relevant signed-in views, including menus and old URLs.
- [ ] Inventory database-stored URLs and approved publication content separately.
- [ ] Save test evidence and exact commits; document unresolved destinations.

## Mechanical source inventory

[All 681 scoped literal occurrences](docs/hard-coded-url-occurrences.tsv)
are recorded with file, current line number, initial classification, and URL
text. They span **166 files**. This file is a companion
to this register, so the full list is available rather than only selected rows.

Scope: tracked `.py`, `.html`, `.js`, `.ts`, `.vue`, `.go`, `.sh`, `.yaml`,
`.yml`, `.toml`, `.mjs`, and `.json` files under `ietf/` and `client/`, plus the local editor launcher/profile.
Fixture/migration/vendor/dependency directories, generated data, private runtime
files, documentation examples, environment variables, and database records are
excluded. Tests and comments remain in the inventory and are labeled where
identifiable. Classification is a scan hint, not proof of execution.

Regenerate the companion inventory with `python3 scripts/audit-hard-coded-urls.py`.

The regex captures URL-shaped source text, including some punctuation and
templates; it is not a URL parser or a complete runtime audit. Line numbers
reflect this working tree and will move with future edits. No credentials or
private editor state were read for this inventory.
