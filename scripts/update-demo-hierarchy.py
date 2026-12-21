"""Apply the authorized December 18 proposal to the local demo database.

Run with manage.py shell. Prints the before/after records for a local audit.
Creates no meetings, documents, role assignments, or approved charters.
"""
import json

from django.core import serializers
from django.db import transaction
from django.utils import timezone

from ietf.community.models import CommunityList
from ietf.doc.models import Document
from ietf.group.models import Group, GroupFeatures
from ietf.group.utils import save_group_in_history, setup_default_community_list_for_group
from ietf.meeting.models import Session

MARKER = "December 18 hierarchy discussion demo"
PROPOSAL = "Proposed scope for team discussion. Adoption requires team consensus and buy-in."
overview = """Community Systems Working Group (CSWG)
=====================================

This proposed area brings together Community Systems work. The demo follows
Steve's December 18 proposal and JJ's clarification. Adoption of the structure,
responsibilities, and workflows requires team consensus and buy-in.

Groups under CSWG
-----------------

* `CSSG — Community Systems Steering Group </group/cssg/about/>`_: steering and
  coordination. The demo uses the Team type; the final type and authority are open.
* `PromiseGrid </group/promisegrid/about/>`_: the consensus-based computing project.

Other proposed branches in this installation
-------------------------------------------

* `MCP </group/mcp/about/>`_: Maker Community Practices, including a possible Editors Team.
* `DevOps </group/devops/about/>`_: GridOps, GridDev, and Legacy working groups.
* `Communities </group/communities/about/>`_: proposed communities and integration groups.
  The area name remains provisional.
* `CSRG </group/csrg/about/>`_: Community Systems Research Group; its scope remains open.

Capabilities to investigate
--------------------------

1. Shared work: enter one MCP or presentation once and find it through each relevant group.
2. Group changes: move, split, merge, or retire groups while preserving records, history, and links.
3. Independent participation: groups manage their own meetings and work.
4. Discoverability: understandable navigation to areas, WGs, teams, and research groups.
5. Overlapping roles: people contribute to several groups with different responsibilities.

These are agreed investigation topics, not claims that every capability already works.
Tentative examples can encourage questions, corrections, and communication.

Existing public records
-----------------------

* `CSWG weekly meeting records and MCP 503 </group/cswg/meetings/>`_
* `Nation of Makers </group/nom/about/>`_
* `NoMCON conferences </meeting/nomcon/>`_

Existing meeting records remain available while future meeting ownership is discussed.
"""

