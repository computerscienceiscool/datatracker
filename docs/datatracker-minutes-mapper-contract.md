# Native Minutes preview and conditional submission

Coordination with the mapper for central TODO 168. JJ explicitly authorized
standalone Minutes creation and same-format revision. The HTML upload route
remains available alongside the guarded interface.

## Verified native behavior

- `ietf/meeting/urls.py` routes `POST /meeting/{meeting}/session/{id}/minutes`
  to `ietf.meeting.views.upload_session_minutes`. The current view resolves
  the session by its ID. It checks `Session.can_manage_materials`, the
  material cutoff with its Secretariat exception, and cancelled or rescheduled
  status. A new machine-readable contract should also require the route
  meeting number to equal the resolved session's meeting number.
- `ietf/meeting/forms.py` uses `UploadMinutesForm` and
  `FileUploadForm.clean_file` for the actual size, extension, declared and
  observed MIME, UTF-8, BOM and HTML frames checks. Preserve the source file
  identity before form validation because the form may replace the uploaded
  file or update its declared MIME.
- `ietf/meeting/utils.py:handle_upload_file` decodes HTML/HTM and calls
  `ietf.utils.html.clean_html` before writing UTF-8 to the filesystem and
  BlobDB. The mapper's pinned trial on Datatracker `7b52f70b8` used Bleach
  6.4.0 and measured 89 source bytes becoming 29 normalized bytes. Source
  and stored/downloaded bytes can therefore differ during a successful
  upload.
- `ietf/meeting/views.py:materials_document` serves locally stored HTML/HTM
  bytes with `Content-Security-Policy: sandbox`. Its response rendering
  negotiation applies to Markdown. Use an explicit revision and extension
  when verifying the normalized representation of HTML/HTM.
- `save_session_minutes_revision` chooses the canonical name and next
  revision before storing the file. `link_material_to_sessions` can advance
  existing links even when the submitted list of additional sessions is
  empty. `reclaim_material_name` can recursively revise peers' documents,
  copy files and move links. An existing read or repeat POST does not guard
  this state atomically.

## Standalone v1 contract

Limit the first increment to ordinary Minutes creations and same-format
revisions for a single scheduled session. Refuse ambiguous, shared,
replacement, format-transition and collision cases on the guarded interface
until the affected scope has been approved and can be planned exactly.

1. Add a CSRF-protected, authenticated multipart
   `POST /meeting/{meeting}/session/{id}/minutes/preview` and an
   authenticated, read-only `GET /meeting/{meeting}/session/{id}/minutes/state`.
   Both run the existing material permission, cutoff and activity checks.
   Responses use `Cache-Control: no-store`. Preview receives the original
   file bytes, so the mapper should make the preview upload a separate
   explicit step before the confirmation for the write.
   The preview instantiates the same `UploadMinutesForm`. Extract the
   existing form-to-stored-bytes transformation from the storage path into
   a shared function. Leave validation settings, normalized bytes and
   existing browser responses consistent. Preview should only read the
   target state and the request upload, using ordinary Django upload
   spooling where required.
2. Return `schema_version: 1` and `code` in every JSON response from the
   new interface. Use `200 state` for a valid observation and
   `200 preview_ready` for a valid preview. State distinguishes
   `absent`, `current`, `deleted`, `name_collision`, and `ambiguous`.
   Only absent or current standalone state can receive a preview binding.
   Return the native validator/sanitizer identity, an expiry and a
   server-authenticated preview binding. The binding covers
   the configured origin, authenticated actor, meeting/group/session
   identities, requested operation, canonical document identity and
   revision or explicit absence, and sorted affected associations with
   their IDs, revisions and owning groups. Include original filename and
   extension, declared MIME, source SHA-256/size, and normalized SHA-256/size.
   Bind the effective transformation version and configuration. The
   normalized digest refers to the exact revisioned material response
   body for an explicit `Accept` of the stored type and identity content
   encoding. Return that media type and revisioned extension so
   `.html` and `.htm` stay distinguishable. Qualify both explicit-extension
   and negotiated download behavior in tests before documenting them
   as supported.
   Keep the binding transient and redact it from request/response logs.
   Reviewed evidence retains the non-secret state and expected digests.
   The mapper can obtain a fresh binding only after confirming the same
   reviewed state and input/output fingerprints. The
   preview returns fingerprints only. The exact revisioned bytes are
   available through the material download after a successful submission.
