# Community Systems Datatracker — current discussion proposal

**Status:** demonstration proposal; adoption requires team consensus and buy-in.
Updated December 18, 2026 from Steve's supplied hierarchy, the December 18 1:1
notes, and JJ's clarification that CSSG belongs under CSWG.

Demo: [Organization Datatracker](http://vesta.d4.t7a.org:3050/).
The site name is a placeholder, not an adopted organization name.

## Proposed hierarchy represented in the demo

```text
Organization Datatracker
├── CSWG — Community Systems Working Group (area)
│   ├── CSSG — Community Systems Steering Group
│   │          Demo type: Team; final type and authority undecided
│   └── PromiseGrid — working group
├── MCP — Maker Community Practices (area)
│   └── MCP Editors Team
├── DevOps — area
│   ├── GridOps — working group
│   ├── GridDev — working group
│   └── Legacy — working group
├── Communities — area; name provisional
│   ├── Grid Integration — working group
│   ├── Organizational Governance — working group
│   ├── Manufacturers — working group
│   ├── Makerspaces and Hackerspaces — working group (spaces)
│   ├── Enterprises — working group
│   ├── Libraries — working group
│   └── Biology — working group
├── CSRG — Community Systems Research Group
└── Nation of Makers — existing public records
    └── Nation of Makers Convention (NoMCON)
```

Nation of Makers and NoMCON remain available as existing public records and
conference history. The IETF-derived demonstration dataset remains present.
NoMCON is a child of Nation of Makers in the database and the homepage display.

The older arrangement of Community Systems → CSWG/PromiseGrid was the starting
point for discussion. The current proposal supersedes that arrangement in the
demo. The former Community Systems area remains as a concluded historical
record, with a link to the current CSWG overview.

## What remains open

- CSSG's final Datatracker type, duties, authority, and future meeting ownership.
- MCP Editors Team duties, numbering procedure, and approval authority.
- The Communities area name and detailed charters for the future groups.
- CSRG's detailed scope. Steve did not establish a research/development division.
- Final site name and any production migration or adoption decisions.

Historical CSWG meetings retain their existing group ID and records. They have
not been reassigned to CSSG. The CSWG overview links to them. Existing MCP 503
minutes and its two presentations remain available, as do NoMCON conferences.

## Five capabilities agreed for investigation

1. Share an authoritative MCP or presentation across relevant groups.
2. Move, split, merge, and retire groups while preserving records and links.
3. Let groups manage their own meetings and work.
4. Make areas, WGs, teams, and research groups discoverable.
5. Let people hold different roles in several groups.

These are desired capabilities to test, not a claim that they all work already.
Tentative examples can encourage questions, corrections, and communication.
The team decides what to adopt through discussion, consensus, and buy-in.

## Local implementation

- Proposed records use state `proposed` and display a discussion notice.
- Homepage roots are selected with `DATATRACKER_DEMO_ROOTS`; the child links
  are generated from actual parent relationships in the database.
- Branding uses `DATATRACKER_SITE_NAME`; existing archive links use
  `DATATRACKER_DEMO_ARCHIVES`. The original homepage is the fallback.
- Area and research-group `GroupFeatures.need_parent` settings are false in
  this demo, allowing the proposed roots without inventing an IETF/IRTF parent.
- Proposed records appear in menu data and the Areas, Teams, Research Groups,
  and WG lists. A team can appear under its area in the menu.
- Historical type-prefixed URLs resolve only when group history records the
  previous type. CSWG's original group ID and acronym were retained.
- This does not reproduce IESG-specific decisions, appeals, ballot, or statement
  features for CSSG. Upstream menu special cases still exist.

The demo database update script is `scripts/update-demo-hierarchy.py`. It changes
demo records and local group-type parent requirements; it is not a production
migration procedure. It prints before/after records and runs atomically.

December 18 validation: Django configuration check passed. Live HTTP verification covered
the local server and Vesta, including hierarchy pages, menus, list pages, the
retained CSWG meeting list, MCP 503 document pages, and NoMCON pages. Publication,
cross-group sharing, role boundaries, and group lifecycle operations still need
their separate capability tests.

## Confidential information

Keep private meetings, personal check-ins, and confidential company material
out of this public demo. Any later restricted workflow needs its own verified
access-control design and team decision.


## December 21 review checkpoint

JJ approved the current **By area/parent** menu layout. It contains Communities,
CSWG, DevOps, MCP, Nation of Makers and CSRG. This approves the visible menu,
not team adoption of proposed group charters or governance responsibilities.
Existing relationships are preserved: CSSG and PromiseGrid under CSWG,
Manufacturers under Communities, and NoMCON under Nation of Makers.

**Preserve the built-in navigation.** JJ reports that Steve likes the BOF
features and explicitly asked not to remove too much. Keep BOFs, BOF Requests,
Chartering groups, the Other group-type shortcuts, Concluded groups and Non-WG
lists. A walkthrough of BOF behavior is deferred to a later session; deferring
that review is not permission to remove those features.

Manufacturing-related work remains represented by the existing proposed
Manufacturers group. No rename, additional manufacturing group or reparenting
has been adopted.

MCP 503 has reviewed public minutes and two separate slide documents. JJ
approved both summary wordings; the mapper saved them as slide abstracts.
Actual anonymous Vesta browser tests followed the minutes/Markdown links and
downloaded both correct PDFs. Download buttons use the current site origin
when materials are served locally. Speaker notes and private check-ins are
not part of that public-artifact workflow.

Workslides generates presentation artifacts and metadata. The separate dtmap
project maps and submits those artifacts. Neither tool belongs inside the
Datatracker application. JJ confirmed a local dtmap login/status check; Codex's
full browser/mapper tests do not establish JJ's personal full workflow rerun.

**Stopping point:** retain the current site while JJ decides what else it
needs. Packaging and clean reconstruction work remain deferred under TODO 168
in the notes repository. Source commits alone do not recreate local settings,
the populated IETF development snapshot plus demo records, account roles or the
material files in the assets volume. The hierarchy script is not a complete
or proven idempotent installation seed. Passwords, cookie sessions and
`docker/local-test-login.txt` must stay out of Git.

Focused menu/download unit checks and actual browser walkthroughs passed. The
broader repository runner previously reported an unrelated unused import in
`ietf/meeting/grid_editor_views.py`; no full-suite pass is claimed here.
