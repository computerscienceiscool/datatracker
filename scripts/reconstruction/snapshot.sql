BEGIN READ ONLY;
SET LOCAL search_path = datatracker,django,public;
WITH scoped AS (
 SELECT sp.document_id, sp.rev, sp."order", m.number, g.acronym, s.purpose_id
 FROM meeting_session_materials sp
 JOIN meeting_session s ON s.id=sp.session_id
 JOIN meeting_meeting m ON m.id=s.meeting_id
 JOIN group_group g ON g.id=s.group_id
 WHERE m.number='mcp-503-cswg-workshop-status' AND g.acronym='cswg'
)
SELECT json_build_object(
 'counts',json_build_object('groups',(SELECT count(*) FROM group_group),'meetings',(SELECT count(*) FROM meeting_meeting),'sessions',(SELECT count(*) FROM meeting_session),'documents',(SELECT count(*) FROM doc_document),'associations',(SELECT count(*) FROM meeting_session_materials)),
 'documents',(SELECT json_agg(json_build_object('name',d.name,'type',d.type_id,'rev',d.rev,'owner',g.acronym,'filename',d.uploaded_filename) ORDER BY d.name) FROM doc_document d JOIN group_group g ON g.id=d.group_id WHERE d.id IN (SELECT document_id FROM scoped)),
 'associations',(SELECT json_agg(json_build_object('document',d.name,'meeting',s.number,'group',s.acronym,'purpose',s.purpose_id,'revision',s.rev,'order',s."order") ORDER BY s."order") FROM scoped s JOIN doc_document d ON d.id=s.document_id)
);
ROLLBACK;
