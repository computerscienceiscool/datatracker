BEGIN READ ONLY;
SET LOCAL search_path = datatracker,django,public;
SELECT d.name, st.type_id, st.slug
FROM doc_document d
JOIN doc_document_states ds ON ds.document_id=d.id
JOIN doc_state st ON st.id=ds.state_id
WHERE EXISTS (
 SELECT 1 FROM meeting_session_materials sp
 JOIN meeting_session s ON s.id=sp.session_id
 JOIN meeting_meeting m ON m.id=s.meeting_id
 JOIN group_group g ON g.id=s.group_id
 WHERE sp.document_id=d.id AND m.number='mcp-503-cswg-workshop-status' AND g.acronym='cswg'
)
ORDER BY d.name, st.type_id, st.slug;
ROLLBACK;
