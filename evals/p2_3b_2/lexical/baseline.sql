WITH query AS (SELECT plainto_tsquery('pg_catalog.english',:query) AS q)
SELECT ch.id,ch.document_id,ch.version_id,ch.extraction_id,ch.index_id,ch.ordinal,
 ch.start_offset,ch.end_offset,ch.body,ch.sha256,ch.span_id,ch.source_generation,
 ts_rank_cd(ch.terms,query.q,32) AS score,v.original_filename,v.content_type,
 sp.canonical_starts,sp.byte_starts,sp.byte_ends,sp.format_locators,ir.char_count
FROM evidoc.chunks ch JOIN evidoc.index_runs idx
 ON idx.workspace_id=ch.workspace_id AND idx.id=ch.index_id
JOIN evidoc.source_spans sp ON sp.workspace_id=ch.workspace_id AND sp.id=ch.span_id
JOIN evidoc.ingestion_runs ir ON ir.workspace_id=ch.workspace_id AND ir.id=ch.extraction_id
JOIN evidoc.document_versions v ON v.workspace_id=ch.workspace_id AND v.id=ch.version_id
JOIN evidoc.documents d ON d.workspace_id=ch.workspace_id AND d.id=ch.document_id
CROSS JOIN query
WHERE ch.workspace_id=:w AND idx.status='succeeded' AND idx.config_sha=:config
 AND ch.status='published' AND ir.status='succeeded' AND sp.status='published'
 AND d.status='active' AND d.current_version_id=ch.version_id AND v.status='stored'
 AND d.generation=ch.source_generation AND ch.terms @@ query.q AND numnode(query.q)>0
ORDER BY score DESC,ch.document_id,ch.ordinal,ch.id LIMIT :limit