3. Accept the binding on the existing multipart Minutes POST through a
   documented header. Validate the supplied file and actor again, rerun
   normalization, acquire the native lock for the target and recompute the
   revision and association state immediately before mutation. Use
   `409 state_changed`, `409 unsupported_scope`, `403 forbidden`,
   `422 invalid_input` or `422 preview_expired` for pre-mutation failures.
   Existing Django authentication and CSRF middleware may send its normal
   denial before reaching these structured responses. Use `201 created`
   or `200 revised` for a committed guarded success. The receipt identifies
   the committed document, revision, links, actor and actual output digest.
   Requests without the opt-in header keep the existing form response and
   authorization behavior.

For the submission guarantee to hold, competing native Minutes writers
must take the same lock, including the ordinary UI route. Lock the stable
session/canonical namespace so creation is protected even when no document
exists. Use row locks for affected existing state and a deterministic order
if the supported scope grows. A transaction protects Django rows, while
filesystem and separately routed BlobDB writes need their own staged write
and controlled failure handling. The accepted path must avoid clobbering
an earlier revision and leave a diagnosable, reconcilable state after a
storage error. Prove drift exits before output publication or database
mutation. A lost response, connection failure or 5xx at the boundary
means the outcome is uncertain. The mapper submits once and reconciles with
the authorized state read and exact revisioned download, using identity,
revision, association set, actor and output digest. The state read and
verification remain available after preview expiry and provide no
automatic retry authorization. Authorization for shared operations across every affected
session is an explicit follow-up decision.

Use `Datatracker-Minutes-Preview` as the guarded header. Record numeric IDs
as canonical decimal strings, revisions as strings, upload sizes as
nonnegative JSON integers, digests as lowercase hexadecimal SHA-256,
and expiry in UTC RFC 3339. Sort links by numeric association ID.
The authorized state response includes the last committed revision event
and actor IDs, linked revision, content digest and revisioned download
route for lost-response reconciliation.

`ietf/meeting/minutes_guard.py` implements the v1 shape against native
`UploadMinutesForm`, the shared HTML normalizer, the common Minutes writer,
and the configured local material origin. Configure the HTTP caller to
use the exact `IDTRACKER_BASE_URL` origin and the existing authenticated
Django session and CSRF token. The guarded input limit is 4 MiB and the
stored-representation limit is 16 MiB. Same-format means an identical
extension, including the distinction between `.html` and `.htm`.

The preview expires after 120 seconds and binds the state, actor, origin,
source and normalized output fingerprints with Django signing. State reads
and guarded submissions serialize against the ordinary Minutes form on
the meeting row. Guarded submission also locks the current linked records
and refuses unsupported impact before calling the native saver. It publishes
a complete file with an exclusive destination link and uses the native
BlobDB record and `StoredObject` index when BlobDB is enabled. A detected
failure before final commit rolls back database changes and removes that
attempt's staged file while the writer lock is held. An ambiguous outer
commit or process crash can leave an orphan file/blob. An existing guarded
destination is never replaced, and recovery uses state and download GETs.

## Acceptance on fictional fixtures

- Preview both HTML and HTM, including the native UTF-8/BOM behavior, and
  compare previewed digests and size to the committed file, BlobDB where
  enabled, and bytes returned by `materials_document`. Repeat with PDF and
  TXT and keep the existing browser form behavior covered.
- Reject missing login, absent CSRF, unauthorized session, mismatched meeting,
  source/MIME/actor/origin drift, outdated native transformation identity,
  and stale revision or association state before writing. Assert document,
  history, association and material state are unchanged on rejected requests.
