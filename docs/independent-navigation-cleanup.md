# Independent menu, footer, About, and release navigation

December 23, 2026 · Related TODO 122

**The main port-8000 header/footer now use local navigation and omit unconfigured
external service actions.** This is a bounded navigation change, not a claim
that every inherited integration or database reference has been removed.

## Behavior

- The footer links to the existing local Home and About pages. The inherited
  IETF/IRTF/IAB/LLC/IPMC/RFC Editor/IANA organization block and unrelated privacy
  destination are removed. No CSSG powers, routes, or group relationships changed.
- The site keeps its existing local name, `Organization Datatracker`. The generic
  fallback is `Datatracker`; it no longer inserts the inherited organization logo.
  The JavaScript-disabled message also uses neutral site language.
- Header, Other menu, user menu, footer, and search footer use shared settings for
  optional destinations. Unconfigured registration/status/support/privacy actions
  are omitted. The accepted **Mailing list coming soon** text remains plain text.
  No list, status service, support mailbox, or registration backend was created.
- The default support email is empty. A real explicitly configured support email
  can still be shown; there is no inherited tools-help address fallback.
- The About page describes this installation and displays its actual installed
  version/branch/hash. Source copyright/license notices remain intact; the old
  upstream product history remains available in Git history rather than being
  presented as this installation's organizational About page.
- The “Release notes” menu entry becomes **Version information** when no actual
  release-notes destination is configured. Existing `/release/`, `/release/stats/`,
  and `/release/<version>/` bookmarks now fall back to the existing local About
  page. They no longer silently redirect to upstream GitHub. An explicitly
  configured release-notes destination is used as provided; no tag URL is invented.
- The inherited IETF website-search button is removed. Local document search
  remains. Optional team mailing-list signup appears only when its real URL is set.
- Existing local BOF/group menu tools, hierarchy, roles, document identities,
  materials, and Grid Editor mapping are preserved.

## Configuration

All optional URLs default to the empty string in `ietf/settings.py` and are read
consistently by the relevant templates/redirect view. The current local profile
does not set any of them. No fake host is supplied as a default.

| Setting | Surfaces |
|---|---|
| `DATATRACKER_SITE_NAME` | Site name and local About title; existing local override preserved. |
| `DATATRACKER_REGISTRATION_URL` | Meetings menu. |
| `DATATRACKER_STATUS_URL` | Other menu and footer. |
| `DATATRACKER_MAILING_LIST_URL` | User menu and document-search footer. |
| `DATATRACKER_SUPPORT_URL` | Header, Other menu, and footer. |
| `BUG_REPORT_EMAIL` | Optional footer mailto link; default empty. |
| `DATATRACKER_PRIVACY_URL` | Optional footer policy link; no policy text is fabricated. |
| `DATATRACKER_RELEASE_NOTES_URL` | About, release redirect, and menu label. |

Internal navigation uses Django's existing root-relative named routes. Optional
destinations are trusted installation settings; no service provisioning, route
existence probing, or production URL validation framework was added. Before
enabling a real destination, verify it and its access model. Test-fixture URLs
are not examples of release configuration.

## Verification

**53 focused tests passed** with zero failures/errors in a unique disposable
database, removed afterward. Eleven navigation/release checks include anonymous,
signed-in, sidebar, and production-mode rendering; optional configured services;
explicit email; root-relative service URLs; old release bookmarks; and local
search. The existing 42 notes/editor/materials tests also passed, including the
fictional reviewed-snapshot-to-minutes revision round trip.

Actual Chrome checks passed on each origin, `127.0.0.1:8000` and `localhost:8000`:

- **29 anonymous checks**: four actual pages, local header/footer anchors, Home/
  About clicks, no inherited organization footer, omitted unconfigured services,
  local version redirects, and removal of the inherited website-search button.
- **24 signed-in checks**: existing JJ materials-manager account, local navigation,
  actual embedded Grid Editor with status `ready`, reload, anonymous denial,
  blocked old import POST, and unchanged published MCP 503 minutes hash.

The real minutes were not edited, frozen, or uploaded. The temporary verification
session and private cookie file were deleted. No roles or passwords changed.
The main local web process was reloaded; the editor helper, separate earlier
proof, Vesta, DNS, TLS, and production deployment were not changed.

Evidence: [regression result](evidence/independent-navigation/regression-results.json),
[anonymous numeric-loopback run](evidence/independent-navigation/loopback-anonymous.json),
[anonymous localhost run](evidence/independent-navigation/localhost-anonymous.json),
[signed-in numeric-loopback run](evidence/independent-navigation/loopback-signed.json),
[signed-in localhost run](evidence/independent-navigation/localhost-signed.json),
and [session cleanup](evidence/independent-navigation/session-cleanup.json).

The guarded [regression runner](evidence/independent-navigation/run_t122_navigation_cleanup.py)
uses the retained [isolated settings](evidence/independent-navigation/settings_t122_navigation.py)
and the same explicit environment guard as the earlier proof. Browser checkers
are retained alongside the results. The signed-in checker requires a temporary
authorized cookie under the ignored private directory; do not commit it or use
the checker without reviewing its existing Start collaboration branch.

## Remaining work

The [hard-coded URL register](../LIST%20OF%20HARD%20CODED%20URLS.md) remains the
inventory. Session chat still inherits an external Zulip destination. Other
service defaults, generated exports, role-dependent content, database-stored URLs,
and source presentation citations require separate treatment. Local navigation
labels and seeded data also remain distinct from this external-destination cleanup.
This proof is not whole-site certification and does not establish Vesta uptime.
