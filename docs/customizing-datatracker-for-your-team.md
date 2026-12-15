# Customizing Datatracker for your team

## The idea

You do not need to turn Datatracker into a different product for it to feel
like your team's workspace.

The useful approach is additive:

```text
standard Datatracker records and pages
        +
team identity, guidance, shortcuts, and small workflow helpers
        =
a familiar team workspace that still behaves like Datatracker
```

People should still be able to use the standard site to find groups, people,
meetings, agendas, minutes, drafts, reviews, and history. Team customization
should make the most useful paths easier to see, not remove the rest of the
system.

## What stays the same

Keep the ordinary Datatracker concepts as the shared source of truth:

- people and their established accounts;
- groups and group roles;
- meetings, sessions, agendas, minutes, slides, recordings, and materials;
- documents, versions, reviews, and status history;
- standard URLs, IDs, permissions, APIs, and audit trails.

This matters because a team does not have to invent separate copies of its
members, meetings, or documents. A team landing page can point to the existing
group, meeting, or session record that Datatracker already understands.

## What can feel different for a team

Here are examples of additions that make a shared Datatracker instance feel
team-specific without taking standard functionality away.

| Addition | What a team member sees | What remains unchanged |
| --- | --- | --- |
| Team home page | A short explanation, current work, useful links, and upcoming events | Existing front page and all standard pages remain available |
| Team name and visual identity | A small logo, color accent, and plain-language description | Datatracker navigation and page structure remain recognizable |
| Team dashboard | “Next meeting,” open actions, recent minutes, and active documents | The underlying meeting, document, and role records are the normal ones |
| Team onboarding page | How to join, where discussions happen, and what to do before a meeting | Accounts, group membership, and permissions still use Datatracker |
| Helpful terminology | Friendly explanatory labels near IETF terms | Canonical IETF terms and data fields stay intact |
| Curated links | Shortcuts to the team's group, calendar, materials, and external tools | No standard menus or routes have to disappear |
| Small workflow helpers | A guided “prepare minutes” or “prepare meeting” page | The actual agenda, material, and minutes actions remain Datatracker actions |

For example, a Community Systems Working Group page might lead with:

> **Community Systems Working Group** — shared work, upcoming meetings, and
> the documents that need attention.

It could then show an upcoming session, a link to the live agenda, the latest
reviewed minutes, current documents, and a simple “new participant?” panel.
Nothing in that page replaces the ordinary group or meeting records; it makes
them easier to enter.

## A gentle customization ladder

Start at the smallest level that solves the team's problem.

### Level 1 — Content and links

Use the existing group and meeting records, but add a team-facing introduction
page with links to them.

Good first additions:

- a purpose statement in plain language;
- a contact and participation guide;
- links to the current meeting, agenda, materials, and minutes;
- links to external chat, source repositories, issue trackers, or calendars;
- a short glossary explaining team-specific terms.

This is the fastest way to make the system feel approachable. It also creates
almost no upgrade burden.

### Level 2 — A team home page and dashboard

Add one new page, for example `/team/cswg/`, rather than changing every
Datatracker page.

The page can read existing Datatracker records and present a friendly summary:

```text
CSWG Home

  Next: Thursday planning call
  [Agenda] [Join details] [Materials]

  Current work
  - Draft minutes awaiting review
  - Two documents need discussion

  Start here
  - How to participate
  - Team calendar
  - Group directory
```

The standard `/group/...`, `/meeting/...`, and `/doc/...` links still work.
The dashboard is an additional front door, not a replacement navigation tree.

### Level 3 — Light visual identity

Apply a restrained theme:

- a team logo in the header or team landing page;
- one accent color for team pages;
- a compact team identity block in a side panel or page heading;
- a footer link back to the standard Datatracker home.

Keep the familiar layout, typography, and controls. A user who knows
Datatracker should still know where to find a group, meeting, document, or
profile.

The repository's existing UI guidance favors Bootstrap components and avoids
inline CSS. Shared CSS belongs in `ietf/static/css/ietf.css` or a new static
CSS file; changed assets require `npm run legacy:build`.

### Level 4 — Team workflow helpers

Add pages that explain or guide work without bypassing Datatracker's rules.

Examples:

- a meeting-preparation checklist that links to the real agenda and materials
  pages;
- a minutes-review page that links to the live Grid Editor document and the
  selected reviewed snapshot;
- a document triage page that groups existing documents by team-defined
  attention labels;
- a “what changed since last meeting?” page based on normal Datatracker
  history and document records.

These pages should send users into the existing permission-checked actions.
They should not create private copies of meeting, document, or identity data.

