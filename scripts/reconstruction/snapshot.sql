BEGIN READ ONLY;
SET LOCAL search_path = datatracker,django,public;
SELECT json_build_object(
 'counts',json_build_object('groups',(SELECT count(*) FROM group_group),'meetings',(SELECT count(*) FROM meeting_meeting),'sessions',(SELECT count(*) FROM meeting_session),'documents',(SELECT count(*) FROM doc_document),'associations',(SELECT count(*) FROM meeting_session_materials)),
 'documents',(SELECT json_agg(json_build_object('name',d.name,'type',d.type_id,'rev',d.rev,'owner',g.acronym,'filename',d.uploaded_filename) ORDER BY d.name) FROM doc_document d JOIN group_group g ON g.id=d.group_id WHERE d.id BETWEEN 900000101 AND 900000103),
 'associations',(SELECT json_agg(json_build_object('document',d.name,'meeting',m.number,'group',g.acronym,'purpose',s.purpose_id,'revision',sp.rev,'order',sp."order") ORDER BY sp."order") FROM meeting_session_materials sp JOIN doc_document d ON d.id=sp.document_id JOIN meeting_session s ON s.id=sp.session_id JOIN meeting_meeting m ON m.id=s.meeting_id JOIN group_group g ON g.id=s.group_id WHERE sp.id BETWEEN 900000101 AND 900000103)
);
ROLLBACK;
