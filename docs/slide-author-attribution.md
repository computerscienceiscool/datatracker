# Slide author/presenter credit

Slide document pages display an **Author / presenter** row, using existing
ordered document-author relationships. This fork uses the team's current
convention that the slide author also presents the deck. This does not add a
separate presenter role to the database.

## Data and permissions

- `DocumentAuthor(document, person, order)` supplies current credit.
- `DocHistoryAuthor` supplies credit saved in an older document snapshot through
  its `documentauthor_set` relation. Current authors are not substituted into
  old snapshots. Linked Person profiles remain current Person records.
- Empty attribution is shown as **Not recorded**. Upload and revision actors
  are not treated as content authors.
- Names use the existing `person_link` template and normal template escaping.
  Multiple people appear in stored order.
- Minutes and other material types do not receive this slide-specific row.

The view uses `select_related("person")` when obtaining the displayed author's
Person records. No schema migration is required. This change does not alter
existing author-edit permissions; the existing author editor requires the
Secretariat role. It does not create people or populate real slide authors.

The separate `datatracker-artifact-mapper` project saves reviewed credit using
`dtmap attribution-plan` followed by confirmed `dtmap attribution-update`.
Workslides remains the source of presentation metadata. The actual authenticated
account continues to identify the change actor in Datatracker history.

## Scope

This change affects `/doc/<slide-document-name>/` and revision document pages.
It does not add attribution to session-material lists, implement a new presenter
search, or persist presentation dates, external links, or MCP context.

## Regression coverage

`ietf.doc.tests_material.GroupMaterialTests` covers the new attribution behavior
alongside existing material-upload and editing behavior. New tests check ordered
multiple authors, escaped names, empty credit without actor inference, historic
versus current authors, and the absence of this row on minutes.

With a configured development test database, the standard repository test target
is:

```sh
python manage.py test ietf.doc.tests_material.GroupMaterialTests --settings=ietf.settings_test
```

For the December 23 local verification, the class was instead loaded by a guarded
standalone runner that creates a uniquely named disposable test database,
initializes repository name fixtures and immutable base data, runs unittest,
and removes the database afterward. This avoids using the shared development
records. The evidence and runner are linked from personal TODOs 122 and 157 in
`/home/jj/lab/26-09/reports/research/datatracker-slide-attribution-display-proof.md`.
