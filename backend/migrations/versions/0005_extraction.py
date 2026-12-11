"""Bounded deterministic runs/compact line spans, atomic publication and parent denial."""

from alembic import op

revision = "0005_extraction"
down_revision = "0004_documents"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
      ALTER TABLE evidoc.document_operations DROP CONSTRAINT document_operations_kind_check;
      ALTER TABLE evidoc.document_operations ADD CONSTRAINT document_operations_kind_check
        CHECK(kind IN ('upload','delete','extract'));
      CREATE TABLE evidoc.ingestion_runs (
        id uuid PRIMARY KEY,workspace_id uuid NOT NULL,document_id uuid NOT NULL,
        version_id uuid NOT NULL,source_generation integer NOT NULL CHECK(source_generation>0),
        extractor_name text NOT NULL DEFAULT 'evidoc-text' CHECK(extractor_name='evidoc-text'),
        extractor_version text NOT NULL DEFAULT '1.0.0' CHECK(extractor_version='1.0.0'),
        config_sha text NOT NULL DEFAULT
          'd7b3c43233205bf9c7f49a67d634dbb3ca02e1820f763c28e2ef77805829e135'
          CHECK(config_sha='d7b3c43233205bf9c7f49a67d634dbb3ca02e1820f763c28e2ef77805829e135'),
        initiated_by uuid NOT NULL REFERENCES identity.users(id) ON DELETE RESTRICT,
        last_attempt_by uuid NOT NULL REFERENCES identity.users(id) ON DELETE RESTRICT,
        status text NOT NULL DEFAULT 'running'
          CHECK(status IN ('running','succeeded','failed','purged')),
        attempt integer NOT NULL DEFAULT 1 CHECK(attempt BETWEEN 1 AND 3),
        attempt_token uuid,input_sha text CHECK(input_sha ~ '^[0-9a-f]{64}$'),
        output_sha text CHECK(output_sha ~ '^[0-9a-f]{64}$'),
        char_count integer CHECK(char_count BETWEEN 0 AND 1048576),
        line_count integer CHECK(line_count BETWEEN 1 AND 4096),
        error_code text CHECK(error_code IN
          ('processing_error','resource_limit','invalid_text','invalid_source','deadline',
           'interrupted','cancelled','empty_text')),
        created_at timestamptz NOT NULL DEFAULT statement_timestamp(),
        started_at timestamptz NOT NULL DEFAULT statement_timestamp(),finished_at timestamptz,
        FOREIGN KEY(workspace_id,document_id,version_id)
          REFERENCES evidoc.document_versions(workspace_id,document_id,id) ON DELETE CASCADE,
        UNIQUE(workspace_id,version_id,extractor_name,extractor_version,config_sha),
        UNIQUE(workspace_id,document_id,version_id,id,source_generation),
        CHECK((status='running')=(attempt_token IS NOT NULL)),
        CHECK(status='purged' OR input_sha IS NOT NULL),
        CHECK((status='succeeded')=(output_sha IS NOT NULL AND char_count IS NOT NULL
          AND line_count IS NOT NULL)),
        CHECK(status<>'purged' OR (input_sha IS NULL AND output_sha IS NULL AND
          char_count IS NULL AND line_count IS NULL AND error_code IS NULL))
      );
      CREATE TABLE evidoc.source_spans (
        id uuid PRIMARY KEY,workspace_id uuid NOT NULL,document_id uuid NOT NULL,
        version_id uuid NOT NULL,run_id uuid NOT NULL UNIQUE,source_generation integer NOT NULL,
        status text NOT NULL DEFAULT 'published' CHECK(status IN ('published','purged')),
        canonical_text text,canonical_starts integer[],byte_starts integer[],byte_ends integer[],
        payload_bytes integer GENERATED ALWAYS AS (CASE WHEN status='purged' THEN 0 ELSE
          octet_length(canonical_text)+12*cardinality(canonical_starts)+96 END) STORED,
        FOREIGN KEY(workspace_id,document_id,version_id,run_id,source_generation)
          REFERENCES evidoc.ingestion_runs(workspace_id,document_id,version_id,id,source_generation)
          ON DELETE CASCADE,
        CHECK(status='purged' OR (canonical_text IS NOT NULL AND canonical_starts IS NOT NULL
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
            length(replace(canonical_text,E'\\n',''))+1)),
        CHECK(status<>'purged' OR (canonical_text IS NULL AND canonical_starts IS NULL
          AND byte_starts IS NULL AND byte_ends IS NULL))
      );
      CREATE INDEX ix_runs_source ON evidoc.ingestion_runs(workspace_id,document_id,version_id);
      CREATE FUNCTION evidoc.extraction_source_live(w uuid,d uuid,v uuid,g integer)
      RETURNS boolean LANGUAGE sql STABLE SECURITY INVOKER
      SET search_path=pg_catalog,pg_temp AS $$
        SELECT current_setting('app.access_mode',true)='workspace' AND
          w=evidoc.context_uuid('app.workspace_id') AND evidoc.membership_ok(w) AND EXISTS(
          SELECT 1 FROM evidoc.documents doc JOIN evidoc.document_versions ver
          ON ver.workspace_id=doc.workspace_id AND ver.document_id=doc.id
          AND ver.id=doc.current_version_id WHERE doc.workspace_id=w AND doc.id=d
          AND ver.id=v AND doc.status='active' AND ver.status='stored' AND doc.generation=g)
      $$;
      REVOKE ALL ON FUNCTION evidoc.extraction_source_live(uuid,uuid,uuid,integer) FROM PUBLIC;
      GRANT EXECUTE ON FUNCTION evidoc.extraction_source_live(uuid,uuid,uuid,integer)
        TO evidoc_runtime;
      GRANT SELECT ON evidoc.ingestion_runs,evidoc.source_spans TO evidoc_runtime;
      GRANT INSERT(id,workspace_id,document_id,version_id,source_generation,initiated_by,
        last_attempt_by,attempt_token,input_sha) ON evidoc.ingestion_runs TO evidoc_runtime;
      GRANT UPDATE(status,attempt,attempt_token,last_attempt_by,started_at,finished_at,
        output_sha,char_count,line_count,error_code) ON evidoc.ingestion_runs TO evidoc_runtime;
      GRANT INSERT(id,workspace_id,document_id,version_id,run_id,source_generation,
        canonical_text,canonical_starts,byte_starts,byte_ends)
        ON evidoc.source_spans TO evidoc_runtime;
      GRANT SELECT(id,workspace_id,document_id,version_id,source_generation,status,attempt,
        started_at,finished_at) ON evidoc.ingestion_runs TO evidoc_cleanup_fn;
      GRANT SELECT(id,workspace_id,document_id,version_id,run_id,status,payload_bytes)
        ON evidoc.source_spans TO evidoc_cleanup_fn;
      GRANT UPDATE(status,attempt_token,finished_at,error_code,input_sha,output_sha,
        char_count,line_count) ON evidoc.ingestion_runs TO evidoc_cleanup_fn;
      GRANT UPDATE(status,canonical_text,canonical_starts,byte_starts,byte_ends)
        ON evidoc.source_spans TO evidoc_cleanup_fn;
    """)
    for table in ("ingestion_runs", "source_spans"):
        op.execute(f"ALTER TABLE evidoc.{table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE evidoc.{table} FORCE ROW LEVEL SECURITY")
        op.execute(
            f"CREATE POLICY extraction_guard ON evidoc.{table} AS RESTRICTIVE FOR ALL "
            "TO evidoc_runtime USING(evidoc.extraction_source_live(workspace_id,document_id,"
            "version_id,source_generation)) WITH CHECK(evidoc.extraction_source_live("
            "workspace_id,document_id,version_id,source_generation))"
        )
        op.execute(
            f"CREATE POLICY cleanup_read ON evidoc.{table} FOR SELECT TO evidoc_cleanup_fn "
            "USING(true)"
        )
    op.execute("""
      CREATE POLICY run_read ON evidoc.ingestion_runs FOR SELECT TO evidoc_runtime
        USING(status<>'purged');
      CREATE POLICY run_insert ON evidoc.ingestion_runs FOR INSERT TO evidoc_runtime
        WITH CHECK(evidoc.document_write_ok(workspace_id) AND status='running' AND
          initiated_by=evidoc.context_uuid('app.actor_id') AND
          last_attempt_by=evidoc.context_uuid('app.actor_id') AND input_sha=(
          SELECT sha256 FROM evidoc.document_versions WHERE workspace_id=ingestion_runs.workspace_id
          AND id=ingestion_runs.version_id AND document_id=ingestion_runs.document_id));
      CREATE POLICY run_update ON evidoc.ingestion_runs FOR UPDATE TO evidoc_runtime
        USING(status IN ('running','failed') AND evidoc.document_write_ok(workspace_id))
        WITH CHECK(status IN ('running','failed','succeeded') AND
          evidoc.document_write_ok(workspace_id));
      CREATE POLICY span_read ON evidoc.source_spans FOR SELECT TO evidoc_runtime
        USING(status='published' AND EXISTS(SELECT 1 FROM evidoc.ingestion_runs r
          WHERE r.id=source_spans.run_id AND r.workspace_id=source_spans.workspace_id
          AND r.status='succeeded'));
      CREATE POLICY span_insert ON evidoc.source_spans FOR INSERT TO evidoc_runtime
        WITH CHECK(status='published' AND evidoc.document_write_ok(workspace_id) AND
          EXISTS(SELECT 1 FROM evidoc.ingestion_runs r WHERE r.id=source_spans.run_id
          AND r.workspace_id=source_spans.workspace_id AND r.status='running'));
      CREATE POLICY cleanup_update ON evidoc.ingestion_runs FOR UPDATE TO evidoc_cleanup_fn
        USING(EXISTS(SELECT 1 FROM evidoc.documents d
          WHERE d.workspace_id=ingestion_runs.workspace_id
          AND d.id=ingestion_runs.document_id AND d.status='deleted') OR
          (status='running' AND started_at<statement_timestamp()-interval '60 seconds'))
        WITH CHECK(status IN ('failed','purged'));
      CREATE POLICY cleanup_update ON evidoc.source_spans FOR UPDATE TO evidoc_cleanup_fn
        USING(EXISTS(SELECT 1 FROM evidoc.documents d WHERE d.workspace_id=source_spans.workspace_id
          AND d.id=source_spans.document_id AND d.status='deleted')) WITH CHECK(status='purged');
      CREATE FUNCTION evidoc.extraction_transition() RETURNS trigger LANGUAGE plpgsql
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
      REVOKE ALL ON FUNCTION evidoc.extraction_transition() FROM PUBLIC;
      CREATE TRIGGER extraction_immutable BEFORE UPDATE ON evidoc.ingestion_runs FOR EACH ROW
        EXECUTE FUNCTION evidoc.extraction_transition();
      CREATE TRIGGER span_immutable BEFORE UPDATE ON evidoc.source_spans FOR EACH ROW
        EXECUTE FUNCTION evidoc.extraction_transition();
      CREATE FUNCTION evidoc.extraction_capacity() RETURNS trigger LANGUAGE plpgsql
      SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
      BEGIN
        PERFORM pg_advisory_xact_lock(11824001);
        IF (SELECT count(id) FROM evidoc.ingestion_runs WHERE status<>'purged')>256 OR
           (SELECT coalesce(sum(payload_bytes),0) FROM evidoc.source_spans)>33554432 THEN
          RAISE EXCEPTION 'Extraction capacity reached' USING ERRCODE='54000'; END IF;
        RETURN NULL;
      END $$;
      REVOKE ALL ON FUNCTION evidoc.extraction_capacity() FROM PUBLIC;
      CREATE TRIGGER extraction_capacity AFTER INSERT ON evidoc.ingestion_runs FOR EACH ROW
        EXECUTE FUNCTION evidoc.extraction_capacity();
      CREATE TRIGGER extraction_capacity AFTER INSERT ON evidoc.source_spans FOR EACH ROW
        EXECUTE FUNCTION evidoc.extraction_capacity();
      GRANT CREATE ON SCHEMA evidoc TO evidoc_cleanup_fn;
      ALTER FUNCTION evidoc.extraction_capacity() OWNER TO evidoc_cleanup_fn;
      REVOKE CREATE ON SCHEMA evidoc FROM evidoc_cleanup_fn;
      CREATE FUNCTION evidoc.extraction_complete() RETURNS trigger LANGUAGE plpgsql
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
      REVOKE ALL ON FUNCTION evidoc.extraction_complete() FROM PUBLIC;
      CREATE CONSTRAINT TRIGGER extraction_complete AFTER UPDATE ON evidoc.ingestion_runs
        DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION evidoc.extraction_complete();
      CREATE FUNCTION evidoc.extraction_source_fault(w uuid,d uuid,v uuid) RETURNS void
      LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
      BEGIN
        IF current_setting('app.access_mode',true)='workspace' AND
          w=evidoc.context_uuid('app.workspace_id') AND evidoc.document_write_ok(w) THEN
          PERFORM pg_advisory_xact_lock(hashtextextended(d::text,42));
          UPDATE evidoc.document_versions SET status='missing',updated_at=statement_timestamp()
            WHERE workspace_id=w AND document_id=d AND id=v AND status='stored';
        END IF;
      END $$;
      REVOKE ALL ON FUNCTION evidoc.extraction_source_fault(uuid,uuid,uuid) FROM PUBLIC;
      GRANT EXECUTE ON FUNCTION evidoc.extraction_source_fault(uuid,uuid,uuid) TO evidoc_runtime;
      GRANT CREATE ON SCHEMA evidoc TO evidoc_cleanup_fn;
      ALTER FUNCTION evidoc.extraction_source_fault(uuid,uuid,uuid) OWNER TO evidoc_cleanup_fn;
      REVOKE CREATE ON SCHEMA evidoc FROM evidoc_cleanup_fn;
    """)


def downgrade() -> None:
    # Only the recorded empty disposable fixture is downgraded during verification.
    op.execute("SET LOCAL ROLE evidoc_cleanup_fn")
    op.execute("DROP FUNCTION evidoc.extraction_source_fault(uuid,uuid,uuid)")
    op.execute("SET LOCAL ROLE evidoc_owner")
    op.execute("DROP TABLE evidoc.source_spans,evidoc.ingestion_runs")
    op.execute("DROP FUNCTION evidoc.extraction_transition(),evidoc.extraction_complete()")
    op.execute("DROP FUNCTION evidoc.extraction_source_live(uuid,uuid,uuid,integer)")
    op.execute("SET LOCAL ROLE evidoc_cleanup_fn")
    op.execute("DROP FUNCTION evidoc.extraction_capacity()")
    op.execute("SET LOCAL ROLE evidoc_owner")
    op.execute(
        "ALTER TABLE evidoc.document_operations DROP CONSTRAINT document_operations_kind_check"
    )
    op.execute(
        "ALTER TABLE evidoc.document_operations ADD CONSTRAINT document_operations_kind_check "
        "CHECK(kind IN ('upload','delete'))"
    )