- Exercise two concurrent guarded submissions and a guarded submission
  racing an unmodified HTML-form client. A stale submission must not advance
  a revision or replace the winning bytes. Test a storage or commit failure
  without claiming a cross-database atomic write.
- Prove explicit unsupported responses for shared revision and recursive
  replacement. Enable either only after complete impact and authorized
  ownership can be established under the same locking rules.

The native proof ran from the disposable reconstruction with
`DT_STABLE_PROOF=1 DT_MINUTES_GUARD_PROOF=1`. Six Django tests passed
against built frontend assets and the native PostgreSQL test schema.
The round trip covers initial and same-extension revisions for HTML, HTM,
Markdown, TXT and PDF, including an HTML BOM, explicit HTML extensions,
extension negotiation, exact downloads, older bytes and native BlobDB
plus its metadata index. The other tests cover CSRF, actor and origin,
validator and byte drift, expiry, shared associations, replacement,
format transitions, a pair of concurrent guarded writers, and a guarded
writer racing the ordinary HTML form. The injected storage failure left
the previous revision active and downloadable.

The legacy compatibility rerun passed 13 tests in total, which includes
the six guarded tests and seven ordinary Minutes/agenda upload tests.
The test uses BlobDB on the same PostgreSQL alias. The deployment router can
place BlobDB on its own alias; that configuration does not provide an atomic
commit across both databases and the filesystem. An uncertain response calls
for the authorized state GET and revisioned download rather than automatic
resubmission.

