"""Add format-specific binary locators while preserving the original line profile."""

from alembic import op

revision = "0006_binary_sources"
down_revision = "0005_extraction"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(r"""
      ALTER TABLE evidoc.document_versions DROP CONSTRAINT document_versions_content_type_check,
        ADD CONSTRAINT document_versions_content_type_check
        CHECK(content_type IN ('text/plain','text/markdown','application/pdf',
          'application/vnd.openxmlformats-officedocument.wordprocessingml.document'));
      ALTER TABLE evidoc.ingestion_runs DROP CONSTRAINT ingestion_runs_extractor_name_check,
        DROP CONSTRAINT ingestion_runs_config_sha_check,
        DROP CONSTRAINT ingestion_runs_error_code_check,
        ADD CONSTRAINT ingestion_runs_profile_check CHECK(
          (extractor_name='evidoc-text' AND
            config_sha='d7b3c43233205bf9c7f49a67d634dbb3ca02e1820f763c28e2ef77805829e135') OR
          (extractor_name='evidoc-pdf' AND
            config_sha='2c89da8ee92a795a218c7acaf891046c70b4b9c0fa713b6b466a32ff6fcb0efa') OR
          (extractor_name='evidoc-docx' AND
            config_sha='58a7e52d2275c159bcf65b1a86d6bd346c8008dcab8ab530afcf767365ffbe2b')),
        ADD CONSTRAINT ingestion_runs_error_code_check CHECK(error_code IN (
          'processing_error','resource_limit','invalid_text','invalid_source','deadline',
          'interrupted','cancelled','empty_text','encrypted_binary','malformed_binary',
          'unsupported_structure','pdf_text_coverage','parser_failed','parser_unavailable',
          'parser_deadline'));
      GRANT INSERT(extractor_name,config_sha) ON evidoc.ingestion_runs TO evidoc_runtime;
      CREATE POLICY run_format_guard ON evidoc.ingestion_runs AS RESTRICTIVE FOR INSERT
        TO evidoc_runtime WITH CHECK(EXISTS(
          SELECT 1 FROM evidoc.document_versions v WHERE v.workspace_id=ingestion_runs.workspace_id
            AND v.document_id=ingestion_runs.document_id AND v.id=ingestion_runs.version_id
            AND ingestion_runs.extractor_name=CASE v.content_type
              WHEN 'application/pdf' THEN 'evidoc-pdf'
              WHEN 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
                THEN 'evidoc-docx'
              ELSE 'evidoc-text' END));
      ALTER TABLE evidoc.source_spans ADD COLUMN format_locators jsonb,
        DROP CONSTRAINT source_spans_check,
        ADD CONSTRAINT source_spans_check CHECK(
          CASE WHEN format_locators IS NULL THEN (
            status='purged' OR (canonical_text IS NOT NULL
          AND canonical_starts IS NOT NULL
          AND byte_starts IS NOT NULL AND byte_ends IS NOT NULL
          AND length(canonical_text)<=1048576 AND octet_length(canonical_text)<=2097152
          AND cardinality(canonical_starts) BETWEEN 1 AND 4096
          AND cardinality(canonical_starts)=cardinality(byte_starts)
          AND cardinality(byte_starts)=cardinality(byte_ends)
          AND canonical_starts[1]=0 AND byte_starts[1] IN (0,3)
          AND array_position(canonical_starts,NULL) IS NULL
          AND array_position(byte_starts,NULL) IS NULL AND array_position(byte_ends,NULL) IS NULL
          AND 0<=ALL(canonical_starts) AND 1048576>=ALL(canonical_starts)
          AND 0<=ALL(byte_starts) AND 2097152>=ALL(byte_starts)
          AND 0<=ALL(byte_ends) AND 2097152>=ALL(byte_ends)
          AND cardinality(canonical_starts)=length(canonical_text)-
            length(replace(canonical_text,E'\n',''))+1))
          ELSE status='published' AND canonical_text IS NOT NULL
            AND length(canonical_text) BETWEEN 1 AND 1048576
            AND octet_length(canonical_text)<=2097152
            AND canonical_starts IS NULL AND byte_starts IS NULL AND byte_ends IS NULL
            AND jsonb_typeof(format_locators)='array'
            AND octet_length(format_locators::text)<=196608 END);
      ALTER TABLE evidoc.source_spans ALTER COLUMN payload_bytes SET EXPRESSION AS (
        CASE WHEN status='purged' THEN 0
          ELSE octet_length(canonical_text)+96+
            coalesce(12*cardinality(canonical_starts),octet_length(format_locators::text)) END);
      GRANT INSERT(format_locators) ON evidoc.source_spans TO evidoc_runtime;
      GRANT UPDATE(format_locators) ON evidoc.source_spans TO evidoc_cleanup_fn;

      CREATE FUNCTION evidoc.valid_format_locations(locators jsonb, profile text, chars integer)
      RETURNS boolean LANGUAGE plpgsql IMMUTABLE STRICT SECURITY INVOKER
      SET search_path=pg_catalog,pg_temp AS $$
      DECLARE item jsonb; kind text; fields text[]; field text; n integer := 0;
        cursor_pos integer := 0; previous integer[] := ARRAY[]::integer[]; coords integer[];
      BEGIN
        IF jsonb_typeof(locators)<>'array' THEN RETURN false; END IF;
        IF jsonb_array_length(locators) NOT BETWEEN 1 AND 1024 THEN RETURN false; END IF;
        FOR item IN SELECT value FROM jsonb_array_elements(locators) LOOP
          n := n+1;
          IF jsonb_typeof(item)<>'object' THEN RETURN false; END IF;
          kind := item->>'kind';
          IF profile='evidoc-pdf' AND kind='page' AND n<=128 THEN
            fields := ARRAY['page'];
          ELSIF profile='evidoc-docx' AND kind IN ('paragraph','heading') THEN
            fields := ARRAY['block','paragraph'];
          ELSIF profile='evidoc-docx' AND kind='cell' THEN
            fields := ARRAY['block','table','row','cell','paragraph'];
          ELSE RETURN false; END IF;
          IF item-ARRAY['kind','start','end']-fields<>'{}'::jsonb THEN RETURN false; END IF;
          FOREACH field IN ARRAY fields || ARRAY['start','end'] LOOP
            IF jsonb_typeof(item->field) IS DISTINCT FROM 'number'
              OR (item->>field) !~ '^(0|[1-9][0-9]{0,6})$' THEN RETURN false; END IF;
          END LOOP;
          coords := ARRAY(SELECT (item->>k)::integer FROM unnest(fields) k);
          IF 1>ANY(coords) OR 50000<ANY(coords) OR coords<=previous
            OR (profile='evidoc-pdf' AND coords[1]<>n)
            OR (item->>'start')::integer<>cursor_pos
            OR (item->>'end')::integer<cursor_pos THEN RETURN false; END IF;
          previous := coords;
          cursor_pos := (item->>'end')::integer;
        END LOOP;
        RETURN cursor_pos=chars;
      END $$;
      REVOKE ALL ON FUNCTION evidoc.valid_format_locations(jsonb,text,integer) FROM PUBLIC;
      GRANT EXECUTE ON FUNCTION evidoc.valid_format_locations(jsonb,text,integer) TO evidoc_runtime;
      CREATE OR REPLACE FUNCTION evidoc.extraction_transition() RETURNS trigger LANGUAGE plpgsql
      SECURITY INVOKER SET search_path=pg_catalog,pg_temp AS $$
      BEGIN
        IF TG_TABLE_NAME='source_spans' THEN
          IF current_user<>'evidoc_cleanup_fn' OR OLD.status<>'published' OR NEW.status<>'purged'
            OR (to_jsonb(OLD)-ARRAY['status','canonical_text','canonical_starts','byte_starts',
              'byte_ends','format_locators','payload_bytes']) IS DISTINCT FROM
              (to_jsonb(NEW)-ARRAY['status','canonical_text','canonical_starts','byte_starts',
              'byte_ends','format_locators','payload_bytes']) THEN
            RAISE EXCEPTION 'Immutable source span' USING ERRCODE='23514'; END IF;
        ELSE
          IF (to_jsonb(OLD)-ARRAY['status','attempt','attempt_token','last_attempt_by','started_at',
            'finished_at','input_sha','output_sha','char_count','line_count','error_code'])
            IS DISTINCT FROM (to_jsonb(NEW)-ARRAY['status','attempt','attempt_token',
            'last_attempt_by','started_at','finished_at','input_sha','output_sha','char_count',
            'line_count','error_code']) THEN
            RAISE EXCEPTION 'Immutable extraction provenance' USING ERRCODE='23514'; END IF;
          IF NEW.status='purged' AND current_user='evidoc_cleanup_fn' THEN
            IF NOT EXISTS(SELECT 1 FROM evidoc.documents d WHERE d.workspace_id=OLD.workspace_id
              AND d.id=OLD.document_id AND d.status='deleted') THEN
              RAISE EXCEPTION 'Only deleted sources can be purged' USING ERRCODE='23514'; END IF;
            RETURN NEW;
          END IF;
          IF OLD.status='succeeded' OR OLD.status='purged' OR OLD.input_sha<>NEW.input_sha OR
             NOT ((OLD.status='running' AND NEW.status IN ('failed','succeeded')) OR
               (OLD.status IN ('running','failed') AND NEW.status='running' AND
                 NEW.attempt=OLD.attempt+1)) THEN
            RAISE EXCEPTION 'Invalid extraction transition' USING ERRCODE='23514'; END IF;
        END IF;
        RETURN NEW;
      END $$;
      CREATE OR REPLACE FUNCTION evidoc.extraction_complete() RETURNS trigger LANGUAGE plpgsql
      SECURITY INVOKER SET search_path=pg_catalog,pg_temp AS $$
      BEGIN
        IF NEW.status='succeeded' AND NOT EXISTS(SELECT 1 FROM evidoc.source_spans s
          WHERE s.workspace_id=NEW.workspace_id AND s.run_id=NEW.id AND s.status='published'
          AND length(s.canonical_text)=NEW.char_count AND
          ((NEW.extractor_name='evidoc-text' AND s.format_locators IS NULL
              AND cardinality(s.canonical_starts)=NEW.line_count) OR
            (NEW.extractor_name<>'evidoc-text' AND s.format_locators IS NOT NULL
              AND evidoc.valid_format_locations(s.format_locators,NEW.extractor_name,NEW.char_count)
              AND jsonb_array_length(s.format_locators)=NEW.line_count)) AND
          encode(sha256(convert_to(s.canonical_text,'UTF8')),'hex')=NEW.output_sha) THEN
          RAISE EXCEPTION 'Incomplete extraction' USING ERRCODE='23514'; END IF;
        RETURN NULL;
      END $$;
    """)


