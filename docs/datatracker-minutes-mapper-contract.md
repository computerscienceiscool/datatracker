# Proposed native Minutes preview and conditional submission

Coordination with the mapper for central TODO 168. This is a proposal for JJ
to review. The current HTML upload route stays in place.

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

## Proposed first increment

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
   optional full normalized representation is for private review and
   should be an attachment with no-store, never inline HTML.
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

The mapper's provisional mock contract uses
`Datatracker-Minutes-Preview` as the guarded header. Record numeric IDs
as canonical decimal strings, revisions as strings, upload sizes as
nonnegative JSON integers, digests as lowercase hexadecimal SHA-256,
and expiry in UTC RFC 3339. Sort links by numeric association ID.
The authorized state response includes the last committed revision event
and actor IDs, linked revision, content digest and revisioned download
route for lost-response reconciliation. These provisional names support
mock tests while the native interface is reviewed.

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

Next: agree on the two JSON response shapes, the guarded header and first
increment with the mapper and JJ. Implementation requires approval to
change Datatracker's application behavior.