### Level 5 — Small, separate local apps

If the team needs durable data that is not an IETF Datatracker concept, add a
small local Django app instead of bending core models.

Examples of appropriate local data:

- a team dashboard configuration;
- team-curated resources and onboarding content;
- a mapping from a team-friendly page to an existing group or meeting;
- optional integrations with a team issue tracker or collaborative editor.

Use foreign keys or stable references to existing Datatracker records. Avoid
copying people, groups, meetings, sessions, or documents into parallel tables.

## A practical team experience

A team member's path could look like this:

```text
Team home
  -> upcoming meeting card
  -> standard Datatracker agenda and materials
  -> live collaborative minutes, after Datatracker authorization
  -> reviewed snapshot attached to the existing session minutes record
  -> standard meeting history and archive
```

At every step, the person can also use the normal Datatracker navigation. The
custom layer offers context and shortcuts; it does not create a dead end.

## Existing extension points in this checkout

This repository already has a few useful foundations for restrained team
customization.

| Extension point | How it helps | Caution |
| --- | --- | --- |
| `ietf/settings_local.py` | Holds site-specific, sensitive, and deployment-specific overrides outside committed source | Do not commit secrets or assume a local setting is portable to production |
| `ietf/templates/` | Contains Django templates such as `base.html`, `logo.html`, and group templates | Template overrides require careful upgrade review when upstream templates change |
| `ietf/static/` | Holds shared CSS and JavaScript assets | Follow the build process and keep changes small and reusable |
| Group features and group workflow | Datatracker can expose group-specific features, roles, and workflow options | These are governance/workflow choices, not merely cosmetic settings |
| A new local Django app | Lets the team add a dashboard or integration without rewriting core apps | Keep data additive and link it to existing records |

Datatracker imports `ietf.settings_local` near the end of its main settings
file specifically for site-specific configuration. That is the right place for
deployment values and enabling a local extension; it is not the right place to
rewrite core behavior wholesale.

## Suggested first release

For a first team-facing version, build only these pieces:

1. Create or identify the real Datatracker group for the team.
2. Add a team home page with a purpose statement and four to six useful links.
3. Show the next meeting/session and links to its normal agenda and materials.
4. Add an onboarding section for new participants.
5. Add one visual identity element, such as a logo or accent color.
6. Add a clear “View full Datatracker record” link wherever a summary appears.

That is enough for people to imagine the system as *their* workspace while
keeping the full Datatracker available behind every summary.

## Design rules

Use these rules to keep the customization welcoming and maintainable:

- **Add; do not subtract.** Add pages, panels, links, labels, and helpers.
  Do not hide standard records or make the canonical route inaccessible.
- **Link to truth.** A dashboard card should point to the actual meeting,
  session, document, or person record instead of duplicating it.
- **Keep standard permissions.** A friendly team page may explain an action,
  but Datatracker should still decide whether the user may perform it.
- **Use canonical names in data.** Team-friendly language belongs in display
  text; stable Datatracker identifiers remain the integration keys.
- **Make additions reversible.** A team dashboard or theme should be removable
  without damaging the records it links to.
- **Show provenance.** If an external system supplies a status, link, or
  summary, make clear where it came from and when it was refreshed.
- **Avoid a fork-shaped trap.** Prefer one local app or a few focused template
  changes over widespread edits to upstream templates and business logic.

## Questions for a team design session

These questions help a team envision its version without committing to a large
build:

1. What should a new participant understand in the first 30 seconds?
2. What are the three actions people take most often before a meeting?
3. Which existing Datatracker records already answer those needs?
4. What information is team-specific context rather than a new system of
   record?
5. Which links should always lead back to a canonical Datatracker page?
6. Which changes must be visible only to authorized roles?
7. What can start as a static explanation or curated link before it becomes an
   automated integration?

## What not to do first

Avoid these early moves:

- renaming or replacing core database models;
- creating a second account or group directory;
- cloning meetings or documents into a team-only database;
- removing standard navigation because it looks complicated;
- copying third-party data without a source link or refresh plan;
- putting team credentials in source code or browser JavaScript;
- making broad template edits before the team has tried a simple landing page.

## A safe implementation sequence

```text
1. Prototype the team home as content and links.
2. Let a few team members use it alongside ordinary Datatracker pages.
3. Note repeated needs and friction points.
4. Add one focused helper or local app feature.
5. Test it against standard roles, meetings, documents, and upgrades.
6. Keep the standard route visible and repeat only where evidence supports it.
```

The goal is not to disguise Datatracker. It is to make a familiar, trustworthy
Datatracker feel immediately relevant to the people doing the work.
