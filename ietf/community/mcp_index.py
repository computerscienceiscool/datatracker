"""Opt-in, read-only MCP meeting-record catalogs; no numbering or approval."""
from collections import Counter

from django.conf import settings

from ietf.community.materials import eligible_reference_materials
from ietf.doc.models import Document


class McpIndexConfigurationError(ValueError):
    """The selected catalog configuration is invalid."""


def has_mcp_reader_index(group):
    catalogs = getattr(settings, "MCP_READER_INDEXES", {})
    return isinstance(catalogs, dict) and group.acronym in catalogs


def load_mcp_reader_index(group):
    """Resolve supplied identifiers to current public minutes without writing."""
    catalogs = getattr(settings, "MCP_READER_INDEXES", {})
    if not isinstance(catalogs, dict):
        raise McpIndexConfigurationError("Catalog configuration must be a mapping")
    if group.acronym not in catalogs:
        return None
    entries = catalogs[group.acronym]
    if not isinstance(entries, (list, tuple)):
        raise McpIndexConfigurationError("Catalog entries must be a list")
    selected = []
    seen = set()
    for entry in entries:
        if not isinstance(entry, dict) or set(entry) != {"number", "document"}:
            raise McpIndexConfigurationError("Entries need number and document only")
        number, name = entry["number"], entry["document"]
        if type(number) is not int or number <= 0:
            raise McpIndexConfigurationError("Identifiers must be positive integers")
        if not isinstance(name, str) or not name or len(name) > Document._meta.get_field("name").max_length:
            raise McpIndexConfigurationError("Document names must be canonical names")
        key = (number, name)
        if key not in seen:
            selected.append(key)
            seen.add(key)

    # Keep this first slice to ordinary active minutes. Inactive/archived/deleted
    # records and other document types are not exposed through this catalog.
    unavailable = Document.states.through.objects.filter(
        state__type_id="minutes", state__slug__in=("archived", "deleted")
    ).values("document_id")
    documents = eligible_reference_materials(
        Document.objects.filter(name__in=[name for _, name in selected])
    ).filter(type_id="minutes").exclude(pk__in=unavailable).select_related("group", "type")
    by_name = {document.name: document for document in documents}
    rows = [
        {"number": number, "document": by_name[name]}
        for number, name in selected if name in by_name
    ]
    rows.sort(key=lambda row: (row["number"], row["document"].name))
    counts = Counter(row["number"] for row in rows)
    return {
        "rows": rows,
        "unavailable_count": len(selected) - len(rows),
        "duplicate_numbers": any(count > 1 for count in counts.values()),
    }
