# Experimental MCP reader index

This opt-in reader page lists selected existing meeting-minutes records. It does
not allocate identifiers, approve text, transfer ownership, create records, or
provide HTTP curation. It is not a complete MCP publication series. No migration
is needed and the default is disabled.

Configure `MCP_READER_INDEXES` in local settings, keyed by the existing group's
acronym. For disposable examples only:

```python
MCP_READER_INDEXES = {
    "example-editors": [
        {"number": 10, "document": "minutes-existing-canonical-name-b"},
        {"number": 9, "document": "minutes-existing-canonical-name-a"},
    ],
}
```

These numbers are supplied display identifiers, not new official allocations.
Names must exactly match existing `Document.name` values; aliases and title
parsing are not used. Entries accept `number` and `document` only. The number is
a positive integer (not a string or boolean). Invalid catalogs return a generic
503 page. Missing groups or unconfigured catalogs return 404.

`/group/<acronym>/mcp-index/` accepts GET/HEAD only, and an MCP index tab appears
only for explicitly configured groups. An empty configured list shows an empty
reader page. No group-type feature flags are changed; a Team's Documents tab
can remain disabled. Catalog configuration is not inherited from a parent.

Only active ordinary minutes are eligible in this first version. Archived,
deleted, inactive, missing, slides, and technical-draft entries are omitted, with
a generic notice that reveals none of their names, titles, or supplied numbers.
No new confidentiality controls are supplied: use reviewed public minutes only.

Rows sort numerically by supplied identifier and then canonical document name.
Exact duplicate selections are collapsed. Repeated identifiers on distinct
visible records are flagged and shown separately; this is display validation,
not an official uniqueness policy or registry. References follow the current
record and revision. They are not fixed approved snapshots. The originating
group maintains the source and its revision history.

Existing material-reference and draft-list permissions are unchanged. There is
no number allocator, approval state, or additional editor/manager authority.
Technical-paper support, stable approved-revision references, and a publication
workflow require separate implementation and decisions.