The mapper independently passed 67 assertions on native
`608c56add9b5da0a8a46f854f9bc5b0eac61baab`. It created and revised HTML
and HTM, observed the ordinary writer win an interleaving, and recovered
the committed HTM revision after the test replaced the original HTTP 200
with a 503. Recovery used authenticated GETs only. A fresh mapper archive
replayed the same proof and produced matching normalized output.
[Published mapper evidence](https://github.com/computerscienceiscool/datatracker-artifact-mapper/blob/903ec55d0591801a437924f12568e537e79036c7/docs/coordination-26-09-status.md#todo-030-native-guarded-acceptance).

## Standalone TXT-to-PDF v2

JJ approved one opt-in transition for an existing active TXT Minutes document
on one scheduled session. The existing Document and sole association must
belong to that session's group. The current canonical TXT revision must be
00 through 98, so the local native prior and next revisioned routes both
resolve. The operation accepts a supplied PDF through the native form.

Keep the existing authenticated `GET /meeting/{meeting}/session/{id}/minutes/state`
as the version 1 state observation. POST the PDF as `file`, with the normal
CSRF field, to `/meeting/{meeting}/session/{id}/minutes/transition/preview`.
The version 2 response uses the flat v1 preview fields, sets `operation` to
`txt_to_pdf`, and adds reviewed `effects`:

| Effects field | Value |
| --- | --- |
| `document_id`, `link_id`, `actor_id` | Decimal strings from the reviewed state. |
| `next_revision`, `revision_event_type` | Next two-digit revision and `new_revision`. |
| `previous_download_route`, `new_download_route`, `current_download_route` | Exact revisioned TXT, expected revisioned PDF and versionless path. |
| `storage_profile` | `local-filesystem+blobdb` when enabled, otherwise `local-filesystem`. |
| `destination_absent`, `session_status` | `true` and `sched`. |

POST the same PDF and CSRF field to `/meeting/{meeting}/session/{id}/minutes/transition`
with the v2 binding in `Datatracker-Minutes-Preview`. The binding is scoped
to the distinct transition endpoint and expires under the existing
120-second policy. A successful HTTP 200 response contains exactly
`schema_version`, `code`, `state`, `operation`, and `effects` with code
`revised`. V2 JSON refusals contain `schema_version` and `code` only.
An occupied next revision returns `409 state_changed`. An invalid or
cross-version binding returns `422 invalid_input`.

The service rechecks the active, scheduled standalone target under the
same meeting lock as the ordinary form. It verifies the prior TXT fingerprint
against local filesystem bytes and, when enabled, its native BlobDB bytes.
The next destination must be clear of files, blobs, indexes and revision
history. The v2 preview binds old and new identities, bytes, routes and
effects before submission. Its normalized representation is the exact
supplied PDF with media type `application/pdf`.

The versionless local Minutes route bypasses response caching. Verify
it returns the current PDF after the commit while the old explicit TXT
URL still returns its original bytes. GET-only reconciliation uses the
existing authenticated state endpoint, the expected new event and actual
actor, stable Document and association IDs, and all three download routes.
Shared, replacement, other format pairs, and cross-group operations
remain separate scope.

The compiled mapper independently verified the v2 implementation at
`2f4d8ad1bea98a678fffcbfbb3e98166876fedf1` with 29 assertions. Following
a committed response replaced by HTTP 503, GET-only reconciliation
verified the original TXT, the explicit PDF revision and the current PDF.
The repeated reconciliation made no additional HTTP requests.
[Independent mapper evidence](evidence/reconstruction/minutes-transition-checkpoint.json).

### Scheduling changes and ordinary removal

The native Minutes removal route shares the guarded Meeting writer lock.
The opaque v1/v2 preview now also binds the selected official schedule
and assignment, slot coordinates and session status. If the official slot
moves while the session stays scheduled, obtain a fresh preview after
`409 state_changed`. A completed cancellation returns `403 forbidden`.
Bindings issued before this change need a fresh preview. The v1 and v2
JSON schemas and the native ordinary upload behavior are unchanged.

## Shared PDF revision v3

JJ approved revising one existing active PDF Minutes document across all
its existing links in one meeting and one owning group. Each linked session
must be currently scheduled and pass Datatracker's material permissions,
cutoff and inactivity checks. Every linked session must point to this as
its only Minutes document. The endpoint rejects cross-group or cross-meeting
links, ambiguous and inactive records, replacement, new links and any
format change. The current PDF must have an exact local download and,
when enabled, identical prior BlobDB bytes.

Use the authenticated v1 `GET /meeting/{meeting}/session/{id}/minutes/state`
for current state and recovery. Send one PDF as multipart `file` with
`csrfmiddlewaretoken` to
`POST /meeting/{meeting}/session/{id}/minutes/shared-revision/preview`.
Preview persists no document, revision, link or material. A successful
preview has `schema_version: 3`, `code: "preview_ready"`,
`operation: "shared_pdf_revision"`, and fields `state`, `source`,
`normalized`, `effects`, `expires_at` and `binding`. The normalized
representation has exactly the uploaded PDF's SHA-256 and byte count.

The effects are `document_id`, `next_revision`, `revision_event_type`,
`actor_id`, `previous_download_route`, `new_download_route`,
`current_download_route`, `storage_profile`, `destination_absent`,
`previous_links`, `next_links` and `schedule_fingerprint`. Each link
array uses the v1 `id`, `session_id`, `owner_group_id` and `revision`
fields in ascending numeric association ID order. The only link field that
changes is `revision`. The schedule fingerprint is a lowercase hexadecimal
SHA-256 of all affected sessions' reviewed schedule coordinates, for
comparing renewed previews before submit.

Submit the same multipart PDF and CSRF field to
`POST /meeting/{meeting}/session/{id}/minutes/shared-revision`, with the
opaque binding in `Datatracker-Minutes-Preview`. The binding expires after
120 seconds and has a distinct v3 issuer. The write checks the same actor,
origin, document, revision, full link set, schedule, native validation and
expected bytes under locks shared with ordinary Minutes writers. It adds
one native revision and event, updates each reviewed link in place and
keeps the previous revision bytes. HTTP 200 returns `schema_version`,
`code: "revised"`, `operation`, committed `state` and the exact reviewed
`effects`.

The application returns versioned `403 forbidden`, `409 unsupported_scope`
or `state_changed`, and `422 invalid_input` or `preview_expired` before
material mutation. HTTP and CSRF middleware can still return their native
non-JSON errors. Submit once. For a lost response or `503 storage_uncertain`,
reconcile via authenticated v1 GET and exact previous, new and current
downloads. Compare the committed document, revision event and actor, all
reviewed links and exact artifact bytes. A mismatch requires review.

## One-peer PDF replacement v4

The [root README](../README.md#guarded-pdf-minutes-split) describes the
supported scope and storage limits. Use the same authenticated Django
session, allowed origin, and existing material permissions for both sessions.
V4 checks an active PDF document with exactly two existing same-group,
same-meeting links at the current revision. Both sessions must be scheduled
and must have exactly this one Minutes link. Both names are derived with
the native session-specific naming function. It uses the scheduled minute,
so two distinct slots can still yield a collision.
The source must be at a two-digit revision from `00` through `98`.
The upload limit is 4 MiB and the prior PDF read limit is 16 MiB.
An identical PDF is refused with `409 unsupported_scope` before mutation
so that one shared document stays shared.

Send one PDF as multipart `file` with `csrfmiddlewaretoken` to
`POST /meeting/{meeting}/session/{owner_id}/minutes/replacement/preview`.
The peer comes from the existing links. Compare its session ID with the
explicit peer selected in the mapper. Preview uses `schema_version: 4`,
`code: "preview_ready"`, `operation: "pdf_one_peer_replacement"`, and
fields `state`, `peer_state`, `source`, `normalized`, `effects`,
`expires_at` and `binding`. Both states use the v1 state shape. The preview
persists no material, event or association.

The effects are `document_id`, `next_revision`, `revision_event_type`,
`actor_id`, `previous_download_route`, `new_download_route`,
`current_download_route`, `storage_profile`, `destination_absent`,
`schedule_fingerprint`, `previous_links`, `owner_link`, `peer_link`,
`peer_name`, `peer_download_route` and `peer_current_download_route`.
`previous_links` is the complete ascending association ID list. Each
expected link uses the v1 link shape, with the original IDs and a changed
revision. `peer_link.revision` is `"00"`. The schedule digest binds
both sessions. A renewed preview must match all reviewed effects and
representations before arming an attempt.

Send the same file and CSRF field to the explicit
`POST /meeting/{meeting}/session/{owner_id}/minutes/replacement` route
once, with `Datatracker-Minutes-Preview` containing the v4 binding.
Its 120-second issuer is separate from v1–v3. HTTP 200 has
`schema_version`, `code: "replaced"`, `operation`, `state`,
`peer_state`, `copy` and identical reviewed `effects`. The copy has
`event_id`, `actor_id`, `document_id`, `revision`,
`source_document_id`, and `source_revision`. Its event is the native
`added_comment` provenance entry, separate from both revision events.

For a lost response, use
`GET /meeting/{meeting}/session/{owner_id}/minutes/replacement/state?peer_session_id={peer_id}`.
This meeting-locked observation returns `schema_version`, `code: "state"`,
`state`, `peer_state` and `copy` (null if no matching provenance exists).
Verify both independent IDs and original links, the actor and events,
and all five exact downloads. The owner prior, peer revision `00` and
peer current files must match the previous PDF. The new owner revision
and owner current must match the submitted PDF. Later standalone edits
can advance one document without changing the other. A result that no
longer matches the reviewed effects needs operator review.

Known application refusals are versioned `403 forbidden`,
`409 state_changed` or `unsupported_scope`, and `422 invalid_input`
or `preview_expired`. Standard HTTP and CSRF middleware retain their
native responses. A `503 storage_uncertain` or connection loss requires
reconciliation and never authorizes another POST. Filesystem publication
is separate from the SQL commit. When a commit outcome is ambiguous, the
server keeps the staged files in place. An occupied name then blocks a
new preview until an operator reviews the evidence.
