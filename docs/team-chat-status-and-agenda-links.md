# Visible team chat capability with no inherited service destination

December 23, 2026 · Related TODO 122

**Approved wording: “Team chat is not configured”.** The feature stays visible
as noninteractive text until an actual destination is configured. It does not
lead to an unrelated organization's chat or pretend to be an operational service.

## Implementation

- `CHAT_URL_PATTERN` and `CHAT_ARCHIVE_URL_PATTERN` now default to empty strings.
  Group/session helpers tolerate empty or absent configuration. A supplied
  pattern still supports `{chat_room_name}` and the existing custom session room.
  No team provider, room, account, or secret was invented or provisioned.
- The historical date-based IETF Jabber fallback was removed. Old conference
  dates do not select an external archive. Uploaded chat-log documents still take
  precedence, including the existing prefetched-material path. Their record IDs,
  storage, and existing download behavior were not rewritten.
- A shared template displays the approved message as a `span` with
  `aria-disabled="true"` and no href. It supports meeting-tool rows, regular and
  interim controls, compact menus, and proceedings fallback entries. Configured
  destinations remain ordinary working links.
- Active group About pages describe the feature even when their inherited group
  type has no default-chat flag. That case shows informational text without
  enabling a link or changing the database flag. Types already configured for
  chat can display their actual configured room/archive.
- The Vue agenda uses the same wording. Wide layouts show text; compact menus
  render a disabled informational entry without an anchor. Configured chat and
  archive links retain their labels, icons, and destinations.

## Additional interactive-agenda notes link found

Source inspection found a separate old Notepad URL in `client/shared/urls.json`,
used by the agenda list and details modal. That remaining external destination
has now been removed. The agenda API supplies the existing root-relative
`Session.notes_url()` as `links.notes`, and both controls use that value. Without
minutes there is no invented editor URL. Existing Grid Editor endpoints continue
to require login and enforce their own action permissions.

Only the public workspace identity is cached, not a user-specific handoff or
credential. The agenda cache version was bumped to invalidate old cached chat/
notes data. Future chat-setting changes may require refreshing the existing
agenda cache or waiting for its normal expiry. No schema migration or permission
grant was introduced.

## Verification

**66 focused tests passed** with zero failures/errors in a unique disposable
database that was removed. This includes the existing 53 navigation/editor/
materials tests, 12 new chat/status/agenda cases, and the updated existing
historical archive test. Cases cover:

- Empty live/archive settings, older meeting dates, configured rooms, custom
  session names, and archive-only configuration.
- Uploaded-log precedence in ordinary and prefetched paths.
- Visible noninteractive status in each shared control style, group types with
  default chat disabled, and past/future session pages.
- A disposable actual agenda-data generation with a minutes record: empty chat
  destinations, the correct local notes workspace, and anonymous login required.

`npm run build` succeeded for the actual Vue agenda. The build reports its
existing large-chunk advisory; it is a successful local asset build, not a
deployment or a dependency-security assessment. Generated assets remain ignored.

**25 actual Chrome checks passed on each local origin** (`127.0.0.1:8000` and
`localhost:8000`): CSWG About, NoMCON About, MCP 503 session, the existing full
meeting 990 agenda/API, approved wording, noninteractive text, wide/compact
agenda behavior, and absence of inherited chat/notes anchors in those views.
The real meeting 990 currently has no minutes, so its browser run does not claim
to click a Notepad button there. The correct agenda-to-minutes association was
verified in the disposable API test instead.

**24 existing signed-in navigation/editor browser checks passed** after the
build/reload on numeric loopback. The existing JJ materials-manager account
opened the real MCP 503 embedded editor, status `ready`, and reloaded it. The old
import POST remained blocked; published minutes retained SHA-256
`86a9020e0f54d21ac6d20fb1f391c82ec401247697a11549d89656d219fef21b`.
These are assistant-run checks, not a claim JJ personally reviewed or reproduced
the implementation. The temporary verification session and cookie were removed.

No real document, uploaded chat log, role, password, group feature flag, or
hierarchy record changed. The main local web process was reloaded. The editor
helper, Vesta, DNS/TLS, and production hosting were not changed.

## Evidence and reproduction

See [regressions](evidence/team-chat-status/regression-results.json),
[numeric-loopback chat browser run](evidence/team-chat-status/loopback-browser.json),
[localhost chat browser run](evidence/team-chat-status/localhost-browser.json),
[signed-in editor run](evidence/team-chat-status/signed-editor-browser.json),
[local build receipt](evidence/team-chat-status/build-result.json),
and [session cleanup](evidence/team-chat-status/session-cleanup.json).
The browser checkers and guarded disposable-database runner/settings are retained
in that folder. The signed-in checker requires a separately issued temporary
cookie file; no credential or cookie value is included in the evidence.

For source-only URL inventory regeneration, use
`python3 scripts/audit-hard-coded-urls.py`. Its scope now includes tracked client
source and URL-map JSON, because those are additional generators of browser links.
The [URL register](../LIST%20OF%20HARD%20CODED%20URLS.md) records current scope,
remaining destinations, and clearly fictional test-only addresses.

## Scope boundary

This does not claim whole-site removal of inherited service references. In
particular, video/audio defaults and other service integrations remain separate,
as do imported database URLs and historical source content. The client URL map
still contains inherited BOF-reference and Hackathon-wiki destinations; the BOF
tools themselves were preserved. Those specific reference links remain recorded
for review rather than being silently removed in a chat change.
