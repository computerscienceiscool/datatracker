# Account-based recording references

The recording form accepts explicit HTTP(S) media links, including YouTube and
other hosts. It creates a titled reference for the selected session. It does
not capture, fetch, upload, host or verify the availability of the media.

## Implementation

- `ietf/meeting/views.py`: `SessionRecordingsForm` validates the URL and
  `add_session_recordings` retains the account-based creation flow.
- `ietf/meeting/tests_recording_references.py`: four form tests and eleven
  view tests cover validation, account login, CSRF, ownership, lifecycle,
  revocation, association, attribution, no-fetch behavior and repeated creates.
- `ietf/meeting/tests_views.py`: the existing recording-form test now uses FTP
  as its invalid-scheme example. YouTube remains accepted. Its create/deletion
  assertions remain. The display fixture explicitly supplies the Minutes,
  editor configuration and authorized reader needed by the local notes link.

No model migration, API key, role grant or provider configuration is introduced.
The URL field follows `Document.external_url.max_length` (200 in this revision).
It rejects embedded user information and raw/once-percent-decoded ASCII control
characters or DEL. A scheme must be explicitly HTTP or HTTPS. Query strings and
fragments are allowed; validation does not classify sensitive query data or
establish publication rights.

The view requires a matching route meeting number/session. Existing materials
permission, canceled-session and submission-cutoff rules remain, including the
Secretariat cutoff exception. An absent official timeslot returns 404 before a
recording is created. Successful creation records the actual signed-in Person.

## Verification

**20 focused native tests passed, zero failures/errors/skips**: the 15 new tests
and five existing recording/agenda/helper tests. The exact selectors and source
hashes are in [the native receipt](evidence/recording-reference-form/results.json).
[Qualification details](evidence/recording-reference-form/verification.json)
record the baseline comparison, fixture correction and scope.

The initial candidate passed 19/20. The failed display assertion also failed on
the untouched parent revision: the old fixture expected an anonymous notes link
without the Minutes, ownership, configuration and authorization required by the
fork's Grid Editor. Adding Minutes alone still failed. Completing those fixture
dependencies made all original display assertions pass; none was relaxed or
removed. After unused-import cleanup, the final source passed all 20 again.

Syntax/whitespace checks passed. Plain Pyflakes still exits 1 for the same two
baseline warnings (`debug` and `requests.exceptions`); the changed code adds no
diagnostic, and the new test module is clean. The full Datatracker suite and an
actual browser login/player flow were not run.

The qualification used an archived parent plus the three changed Python files,
cached application/PostgreSQL images, no container network or published ports,
and an explicitly guarded private Unix-socket database. Fixtures were fictional.
No shared database, real media, account roles or running-site defaults changed.

The native selectors can be used with the project's configured test environment:

```sh
python manage.py test \
  ietf.meeting.tests_recording_references \
  ietf.meeting.tests_views.AgendaApiTests.test_agenda_extract_schedule_session_recording \
  ietf.meeting.tests_views.MeetingTests.test_session_recordings_via_factories \
  ietf.meeting.tests_views.MeetingTests.test_delete_recordings \
  ietf.meeting.tests_views.SessionTests.test_add_session_recordings \
  ietf.meeting.tests_views.ProceedingsTests.test_create_recording
```

This lists the focused selection, not a claim that the full project test runner
and its additional checks ran here. The exact isolated reproduction lives in
the companion `26-09` repository at
`reports/research/evidence/todo-124-recordings/run-native-recording-form-proof.sh`.
That runner pins the parent revision and overlays these three Python files.

## Limits and next integration

Repeated valid creates still create duplicate recording references. There is
no idempotency key, automatic retry contract or exact-ID URL-correction feature
in this change. An uncertain result must not trigger a blind second create.
The existing order-based video API was not changed or substituted for this form.

A mapper handoff needs its own reviewed title/URL/meeting/session plan, actual
actor receipt and uncertain-outcome handling. Captions, duration, summaries,
content hashes and presenter metadata are not newly mapped by this form.

Recording capture and team choices about consent, hosting, access and retention
remain separate. The code is integrated into the development fork; this does
not mean a shared service was started or a recording was published.
