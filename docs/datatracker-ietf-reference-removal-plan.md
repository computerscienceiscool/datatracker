# Independent Datatracker: IETF reference and link change plan

December 23, 2026 · Related personal TODO 122

**Status: JJ approved the slide-search, session slide/minutes title, and direct
PDF-download behavior. That bounded navigation change is implemented:** seven
regression tests and 31 actual local browser checks passed. The approved
notepad navigation and main-instance editor activation are now implemented
and tested as recorded in the linked local setup guide. The approved navigation
batch is now implemented: [menu/footer/About/release proof](independent-navigation-cleanup.md).
Other integrations, content, and remaining labels still require separate work.

[Implementation, proof, and reproduction steps](local-material-navigation-proof.md).
The actual Vesta pass-through refused connections during this verification;
localhost clicks and two simulated hostnames were tested. No new service,
mailing list, account, permission, database record, or URL pattern was created
or changed. Only the verified local web process was reloaded for templates.

## Goal recorded from JJ

The finished site is this team's independent Datatracker, not a doorway to the
IETF installation. Its records are hosted in this installation. The intended
finished site will have **no inherited IETF references**. Remove or replace
inherited navigation, branding, support destinations, and service integrations
as described below. Do not preserve an IETF button merely because it works on
the IETF website.

Actual replacement organization names, final public hostname, service URLs,
and policy text are undecided unless explicitly recorded. Use the agreed site
placeholder where appropriate; do not invent an organization or service.
JJ asked to discuss the changes before changing links and subsequently approved
the four navigation behaviors recorded below. All other changes await discussion.

The earlier suggestion that inherited IETF search buttons might remain useful
is superseded by this goal. Whether historical, user-authored material about
IETF remains visible needs separate treatment; see the content boundary below.

## Approved navigation subset and current result

JJ approved these behaviors explicitly:

| Item | Implemented behavior | Verification |
|---|---|---|
| Slide search result | Root-relative existing document-record page; summary and download remain available. | Both actual MCP 503 searches clicked in isolated Chrome; focused slide, draft, and RFC search tests passed. |
| Session slide title | Same root-relative document-record page. | Both actual deck-title links clicked; filenames/hashes unchanged. |
| Session minutes title | Root-relative minutes-record page, with its available formats. | Actual title clicked; Markdown opened with unchanged hash. Other artifact types retain their current title-link behavior. |
| Explicit Download as PDF | Existing direct local file route and download behavior preserved. | Both actual Chrome downloads succeeded; seven regression tests include the three existing download-URL checks. |

The original four-item navigation change did not remove inherited IETF search
buttons, footer, service, or support entries. The later approved mailing-list
placeholder replaces only the mail-archive search button as recorded below. The source-location table below records the audited
**before-change** destinations; the four approved rows above and linked proof
record the implemented result. Source line numbers are baseline references.

## Approved notepad navigation — main instance active and verified

JJ approved connecting “Notepad for note-takers” to the existing collaborative
workspace with its access checks preserved. Both session notepad locations now
use a shared permission-checked local route for the existing minutes record.
Sixteen focused tests and seven actual anonymous main-instance browser checks
passed. Missing minutes/configuration do not produce a false editor link or
create records by GET. [Implementation and proof](collaborative-notes-navigation.md).

JJ selected the existing group materials managers for initial main-site editor
access. The main port-8000 instance now uses that explicit local profile and
the editor helper on port 3000. Twenty-six regression tests and 13 real browser
checks on each of the two local origins passed. No account roles/passwords
changed; the earlier port-18443 proof and its source copy were not modified.
[Current setup and activation proof](main-local-editor-setup.md).
The old external notes importer and remaining notes shortcuts are now retired
or routed locally: [notes-workflow implementation and proof](local-grid-editor-notes-workflow.md)
records 42 passing focused tests and 22 signed-in browser checks per local
origin. Other inherited services and remote-editor pass-through remain separate.

## Team chat and remaining interactive-agenda notes link — implemented

