# Slide related links

Slide document pages display HTTP(S) entries from the existing `DocExtResource`
collection in a **Related links** row. Labels use normal template escaping.
Non-URL resource types, non-HTTP(S) URLs, malformed URLs, and URLs containing
credentials are not rendered as links. They are not deleted from storage.

An edit button uses the existing `can_edit_docextresources()` permission check
and existing `/doc/<name>/edit/resources/` form. This change grants no roles,
adds no schema, and makes no changes to menu structure or material routes.

`DocExtResource` is current-document metadata. It is not copied into historical
document snapshots. Historical slide pages therefore link to the current page
and explicitly say links are not recorded per revision; they do not display
current resources as historical facts. Saved PDFs and prior revisions are
unchanged.

The separate mapper's `links-plan` / confirmed `links-update` operation adds
source URLs as generic `webpage` resources while retaining existing entries.
Its initial conservative snapshot path requires Secretariat access. The server
resource editor supports its own existing broader role rules; this UI change
does not narrow or expand those rules.

The existing editor replaces resource rows, records the actual editing account,
and updates normal document modification history. Preserved resource contents
do not imply preserved resource row IDs. No atomic compare-and-swap is added;
coordinate concurrent edits of the collection.

Verification on December 23, 2026:

- All 14 `ietf.doc.tests_material.GroupMaterialTests` tests passed in a uniquely
  named disposable database. New tests exercise the real form, anonymous
  refusal, actual actor history, preserved credit/revision, safe display, and
  explicit historical behavior.
- A separate real mapper CLI proof passed 34 assertions against two fictional
  slides, including signed-out display and unchanged PDFs, summaries, content
  authors, revisions, and session associations.

Evidence is linked from personal TODOs 122 and 157 in
`/home/jj/lab/26-09/reports/research/datatracker-related-links-adapter-proof.md`.
No shared development records or real deck manifests were modified by testing.
