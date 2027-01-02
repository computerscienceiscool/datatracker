BEGIN READ ONLY;
SET LOCAL search_path = datatracker,django,public;
SELECT json_build_object(
 'fixture_pk_clear',NOT EXISTS(SELECT 1 FROM group_group WHERE id=900000001)
 AND NOT EXISTS(SELECT 1 FROM meeting_meeting WHERE id=900000001)
 AND NOT EXISTS(SELECT 1 FROM meeting_session WHERE id=900000001)
 AND NOT EXISTS(SELECT 1 FROM doc_document WHERE id BETWEEN 900000101 AND 900000103)
 AND NOT EXISTS(SELECT 1 FROM meeting_session_materials WHERE id BETWEEN 900000101 AND 900000103),
 'stable_keys_clear',NOT EXISTS(SELECT 1 FROM group_group WHERE acronym='cswg')
 AND NOT EXISTS(SELECT 1 FROM meeting_meeting WHERE number='mcp-503-cswg-workshop-status')
 AND NOT EXISTS(SELECT 1 FROM doc_document WHERE name IN ('minutes-mcp-503-cswg-workshop-status-202612032300','slides-mcp-503-cswg-workshop-status-sessa-datatracker','slides-mcp-503-cswg-workshop-status-sessa-ietf-trip-report')),
 'counts',json_build_object('groups',(SELECT count(*) FROM group_group),'meetings',(SELECT count(*) FROM meeting_meeting),'sessions',(SELECT count(*) FROM meeting_session),'documents',(SELECT count(*) FROM doc_document),'associations',(SELECT count(*) FROM meeting_session_materials))
);
ROLLBACK;