def downgrade() -> None:
    op.execute(r"""
      DROP POLICY run_format_guard ON evidoc.ingestion_runs;
      REVOKE INSERT(extractor_name,config_sha) ON evidoc.ingestion_runs FROM evidoc_runtime;
      ALTER TABLE evidoc.ingestion_runs DROP CONSTRAINT ingestion_runs_profile_check,
        DROP CONSTRAINT ingestion_runs_error_code_check,
        ADD CONSTRAINT ingestion_runs_extractor_name_check CHECK(extractor_name='evidoc-text'),
        ADD CONSTRAINT ingestion_runs_config_sha_check CHECK(
          config_sha='d7b3c43233205bf9c7f49a67d634dbb3ca02e1820f763c28e2ef77805829e135'),
        ADD CONSTRAINT ingestion_runs_error_code_check CHECK(error_code IN
          ('processing_error','resource_limit','invalid_text','invalid_source','deadline',
           'interrupted','cancelled','empty_text'));
      ALTER TABLE evidoc.document_versions DROP CONSTRAINT document_versions_content_type_check,
        ADD CONSTRAINT document_versions_content_type_check
        CHECK(content_type IN ('text/plain','text/markdown'));
      ALTER TABLE evidoc.source_spans ALTER COLUMN payload_bytes SET EXPRESSION AS (
        CASE WHEN status='purged' THEN 0
          ELSE octet_length(canonical_text)+12*cardinality(canonical_starts)+96 END);
      ALTER TABLE evidoc.source_spans DROP CONSTRAINT source_spans_check,
        DROP COLUMN format_locators,
        ADD CONSTRAINT source_spans_check CHECK(status='purged' OR (canonical_text IS NOT NULL
          AND canonical_starts IS NOT NULL
          AND byte_starts IS NOT NULL AND byte_ends IS NOT NULL
          AND length(canonical_text)<=1048576 AND octet_length(canonical_text)<=2097152
          AND cardinality(canonical_starts) BETWEEN 1 AND 4096
          AND cardinality(canonical_starts)=cardinality(byte_starts)
          AND cardinality(byte_starts)=cardinality(byte_ends)
          AND canonical_starts[1]=0 AND byte_starts[1] IN (0,3)
          AND array_position(canonical_starts,NULL) IS NULL
          AND array_position(byte_starts,NULL) IS NULL AND array_position(byte_ends,NULL) IS NULL
          AND 0<=ALL(canonical_starts) AND 1048576>=ALL(canonical_starts)
          AND 0<=ALL(byte_starts) AND 2097152>=ALL(byte_starts)
          AND 0<=ALL(byte_ends) AND 2097152>=ALL(byte_ends)
          AND cardinality(canonical_starts)=length(canonical_text)-
            length(replace(canonical_text,E'\n',''))+1));
      CREATE OR REPLACE FUNCTION evidoc.extraction_transition() RETURNS trigger LANGUAGE plpgsql
      SECURITY INVOKER SET search_path=pg_catalog,pg_temp AS $$
      BEGIN
        IF TG_TABLE_NAME='source_spans' THEN
          IF current_user<>'evidoc_cleanup_fn' OR OLD.status<>'published' OR NEW.status<>'purged'
            OR (to_jsonb(OLD)-ARRAY['status','canonical_text','canonical_starts','byte_starts',
              'byte_ends','payload_bytes']) IS DISTINCT FROM
              (to_jsonb(NEW)-ARRAY['status','canonical_text','canonical_starts','byte_starts',
              'byte_ends','payload_bytes']) THEN
            RAISE EXCEPTION 'Immutable source span' USING ERRCODE='23514'; END IF;
        ELSE
          IF (to_jsonb(OLD)-ARRAY['status','attempt','attempt_token','last_attempt_by','started_at',
            'finished_at','input_sha','output_sha','char_count','line_count','error_code'])
            IS DISTINCT FROM (to_jsonb(NEW)-ARRAY['status','attempt','attempt_token',
            'last_attempt_by','started_at','finished_at','input_sha','output_sha','char_count',
            'line_count','error_code']) THEN
            RAISE EXCEPTION 'Immutable extraction provenance' USING ERRCODE='23514'; END IF;
          IF NEW.status='purged' AND current_user='evidoc_cleanup_fn' THEN
            IF NOT EXISTS(SELECT 1 FROM evidoc.documents d WHERE d.workspace_id=OLD.workspace_id
              AND d.id=OLD.document_id AND d.status='deleted') THEN
              RAISE EXCEPTION 'Only deleted sources can be purged' USING ERRCODE='23514'; END IF;
            RETURN NEW;
          END IF;
          IF OLD.status='succeeded' OR OLD.status='purged' OR OLD.input_sha<>NEW.input_sha OR
             NOT ((OLD.status='running' AND NEW.status IN ('failed','succeeded')) OR
               (OLD.status IN ('running','failed') AND NEW.status='running' AND
                 NEW.attempt=OLD.attempt+1)) THEN
            RAISE EXCEPTION 'Invalid extraction transition' USING ERRCODE='23514'; END IF;
        END IF;
        RETURN NEW;
      END $$;
      CREATE OR REPLACE FUNCTION evidoc.extraction_complete() RETURNS trigger LANGUAGE plpgsql
      SECURITY INVOKER SET search_path=pg_catalog,pg_temp AS $$
      BEGIN
        IF NEW.status='succeeded' AND NOT EXISTS(SELECT 1 FROM evidoc.source_spans s
          WHERE s.workspace_id=NEW.workspace_id AND s.run_id=NEW.id AND s.status='published'
          AND length(s.canonical_text)=NEW.char_count AND
          cardinality(s.canonical_starts)=NEW.line_count AND
          encode(sha256(convert_to(s.canonical_text,'UTF8')),'hex')=NEW.output_sha) THEN
          RAISE EXCEPTION 'Incomplete extraction' USING ERRCODE='23514'; END IF;
        RETURN NULL;
      END $$;

      DROP FUNCTION evidoc.valid_format_locations(jsonb,text,integer);
    """)