JJ approved visible **“Team chat is not configured”** text. Empty chat settings
now retain this informational feature across group/session/proceedings and Vue
agenda controls without inherited service links. Uploaded logs and explicitly
configured destinations remain supported. No group feature flags were changed.
The Vue list/modal's separate old notes URL was also replaced with the API's
local workspace identity, retaining the existing editor authorization endpoint.
[Implementation, build, and browser evidence](team-chat-status-and-agenda-links.md).
This does not complete video/audio, other integrations, or database URL cleanup.

## Media-service review — documented, not implemented

The [video/audio/recording review](media-destination-review.md) records actual
local settings/session conditions and the next proposed capability-preserving
batch. Inherited Meetecho stream/player defaults remain in application settings;
the review itself did not disable them or alter attached recordings.

## Mailing-list signup — placeholder approved; provider undecided

JJ confirmed the team has no mailing list yet; it has been discussed. Signup
is different from searching a message archive. No subscription destination or
provider has been selected, and no list/account/form was created.

JJ accepted the informational placeholder. The search page now displays
**Mailing list coming soon** as plain text in place of the inherited IETF
mail-archive search button. It has no signup action or email collection.
Source: `ietf/templates/doc/search/search_form.html`. The separate IETF
website-search button and other navigation entries are unchanged in this step.
Seven isolated local Chrome checks passed: visible plain text, no interactive
signup control or email field, inherited archive button absent, and local search
still available. [Exact result](evidence/local-material-navigation/mailing-placeholder-browser-result.json)
and [repeatable checker](evidence/local-material-navigation/check-mailing-placeholder.cjs).
The verified local web process was reloaded to display the template; no
container, settings, database, or Vesta change was made for this step.

| Option | What a visitor gets | Work required and current limit |
|---|---|---|
| Accurate placeholder | “Mailing list coming soon.” No email collection or subscription claim. | Implemented as informational text in the search-page footer after JJ accepted it; a real mailing-list service remains unselected. |
| Groups.io | Hosted email discussion list, with its own join/subscription workflow. | Create a team-owned group and select access/moderation settings, then link to its real join page. The provider currently lists a free core email-group plan for up to 100 members; a paid plan is needed beyond the free-plan limits. No group has been created. |
| Google Groups | Hosted group email and conversations with configurable joining, posting, and viewing permissions. | Create a team-owned group, choose membership/history/moderation settings, and link its actual join page. Workspace settings may constrain external membership. No group has been created. |

