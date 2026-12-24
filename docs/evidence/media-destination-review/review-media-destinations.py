import json
from pathlib import Path
from urllib.parse import urlsplit
import django
django.setup()
from django.conf import settings
from ietf.meeting.models import Session

names=("MEETECHO_VIDEO_STREAM_URL","MEETECHO_AUDIO_STREAM_URL",
       "MEETECHO_ONSITE_TOOL_URL","MEETECHO_SESSION_RECORDING_URL")
def describe(value):
    return {"configured":bool(value),"hostname":urlsplit(value).hostname if value else None}
result={"scope":"Read-only load of the main local editor settings profile and selected existing sessions",
        "application_records_changed":False,"external_services_contacted":False,
        "url_settings":{name:describe(getattr(settings,name,"")) for name in names},
        "provider_api_config_present":hasattr(settings,"MEETECHO_API_CONFIG"),"sessions":[]}
for session in Session.objects.filter(meeting__number__in=("990","mcp-503-cswg-workshop-status")).select_related("meeting","group").order_by("pk"):
    result["sessions"].append({
        "session_id":session.pk,"meeting":session.meeting.number,
        "meeting_type":session.meeting.type_id,"group":session.group.acronym,
        "has_onsite_tool":session.has_onsite_tool,
        "recording_name_present":bool((session.meetecho_recording_name or "").strip()),
        "attached_recordings":len(session.recordings()),
        "generated_urls":{name:describe(getattr(session,name)() or "") for name in
                          ("video_stream_url","audio_stream_url","onsite_tool_url","session_recording_url")},
    })
Path('/tmp/t122-media-destination-review.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