specs = [
    ("cswg", "Community Systems Working Group", "area", None, overview),
    ("cssg", "Community Systems Steering Group", "team", "cswg", "Steering and coordination group under CSWG. This demo uses the Team type; the final Datatracker type, responsibilities, and authority remain subject to team consensus."),
    ("promisegrid", "PromiseGrid", "wg", "cswg", "Consensus-based computing project. This proposed working group sits under the CSWG area."),
    ("mcp", "Maker Community Practices", "area", None, "Proposed home for the Maker Community Practices document series and its publication process. A possible Editors Team is shown below. Its duties, numbering process, and approval authority are not settled."),
    ("mcpeditors", "MCP Editors Team", "team", "mcp", "Possible team for the MCP document series. The December 18 discussion connected this idea to assigning MCP numbers through a later publication process. Its complete duties and authority remain undecided."),
    ("devops", "DevOps", "area", None, "Proposed area bringing development and operations together, with GridOps, GridDev, and Legacy working groups as shown in Steve's proposal."),
    ("gridops", "GridOps", "wg", "devops", "Proposed grid operations working group. Detailed scope and responsibilities remain for team discussion."),
    ("griddev", "GridDev", "wg", "devops", "Proposed grid development working group. Detailed scope and responsibilities remain for team discussion."),
    ("legacy", "Legacy", "wg", "devops", "Proposed home for existing papers and earlier work, as discussed on December 18. Which records belong here and whether existing papers receive MCP numbers remain open."),
    ("communities", "Communities", "area", None, "Proposed area for communities and organizations using or integrating shared infrastructure. The area name is provisional. The groups below are examples for discussing future growth, not adopted operational commitments."),
    ("grid-integration", "Grid Integration", "wg", "communities", "Proposed grid integration working group. Detailed scope and responsibilities remain for team discussion."),
    ("org-governance", "Organizational Governance", "wg", "communities", "Proposed working group concerned with organizational governance. Its relationship to CSSG's own steering responsibilities remains to be clarified."),
    ("manufacturers", "Manufacturers", "wg", "communities", "Proposed working group for manufacturing communities and their shared infrastructure needs. Detailed scope remains open."),
    ("spaces", "Makerspaces and Hackerspaces", "wg", "communities", "Proposed Spaces working group for makerspaces, hackerspaces, and related community spaces."),
    ("enterprises", "Enterprises", "wg", "communities", "Proposed working group for enterprises, including small and family businesses. Inclusion of B corporations and the detailed scope remain open."),
    ("libraries", "Libraries", "wg", "communities", "Proposed working group for libraries and related community infrastructure. The December 18 discussion used earlier library collaboration as an example of why such a home could be useful."),
    ("bio", "Biology", "wg", "communities", "Proposed working group for computational biology, genetic engineering, and bioinformatics."),
    ("csrg", "Community Systems Research Group", "rg", None, "Proposed Community Systems Research Group. Its charter and detailed scope remain open. No division of people or work into research versus development has been adopted."),
]
acronyms = [row[0] for row in specs] + ["cs"]
before = serializers.serialize("json", Group.objects.filter(acronym__in=acronyms))
feature_before = list(GroupFeatures.objects.filter(type_id__in=["area", "rg"]).values("type_id", "need_parent", "default_parent"))
counts_before = {"sessions": Session.objects.count(), "documents": Document.objects.count()}
changed, created = [], []

with transaction.atomic():
    # Avoid overwriting unrelated records if a proposed acronym already exists.
    existing = {g.acronym: g for g in Group.objects.select_for_update().filter(acronym__in=acronyms)}
    for acronym, name, kind, parent, description in specs:
        if acronym in existing and acronym not in {"cswg", "promisegrid"}:
            assert existing[acronym].comments == MARKER, f"Unrelated existing group: {acronym}"
    for acronym, name, kind, parent, description in specs:
        group = existing.get(acronym)
        parent_group = Group.objects.get(acronym=parent) if parent else None
        description = description if acronym == "cswg" else PROPOSAL + "\n\n" + description
        fields = dict(name=name, type_id=kind, state_id="proposed", parent=parent_group, description=description, comments=MARKER)
        if group:
            save_group_in_history(group)
            for key, value in fields.items():
                setattr(group, key, value)
            group.time = timezone.now()
            group.save()
            changed.append(acronym)
        else:
            group = Group.objects.create(acronym=acronym, **fields)
            created.append(acronym)
        if group.features.has_documents and not CommunityList.objects.filter(group=group).exists():
            setup_default_community_list_for_group(group)
    # Retain the former demo area's URL/history while removing its superseded menu branch.
    old_area = existing.get("cs")
    if old_area:
        save_group_in_history(old_area)
        old_area.state_id = "conclude"
        old_area.description = "Earlier Community Systems demo area. The current discussion proposal is available at `CSWG </group/cswg/about/>`_. Existing records and history have been retained."
        old_area.time = timezone.now()
        old_area.save()
        changed.append("cs")
    # Permit the diagram's top-level areas and CSRG without inventing an IETF/IRTF parent.
    GroupFeatures.objects.filter(type_id__in=["area", "rg"]).update(need_parent=False)
    assert Session.objects.count() == counts_before["sessions"]
    assert Document.objects.count() == counts_before["documents"]

print(json.dumps({
    "before_groups": json.loads(before),
    "before_features": feature_before,
    "created": created,
    "updated": changed,
    "after_groups": list(Group.objects.filter(acronym__in=acronyms).order_by("acronym").values("id", "acronym", "name", "type_id", "state_id", "parent__acronym")),
    "after_features": list(GroupFeatures.objects.filter(type_id__in=["area", "rg"]).values("type_id", "need_parent", "default_parent")),
    "unchanged_counts": counts_before,
}, indent=2))