Provider sources checked for this discussion:
[Groups.io plans](https://groups.io/static/pricing) and
[Google Groups setup/settings](https://support.google.com/groups/answer/2464926).
Pricing/limits are observations at preparation time, not a commitment about
future plans. These providers are options, not a team selection.

After selection, add a clearly labeled **Join our mailing list** link to the
real subscription workflow. A provider-operated subscription link is expected
to be absolute. A local informational landing page can be root-relative.
Do not label an archive-search link as signup or display a successful
subscription without an actual confirmed backend operation. Keep the provider
choice configurable if that integration is implemented. Do not post visitor
email addresses into public Datatracker documents.

## Evidence and source locations

Application repository: `/home/jj/lab/cswg/datatracker`.
Inspected Git HEAD: `41ca760dda951b4426009514671e353d6bce62b6`.
Local settings were inspected separately; the HEAD alone does not reproduce
local configuration or database content. Line numbers below describe this
checkout and may move after edits. Paths in the tables are relative to that
application repository.

The [eight-page rendered-link audit](evidence/ietf-link-review/rendered-link-audit.json)
records actual anchor destinations on home, CSWG About, MCP 503 session,
minutes, both slide records, and both slide searches. Source inspection extends
that evidence to the conditional/support/default paths explicitly identified
below. This is not a completed whole-site audit. External links were not opened.

## Existing links, their storage, and how to change them

“Template literal” means a URL is written directly into an HTML template.
“Generated” means code builds the URL from settings or record values. These
are not interchangeable with a URL stored directly in a database field.

| Existing link | Current destination | Where and how it is stored/generated | Suggested behavior and implementation change |
|---|---|---|---|
| Search button: Search page for www.ietf.org website | `https://www.ietf.org/search` | **Template literal:** `ietf/templates/doc/search/search_form.html:181`. | Remove the inherited external-search button. Keep the existing local document-search form, which uses Django's named search route. Do not replace it with an unimplemented local website-search route. |
| Search button: Search page for IETF mail list archives | `https://mailarchive.ietf.org/arch/` | **Template literal:** `ietf/templates/doc/search/search_form.html:182`. | Replaced, after JJ accepted the placeholder, with plain “Mailing list coming soon” text. No email collection or signup action exists. Add a real signup link only after selecting a provider; archive search remains a separate feature. |
| Slide search result, both MCP 503 decks | `https://www.ietf.org/proceedings/mcp-503-cswg-workshop-status/slides/...-00.pdf` | **Generated in code:** `ietf/templates/doc/search/search_result_row.html:51` calls `doc.get_absolute_url`; the slide branch in `ietf/doc/models.py:1126–1134` uses `settings.IETF_HOST_URL`. Default host is in `ietf/settings.py:194`. | Approved and implemented: open the existing local document page with title, summary, revisions, and PDF download through the root-relative `ietf.doc.views_doc.document_main` named route. The shared `Document.get_absolute_url` method and explicit PDF download behavior were preserved. |
| Session's slide-title links | Absolute `http://vesta.d4.t7a.org:3050/meeting/.../materials/...` | **Generated:** `ietf/templates/meeting/session_details_panel.html:184` calls `pres.document.get_href`. `Document._get_ref` in `ietf/doc/models.py:273–348` formats `MEETING_DOC_HREFS` and prefixes root-relative paths with `IDTRACKER_BASE_URL`. The inspected `ietf/settings_local.py:183` sets Vesta. | Approved and implemented: titles open the existing local document record through its named root-relative route. Existing URL identities, revision behavior, and explicit file downloads are preserved. |
| Session's minutes-title link | Absolute Vesta material URL | **Generated:** same reference builder/settings; title anchor is `ietf/templates/meeting/session_details_panel.html:71`. | Approved and implemented: the minutes title opens the existing root-relative document record. Its Markdown-version link and approved/live-editor distinction are preserved. |
| Notepad for note-takers | `https://notes.ietf.org/notes-ietf-mcp-503-cswg-workshop-status-cswg` | **Generated:** `Session.notes_url()` in `ietf/meeting/models.py:1504–1505` combines `IETF_NOTES_URL` with `notes_id()`. Default setting is `ietf/settings.py:199`. The identifier generator at `ietf/meeting/models.py:1499–1501` also contains `notes-ietf-`. Session template uses `session.notes_url` at lines 254 and 334. | Approved and wired through `ietf/templates/meeting/collaborative_notes_link.html`, reusing `Session.minutes()` and `can_use_minutes_workspace`. Main local editor access is enabled through the selected material-manager profile and verified on port 8000. The existing collaborative-minutes named route is `ietf.meeting.grid_editor_views.collaborative_minutes`, already used at `session_details_panel.html:75`; it takes a minutes ID and is permission-gated. Sessions without minutes show a setup status to material managers; this link creates no record automatically. Changing only the host does not integrate an editor or remove the inherited identifier prefix. |
| Retired external notes import (historical label: Import minutes from notes.ietf.org) | Existing local URL now redirects to Grid Editor; no external fetch | `ietf/meeting/views.py`: `import_session_minutes`; former buttons removed from `session_details_panel.html`. | Implemented and verified: GET requires existing manager/editor access and redirects locally; old POST returns 405. No import/revision write remains in this handler. Use reviewed Grid Editor Markdown with the existing Upload revision workflow. See the linked notes-workflow proof. |
| Group/session chat — historical external default | `https://zulip.ietf.org/#narrow/stream/cswg` before this change | `CHAT_URL_PATTERN` and archive settings; group/session URL helpers and shared template/Vue controls. | Implemented: defaults empty; visible “Team chat is not configured” status. Explicit real patterns remain supported, and uploaded logs take precedence. No fake URL or chat provider was created. |
| Registration | `https://www.ietf.org/how/meetings/register/` | **Template literal:** `ietf/templates/base/menu.html:301`. | Point to actual conference registration if needed. Otherwise omit this entry until configured. Local weekly meetings and NoMCON conferences may need different behavior; do not invent a registration system. |
| System status in Other menu and footer | `https://status.ietf.org` | **Template literals in two places:** `ietf/templates/base/menu.html:492` and `ietf/templates/base.html:153`. | Use the team's actual status destination if available; otherwise omit the entry. Keep both menu and footer consistent. IETF status cannot describe this installation. |
| User menu: IETF Lists | `https://mailman3.ietf.org/mailman3/lists/` | **Template literal:** `ietf/templates/base/menu_user.html:118–119`. | Link to team mailing lists if they exist; otherwise omit the inherited entry. Review adjacent IRTF-list entries as part of the same inherited menu. |
| Footer: IETF | `https://www.ietf.org/` | **Template literal and label:** `ietf/templates/base.html:130`. | Replace with the agreed organization/site identity and real home destination. Use a named root-relative route for the site's own home; an intentionally separate organization website may need an absolute URL. |
| Footer: IESG | `https://www.ietf.org/iesg/` | **Template literal and label:** `ietf/templates/base.html:131`. | Consider a link labeled CSSG to the actual local steering-group page. Confirm its intended page and visibility before wiring it. This is a navigation change; it does not implement or grant IESG-specific powers. |
| Footer: IETF LLC | `https://www.ietf.org/llc/` | **Template literal and label:** `ietf/templates/base.html:134`. | Omit unless a corresponding organizational-information destination is chosen. Do not rename this to a nonexistent entity. |
| Footer: Privacy Statement | `https://www.ietf.org/privacy-statement/` | **Template literal:** `ietf/templates/base.html:138`. | Use a privacy statement applicable to this installation when provided. Do not keep presenting IETF's statement as this site's statement or fabricate policy text. |
| Report a bug: GitHub, including top navigation/footer | IETF Datatracker's GitHub issue creation | **Repeated template literals:** `ietf/templates/base.html:61,157` and `ietf/templates/base/menu.html:502`, all using `https://github.com/ietf-tools/datatracker/issues/new/choose`. | Direct user-facing bug reports to the team's selected issue tracker/support workflow. If using the fork's GitHub Issues, verify Issues is enabled and choose an existing endpoint; do not assume upstream's issue template path exists on the fork. Upstream escalation can be handled separately from the site's user-facing support. |
| Report a bug: Email | Default `tools-help@ietf.org` | **Setting:** `BUG_REPORT_EMAIL` at `ietf/settings.py:69`; `ietf/context_processors.py:28` exposes `bugreport_email`; `ietf/templates/base.html:158–160` renders the conditional mailto link. | Configure a real team support address or suppress the email option when unconfigured. Do not substitute a guessed address. |
| Footer: About IETF Datatracker | Local `/release/about` | **Local path plus IETF label:** `ietf/templates/base.html:141`. **About content:** `ietf/templates/release/about.html`, including heading at line 7 and IETF homepage at line 13. | Use the intended site About label/content. Replacing the footer label alone leaves the local About page describing IETF and linking to it. Review its full body before considering this complete. |
| Production version link | `https://github.com/ietf-tools/datatracker/releases/tag/<version>` | **Conditional template literal:** `ietf/templates/base.html:144`; displayed when the template's server-mode condition is production. | Keep accurate software/version provenance while choosing an appropriate user-facing version/support presentation. Do not claim an upstream release tag is a release of this fork. This conditional destination was source-inspected, not observed in the development-page audit. |

## Additional inherited references that the finished-site review must cover

These are required follow-up checks under the zero-inherited-IETF-reference
goal, not claims that a complete audit has already been performed.

| Surface | Verified source or storage | Work needed |
|---|---|---|
| Other inherited footer organizations | `ietf/templates/base.html:132–137` contains IAB (`www.iab.org`), IRTF (`www.irtf.org`), IPMC (`www.ietf-ipm.org`), RFC Editor (`www.rfc-editor.org`), and IANA (`www.iana.org`). | Review/remove/replace the inherited footer organization block as a unit. Searching only for the literal domain `ietf.org` will miss these references. |
| Site name, logo, JavaScript-disabled message, About text | `ietf/templates/base.html:46,110,141` and `ietf/templates/release/about.html`; some current branding is already conditional/customized. | Verify the actual configured branch and rendered pages. Replace remaining visible IETF identity with agreed site identity/placeholders; inspect page titles, favicons, and accessible text as well. Do not assume every source occurrence is currently visible. |
| IETF words on local navigation routes | Examples in `ietf/templates/base/menu.html`: “Past IETF meetings” at line 370 and IESG/local workflow entries elsewhere in the file. `menu_user.html` also has role-dependent IETF labels. | Audit labels even when the href is already local. Review signed-in roles without automatically discarding useful BOF or other group mechanisms. Do not map IESG-specific functions onto CSSG solely by relabeling. |
| Old chat archive fallback | `Session.chat_archive_url()` in `ietf/meeting/models.py` contains a `https://www.ietf.org/jabber/logs/...` fallback for older meeting dates. | Adapt or disable the inherited fallback deliberately; test an older meeting as well as MCP 503. Current chat URL changes alone do not remove this path. |
| Notes identifiers and import/export labels | `Session.notes_id()` generates `notes-ietf-...`; import actions and downstream consumers use that ID. | Choose the identifier scheme and preserve any existing mappings that need to survive. Audit consumers before changing identifiers. A host-only change leaves the IETF prefix. |
| Material URL configurations and old proceedings | `ietf/settings.py:1046–1077`: local, CDN, and legacy reference dictionaries; CDN defaults contain `www.ietf.org/proceedings/...`. | Use local material-serving routes for the team's records; verify revisioned, versionless, and old-format cases. Changing one dictionary or `IETF_HOST_URL` does not cover every path. Preserve deliberately external documents through explicit handling. |
| Base URL and inherited archive/audio defaults | `ietf/settings.py:194–199,656` defines IETF host/archive/audio/notes/Datatracker defaults. The inspected local base override is Vesta. | Audit each setting's callers and effective value; override supported configuration or adapt code as needed. Use an explicit team base address where an absolute URL is required, not a blanket empty host. |
| Database-stored links | `Document.external_url` at `ietf/doc/models.py:155` can take priority in `_get_ref` at lines 289–291. `Group.list_email` and `Group.list_archive` are defined at `ietf/group/models.py:38,40`. | Inventory actual configured records separately. Fixing templates/defaults does not rewrite database fields. No counts or values in these fields were audited for this plan. Preserve evidence and review affected records before any migration. |
| Seeded development content | Existing earlier investigation established that the laptop instance contains production-derived IETF development data. | Keep that separate from team-created records when planning the intended clean instance. Do not delete or rewrite the current database as part of a navigation change. A clean dataset and link configuration are distinct requirements. |
| Emails, generated documents, and frontend assets | Not covered by the eight-page anchor audit. The inspected local static settings already use `STATIC_IETF_ORG='/_static'` and `STATIC_IETF_ORG_INTERNAL='http://static'`. | Inspect email templates, generated PDFs/exports, metadata, CSS/image references, JavaScript-generated links, and outgoing service requests. A setting/module name containing IETF does not by itself prove an external request or visible reference. |

## Relative-link approach

For browser navigation to an existing page in this installation, generate a
**root-relative URL** through Django's named routes. For example, the current
canonical document path for one deck is:

```text
/doc/slides-mcp-503-cswg-workshop-status-sessa-datatracker/
```

This keeps the visitor's current scheme, host, and port: localhost, Vesta
pass-through, or a future hostname. These checked examples assume the app is
mounted at `/`. Do not make an external IETF URL relative merely by deleting
its hostname: the remaining `/proceedings/...` path has not been established
as the right local material route.

Use absolute team URLs where the origin is genuinely needed, such as links
in emails or standalone exports, and for intentionally separate team services.
Do not set every absolute-URL setting to an empty string or globally rewrite
all IETF hostnames. That would not fix the target paths, service APIs, labels,
database fields, or historical identifiers.

Where an existing template uses the correct named route, preserve that route.
For optional organization/service destinations currently written as literals,
consider a small shared configurable navigation context so menu/footer entries
use one source and can be omitted when unconfigured. This is a **new proposed
implementation**, not a feature claimed to exist already. New setting names
and the final schema have not been chosen.

## Content and provenance boundary to settle before the final audit

JJ's goal is no IETF references in the finished site. Existing team materials
include the actual titles **IETF 127** and **IETF Datatracker**, and historical
content may explicitly discuss IETF. The navigation changes above cannot make
those references disappear. Identify which historical/demo material belongs in
the finished site's public dataset and how it should be handled; do not quietly
rewrite presentation titles, citations, approved minutes, or source artifacts.
Earlier advice to automatically keep such links is not an adopted exception
to JJ's new finished-site requirement.

Source module names, template namespaces, copyright/license notices, and
upstream development history are different from user-facing site identity.
Changing user-facing links does not require renaming the Python `ietf` package.
This plan does not authorize altering provenance/notices or falsely attributing
upstream authorship. Record any separate provenance/content decision explicitly.

## Current menu/footer review

The [hard-coded URL register](../LIST%20OF%20HARD%20CODED%20URLS.md) now records
the recommended next navigation batch and a four-page anonymous local check.
That earlier review found 22 unique inherited destinations across menus/footer
and page-specific content. The subsequent approved navigation cleanup is now
implemented and verified in the linked proof: local footer/About/version routes
and optional services omitted while unconfigured. The subsequent chat batch is also implemented with visible setup status; other integrations remain open.
BOF tools and the group hierarchy are preserved.

## Proposed implementation sequence after discussion

1. Record intended site home, About, CSSG, support, privacy, registration,
   notes/editor, chat, archive, and status destinations. Leave unknowns explicit.
2. Make a focused search-result change using the existing canonical route;
   retain document identity and existing PDF/revision URLs.
3. Make internal slide/minutes title navigation origin-relative, using the
   chosen record-versus-file behavior. Review URL-builder callers so browser
   navigation is not fixed by breaking emails or exports.
4. Adapt notes/editor, import, and chat integrations with their real permissions
   and record mappings. Reuse the existing collaborative editor where selected.
   Do not create new services or expose an editor merely to satisfy a link.
5. Replace/remove inherited menu/footer/search/support entries and About/branding
   text consistently. Do not activate IESG-specific behaviors for CSSG by default.
6. Inventory other templates/settings/frontend requests and actual database
   links; handle the chosen team dataset and historical-content decisions.
7. Save focused commits and a reproduction checklist/patch inventory for the
   fork. Update TODO 168's recreation documentation when those changes exist.
   This task is development/documentation, not a production deployment.

## Verification required before claiming completion

- [x] The four approved navigation behaviors above are implemented and verified
  within the linked proof scope. The remaining table entries and service choices
  stay pending; documenting them does not complete their implementation.
- [ ] Inspect anonymous and appropriate signed-in pages, including role-specific
  navigation. Distinguish link visibility from endpoint access permissions.
- [ ] Click both real slide search results and reach the chosen local destination;
  verify title, summary, revision history, PDF bytes, and prior revision links.
- [ ] Verify notes, import, chat, and related session links use the intended team
  workflows and retain permission checks; include meetings without minutes.
- [ ] Test local browser navigation on localhost and laptop pass-through when
  available. Do not treat a localhost check as fresh proof Vesta is up.
- [ ] Check draft/RFC search behavior after scoped slide changes; inspect older
  meeting/chat/proceedings paths and conditional production-mode links.
- [ ] Check page text, hrefs, mailto links, resource requests, redirects, and
  frontend-generated links for inherited IETF references and destinations.
- [ ] Check emails, exports, configured services, and the selected dataset using
  the final content scope. A successful anchor scan alone is insufficient.
- [ ] Preserve required source provenance and existing record identities; report
  remaining exceptions/unknowns rather than claiming zero references prematurely.

No production restart, DNS work, deployment, or data migration was performed.
The original inspection was read-only; the subsequently approved bounded
navigation implementation and its local web-process reload are recorded above.

Next: discuss the remaining notes/editor, chat, branding, and support
replacements. Choose a real mailing-list provider when the team is ready.
