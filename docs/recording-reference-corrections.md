# Exact-ID recording-reference corrections

This fork adds one small account-based metadata editor. It does not replace the
existing create/delete actions, add a database migration or change recording
revision numbering. The shared application is not restarted by qualification.

Route: `/meeting/<number>/session/<session-id>/recordings/<document-id>/edit`.
The ID is the **Document ID**, not a list position, title, session ID or
SessionPresentation ID. An owned recording's materials entry links to the form.

`ietf/meeting/recording_views.py` implements the form and transaction;
`ietf/meeting/urls.py` registers it. The two recording templates expose the
link and review text. To reproduce, apply this commit to the recorded native
form base (`dc80ea9dd0847da0eedc375bed22884a6439379f`); no data migration is needed.
The mapper's correction commands are a separate client in the sibling mapper
repository, not code embedded in Datatracker.

## Supported scope and authorization

The existing material-management check, submission cutoff/Secretariat exception,
active-session and official-schedule requirements apply on every GET and POST.
The document must be an active recording owned by the selected session's group
and linked only to that session. Foreign-owned references and recordings shared
across sessions are refused even for a Secretariat operator in this first scope.
A session link is not ownership or permission to change other groups' metadata.

The proposed title and URL reuse the qualified provider-neutral recording form
validation. Only explicit HTTP/HTTPS URLs without credentials/control characters
are accepted. No media is requested, hosted, uploaded or inspected.

## Stale-write and history contract

GET includes hidden expected title, URL, document revision, latest document-event
ID, session-association ID and its exact revision (including null). POST requires all those fields plus the proposed
title/URL and normal CSRF control. Blank old metadata can be corrected; new
values must pass normal validation.

A transaction locks the exact Document row, checks the full expected state and
single-session ownership again, then updates metadata and saves history together.
An intervening metadata or document-history change returns HTTP 409 without a
correction. Missing/invalid controls or a no-op return 400; wrong routes return
404; unsupported ownership/lifecycle/access returns the native denial response.

The Document ID/name, SessionPresentation ID/revision, owning group, document
revision and existing creation event remain unchanged. A `changed_document`
event identifies the actual corrector and contains the prefix
`Recording reference corrected: ` followed by JSON:

```json
{
  "operation": "recording-reference-correction",
  "document_id": "DOCUMENT-ID",
  "association_id": "SESSION-LINK-ID",
  "association_revision": "00",
  "session_id": "SESSION-ID",
  "before": {"title": "Previous title", "url": "Previous URL", "revision": "00", "event_id": "REVIEWED-HISTORY-ID"},
  "after": {"title": "Corrected title", "url": "Corrected URL"}
}
```

The values above describe the schema, not deployment configuration. Native
DocHistory snapshots preserve both old and new metadata. **Correction is not
erasure:** a previously exposed URL remains in history. This is explicit in the
form. Original creator attribution remains intact; the correction event names
the person who changed it. No presenter credit or team approval is inferred.

The endpoint does not issue an idempotency receipt. Repeating the same stale
submission conflicts after the first update. The mapper additionally retains
one durable local attempt and uses GET-only reconciliation after uncertainty.
It must not delete/copy an attempt to bypass that guard.

## Qualification and limits

Native tests: `ietf.meeting.tests_recording_corrections`, alongside the existing
`ietf.meeting.tests_recording_references` creation/form regressions. They cover
old/new history, stable identity/revision, stale/repeated writes, history races,
foreign/shared scope, route binding, revoked access, CSRF, validation and lifecycle.

The isolated mapper runner qualifies the actual native form and compiled client,
including a response dropped after commit and a concurrent history event before
POST evaluation. Its private database/containers contain fictional records only.
Model checks remain enabled; deployment filesystem and automatic dependency-patch
probes are excluded from that disposable source/image test environment. This is
not a complete Datatracker suite or shared-site deployment/browser qualification.

Sanitized evidence is in
[evidence/recording-reference-corrections/results.json](evidence/recording-reference-corrections/results.json).
The mapper's command contract provides source/binary bindings, exact commands,
prior outcomes and cleanup. Testing by the assistant does not claim JJ review.

Shared-record propagation, foreign-group editing, delete/unpublish behavior,
media capture/hosting and team recording policy remain separate scope.
