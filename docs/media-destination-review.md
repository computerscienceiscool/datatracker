# Video, audio, onsite, and recording destination review

December 23, 2026 · Related TODO 122

**Review complete; application behavior is unchanged in this step.** Four
inherited provider URL defaults remain. Removing their defaults should preserve
the capabilities with visible setup messages and keep explicit recording links.
This review did not enable a replacement video provider or recording service.

## Verified settings and callers

| Setting | Checked-in default | URL consumer and conditions |
|---|---|---|
| `MEETECHO_VIDEO_STREAM_URL` | `https://meetings.conf.meetecho.com/ietf{session.meeting.number}/?session={session.pk}` | `Session.video_stream_url()` in `ietf/meeting/models.py`: only full meetings (`type_id=ietf`) with `has_onsite_tool=True` and a nonempty pattern. |
| `MEETECHO_AUDIO_STREAM_URL` | `https://mp3.conf.meetecho.com/ietf{session.meeting.number}/{session.pk}.m3u` | `Session.audio_stream_url()`: same meeting/flag/pattern conditions. |
| `MEETECHO_ONSITE_TOOL_URL` | `https://meetings.conf.meetecho.com/onsite{session.meeting.number}/?session={session.pk}` | `Session.onsite_tool_url()`: same conditions. |
| `MEETECHO_SESSION_RECORDING_URL` | `https://meetecho-meetings.ietf.org/recordings/{session_label}` | `Session.session_recording_url()`: nonempty pattern plus a stored nonblank `meetecho_recording_name`; this method is not restricted to full meetings. |

Defaults are in `ietf/settings.py`, currently around lines 1396–1399. Line
numbers can move. Merely changing a template label leaves these generators intact.

Other confirmed surfaces:

- `ietf/templates/meeting/session_details_panel.html`: live meeting tools and
  post-meeting recording links.
- `ietf/templates/meeting/session_buttons_include.html`: regular desktop and
  compact menu controls, including after a session.
- `ietf/templates/meeting/interim_session_buttons.html`: remote participation
  choices and provider recording link.
- `client/agenda/AgendaScheduleList.vue`: live video/audio/onsite and post-meeting
  recordings. The agenda API supplies those URL fields from the same model helpers.
- `ietf/meeting/views.py`: agenda data and both calendar-export paths. Disabling
  a visible button alone does not remove links from JSON or calendar descriptions.

## Local runtime findings

The read-only container check loaded `ietf.local_editor_settings` and inspected
only existing meeting 990 and MCP 503 sessions. It contacted no external service
and did not modify records. Evidence records hostnames and flags rather than
credentials, private room tokens, or stored recording-name values.

- All four provider URL settings are nonempty in the inspected profile, using
  the inherited hosts listed above.
- Meeting **990**, sessions **36228** and **36229**, is a full meeting and both
  sessions have the existing onsite-tool flag enabled. Their video/audio/onsite
  helpers currently generate external provider URLs. This is an observed local
  generator result, not proof that those destinations provide working streams.
- MCP 503, session **36233**, is an interim and its onsite-tool flag is false.
  Its three stream/onsite helpers return no URL under the existing conditions.
- All three inspected sessions have no stored provider recording name and no
  attached recording documents. Their provider-player helper returns no URL.
  These three records do not establish that the whole database has no recordings.
- `MEETECHO_API_CONFIG` is absent in the inspected profile. URL generation and
  provider API configuration are separate; the presence of generated links does
  not establish an enabled conference-creation integration.

[Exact read-only profile/session result](evidence/media-destination-review/profile-and-sessions.json)
and [inspection script](evidence/media-destination-review/review-media-destinations.py).
This is profile/source evidence, not a fresh full-site browser or service test.

## Keep these capabilities and records

1. **Explicit recording documents.** `Session.recordings()` retrieves attached
   recording materials. Their hrefs/titles are rendered separately from the
   provider-player link. Preserve existing URLs, IDs, revisions, and permissions;
   do not delete records to remove an inherited default.
2. **Explicit conference instructions and room resources.** Meeting templates
   also consider session remote instructions/agenda notes and room Webex URLs.
   `Room` URL resources have their own `audiostream`, `meetecho`,
   `meetecho_onsite`, and `webex` entries. Those are database-supplied values,
   requiring a separate selected-record review rather than a global rewrite.
3. **Future provider integration.** Keep supported real provider URLs configurable.
   Do not replace an inherited hostname with an invented team endpoint or assume
   another system implements the same API/URL structure.
4. **Meeting classification.** Do not change an interim into a full conference,
   alter the hierarchy, or set an onsite-tool flag just to make a link appear.
   Team meeting links need an appropriate explicit/generic path while preserving
   the existing optional provider adapter.

## Recommended next implementation batch

| Capability | Recommended unset behavior | Preserve when present |
|---|---|---|
| Live video/conferencing | Visible **“Video conferencing is not configured”** when there is no configured stream or explicit working conference destination. | Actual configured conference/stream links and legitimate existing remote instructions. |
| Audio stream | Visible **“Audio stream is not configured”** for the live meeting tools when no actual stream is configured. | Actual stream and separate uploaded/linked audio recordings. |
| Onsite participation tool | Visible **“Onsite participation tool is not configured”** where this capability is offered. | Actual configured onsite tool; do not imply every virtual weekly meeting requires one. |
| Meeting recording | Show existing attached recordings. If none exist, **“No recording has been added”** describes the meeting record. | Existing recording links/files, without replacing them with provider defaults. |
| Optional provider recording player | Leave unconfigured until its actual destination is selected; explain setup separately if exposed. | A deliberately configured player plus its correct stored recording identity. |

The wording above is proposed for the next batch, not current UI behavior.
Distinguish missing meeting content from an unconfigured integration. Changing
these URL settings does not itself implement recording capture, transcoding, or
publication. Do not announce those capabilities as working based on a link alone.

Implementation sequence:

1. Empty the four inherited URL defaults, retaining explicit optional adapter
   settings. Keep uploaded/linked recordings untouched.
2. Add consistent visible unset states to static and Vue controls, respecting
   real explicit conference links and meeting timing.
3. Review agenda JSON, calendars, room-resource paths, and cache invalidation
   together so inherited URLs do not survive outside the visible controls.
4. Verify configured-provider behavior with mocked test URLs, empty defaults,
   stored recording names, attached recording documents, pre/post meeting views,
   and current permission/cutoff behavior. No fake URL becomes runtime config.
5. Rebuild local client assets, reload only the development web process, and
   verify actual pages. This is development work, not production hosting or DNS.

## Additional inherited channel constant

`YOUTUBE_IETF_CHANNEL_ID` remains in `ietf/settings.py`. A literal tracked search
under `ietf/`, `bin/`, and `scripts/` found its declaration only. This does not
establish every possible dynamic consumer or scheduler state. Keep it in the URL/
integration register for review; do not silently redirect a team recording import
to an inherited channel or assume a replacement channel has been chosen.

No containers, settings, accounts, media resources, documents, network exposure,
or application code were changed by this review. Documentation/evidence only.
