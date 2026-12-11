"""Immutable extraction-bound chunks and native lexical indexing with forced RLS."""

from alembic import op

revision = "0007_lexical_index"
down_revision = "0006_binary_sources"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(r"""
      ALTER TABLE evidoc.source_spans ADD CONSTRAINT uq_span_index_parent
        UNIQUE(workspace_id,document_id,version_id,run_id,source_generation,id);
      ALTER TABLE evidoc.document_operations DROP CONSTRAINT document_operations_kind_check;
      ALTER TABLE evidoc.document_operations ADD CONSTRAINT document_operations_kind_check
        CHECK(kind IN ('upload','delete','extract','index'));
      CREATE TABLE evidoc.index_runs(
        id uuid PRIMARY KEY,workspace_id uuid NOT NULL,document_id uuid NOT NULL,
        version_id uuid NOT NULL,extraction_id uuid NOT NULL,source_generation integer NOT NULL,
        span_id uuid NOT NULL,profile_name text NOT NULL DEFAULT 'evidoc-lexical'
          CHECK(profile_name='evidoc-lexical'),
        profile_version text NOT NULL DEFAULT '1.0.0' CHECK(profile_version='1.0.0'),
        config_sha text NOT NULL DEFAULT
          '715c629254447ff246c656a013ee027c8b0f8507d20264291754466e0fe16fd9'
          CHECK(config_sha='715c629254447ff246c656a013ee027c8b0f8507d20264291754466e0fe16fd9'),
        initiated_by uuid NOT NULL REFERENCES identity.users(id),
        last_attempt_by uuid NOT NULL REFERENCES identity.users(id),
        status text NOT NULL DEFAULT 'running'
          CHECK(status IN ('running','failed','succeeded','purged')),
        attempt integer NOT NULL DEFAULT 1 CHECK(attempt BETWEEN 1 AND 3),attempt_token uuid,
        input_sha text CHECK(input_sha ~ '^[0-9a-f]{64}$'),
        output_sha text CHECK(output_sha ~ '^[0-9a-f]{64}$'),
        chunk_count integer CHECK(chunk_count BETWEEN 1 AND 1536),
        error_code text CHECK(error_code IN ('processing_error','resource_limit','cancelled',
          'interrupted','deadline')),
        started_at timestamptz NOT NULL DEFAULT statement_timestamp(),
        finished_at timestamptz,
        FOREIGN KEY(workspace_id,document_id,version_id,extraction_id,source_generation,span_id)
          REFERENCES evidoc.source_spans(workspace_id,document_id,version_id,run_id,
            source_generation,id) ON DELETE CASCADE,
        UNIQUE(workspace_id,span_id,config_sha),
        UNIQUE(workspace_id,document_id,version_id,extraction_id,source_generation,span_id,id),
        CHECK((status='running')=(attempt_token IS NOT NULL)),
        CHECK(status='purged' OR input_sha IS NOT NULL),
        CHECK((status='succeeded')=(output_sha IS NOT NULL AND chunk_count IS NOT NULL)),
        CHECK(status<>'purged' OR (input_sha IS NULL AND output_sha IS NULL
          AND chunk_count IS NULL AND error_code IS NULL))
      );
      CREATE TABLE evidoc.chunks(
        id uuid PRIMARY KEY,workspace_id uuid NOT NULL,document_id uuid NOT NULL,
        version_id uuid NOT NULL,extraction_id uuid NOT NULL,source_generation integer NOT NULL,
        span_id uuid NOT NULL,index_id uuid NOT NULL,ordinal integer NOT NULL
          CHECK(ordinal BETWEEN 1 AND 1536),
        status text NOT NULL DEFAULT 'published' CHECK(status IN ('published','purged')),
        start_offset integer,end_offset integer,body text,sha256 text,
        terms tsvector GENERATED ALWAYS AS (
          to_tsvector('pg_catalog.english'::regconfig,body)) STORED,
        payload_bytes integer GENERATED ALWAYS AS (
          CASE WHEN body IS NULL THEN 0 ELSE octet_length(body)+
            octet_length(to_tsvector('pg_catalog.english'::regconfig,body)::text)+128 END) STORED,
        FOREIGN KEY(workspace_id,document_id,version_id,extraction_id,source_generation,span_id,
          index_id) REFERENCES evidoc.index_runs(workspace_id,document_id,version_id,
          extraction_id,source_generation,span_id,id) ON DELETE CASCADE,
        UNIQUE(workspace_id,index_id,ordinal),
        CHECK((status='published' AND body IS NOT NULL AND length(body) BETWEEN 1 AND 1000
          AND body !~ '^\s*$' AND octet_length(body)<=4000
          AND start_offset>=0 AND end_offset<=1048576 AND end_offset>start_offset
          AND end_offset-start_offset=length(body) AND sha256 ~ '^[0-9a-f]{64}$'
          AND start_offset IS NOT NULL AND end_offset IS NOT NULL AND sha256 IS NOT NULL)
          OR (status='purged' AND body IS NULL AND start_offset IS NULL AND end_offset IS NULL
            AND sha256 IS NULL))
      );
      CREATE INDEX ix_chunks_terms ON evidoc.chunks USING gin(terms);
      CREATE INDEX ix_chunks_workspace ON evidoc.chunks(workspace_id,index_id);
      CREATE INDEX ix_index_source ON evidoc.index_runs(workspace_id,document_id,version_id);
      CREATE FUNCTION evidoc.index_source_live(w uuid,d uuid,v uuid,r uuid,g integer,s uuid)
      RETURNS boolean LANGUAGE sql STABLE SECURITY INVOKER
      SET search_path=pg_catalog,pg_temp AS $$
        SELECT evidoc.extraction_source_live(w,d,v,g) AND EXISTS(
          SELECT 1 FROM evidoc.source_spans sp JOIN evidoc.ingestion_runs ir
          ON ir.workspace_id=sp.workspace_id AND ir.id=sp.run_id
          WHERE sp.workspace_id=w AND sp.document_id=d AND sp.version_id=v
            AND sp.run_id=r AND sp.source_generation=g AND sp.id=s
            AND sp.status='published' AND ir.status='succeeded')
      $$;
      REVOKE ALL ON FUNCTION evidoc.index_source_live(uuid,uuid,uuid,uuid,integer,uuid) FROM PUBLIC;
      GRANT EXECUTE ON FUNCTION evidoc.index_source_live(uuid,uuid,uuid,uuid,integer,uuid)
        TO evidoc_runtime;
      GRANT SELECT ON evidoc.index_runs,evidoc.chunks TO evidoc_runtime;
      GRANT INSERT(id,workspace_id,document_id,version_id,extraction_id,source_generation,span_id,
        initiated_by,last_attempt_by,attempt_token,input_sha) ON evidoc.index_runs TO
        evidoc_runtime;
      GRANT UPDATE(status,attempt,attempt_token,last_attempt_by,started_at,finished_at,
        output_sha,chunk_count,error_code) ON evidoc.index_runs TO evidoc_runtime;
      GRANT INSERT(id,workspace_id,document_id,version_id,extraction_id,source_generation,span_id,
        index_id,ordinal,start_offset,end_offset,body,sha256) ON evidoc.chunks TO evidoc_runtime;
      GRANT SELECT(id,workspace_id,document_id,version_id,status,started_at,finished_at)
        ON evidoc.index_runs TO evidoc_cleanup_fn;
      GRANT SELECT(id,workspace_id,document_id,version_id,status,payload_bytes)
        ON evidoc.chunks TO evidoc_cleanup_fn;
      GRANT UPDATE(status,attempt_token,finished_at,error_code,input_sha,output_sha,chunk_count)
        ON evidoc.index_runs TO evidoc_cleanup_fn;
      GRANT UPDATE(status,start_offset,end_offset,body,sha256) ON evidoc.chunks TO
        evidoc_cleanup_fn;
    """)
    for table in ("index_runs", "chunks"):
        op.execute(f"ALTER TABLE evidoc.{table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE evidoc.{table} FORCE ROW LEVEL SECURITY")
        op.execute(
            f"CREATE POLICY source_guard ON evidoc.{table} AS RESTRICTIVE FOR ALL "
            "TO evidoc_runtime "
            "USING(evidoc.index_source_live(workspace_id,document_id,version_id,extraction_id,"
            "source_generation,span_id)) "
            "WITH CHECK(evidoc.index_source_live(workspace_id,document_id,"
            "version_id,extraction_id,source_generation,span_id))"
        )
        op.execute(
            f"CREATE POLICY cleanup_read ON evidoc.{table} FOR SELECT "
            "TO evidoc_cleanup_fn USING(true)"
        )
        extra = (
            " OR (status='running' AND started_at<statement_timestamp()-interval '60 seconds')"
            if table == "index_runs"
            else ""
        )
        op.execute(
            f"CREATE POLICY cleanup_update ON evidoc.{table} FOR UPDATE TO evidoc_cleanup_fn "
            "USING(EXISTS(SELECT 1 FROM evidoc.documents d WHERE d.workspace_id="
            f"{table}.workspace_id AND d.id={table}.document_id AND d.status='deleted')"
            f"{extra}) WITH CHECK(status IN ('purged','failed'))"
        )
    op.execute(r"""
      CREATE POLICY index_read ON evidoc.index_runs FOR SELECT TO evidoc_runtime
        USING(status<>'purged');
      CREATE POLICY index_insert ON evidoc.index_runs FOR INSERT TO evidoc_runtime
        WITH CHECK(status='running' AND evidoc.document_write_ok(workspace_id)
          AND initiated_by=evidoc.context_uuid('app.actor_id')
          AND last_attempt_by=evidoc.context_uuid('app.actor_id')
          AND input_sha=(SELECT ir.output_sha FROM evidoc.ingestion_runs ir
            WHERE ir.workspace_id=index_runs.workspace_id AND ir.id=index_runs.extraction_id));
      CREATE POLICY index_update ON evidoc.index_runs FOR UPDATE TO evidoc_runtime
        USING(status IN ('running','failed') AND evidoc.document_write_ok(workspace_id))
        WITH CHECK(status IN ('running','failed','succeeded') AND
          evidoc.document_write_ok(workspace_id));
      CREATE POLICY chunk_read ON evidoc.chunks FOR SELECT TO evidoc_runtime
        USING(status='published' AND EXISTS(SELECT 1 FROM evidoc.index_runs ir
          WHERE ir.workspace_id=chunks.workspace_id AND ir.id=chunks.index_id
            AND ir.status='succeeded'));
      CREATE POLICY chunk_insert ON evidoc.chunks FOR INSERT TO evidoc_runtime
        WITH CHECK(status='published' AND evidoc.document_write_ok(workspace_id) AND EXISTS(
          SELECT 1 FROM evidoc.index_runs ir WHERE ir.workspace_id=chunks.workspace_id
            AND ir.id=chunks.index_id AND ir.status='running'));
      CREATE FUNCTION evidoc.index_transition() RETURNS trigger LANGUAGE plpgsql SECURITY INVOKER
      SET search_path=pg_catalog,pg_temp AS $$
      BEGIN
        IF TG_TABLE_NAME='chunks' THEN
          IF current_user<>'evidoc_cleanup_fn' OR OLD.status<>'published' OR NEW.status<>'purged'
            OR (to_jsonb(OLD)-ARRAY['status','start_offset','end_offset','body','sha256','terms',
              'payload_bytes']) IS DISTINCT FROM (to_jsonb(NEW)-ARRAY['status','start_offset',
              'end_offset','body','sha256','terms','payload_bytes']) THEN
            RAISE EXCEPTION 'Immutable chunk' USING ERRCODE='23514'; END IF;
        ELSE
          IF (to_jsonb(OLD)-ARRAY['status','attempt','attempt_token','last_attempt_by','started_at',
            'finished_at','input_sha','output_sha','chunk_count','error_code']) IS DISTINCT FROM
            (to_jsonb(NEW)-ARRAY['status','attempt','attempt_token','last_attempt_by','started_at',
            'finished_at','input_sha','output_sha','chunk_count','error_code']) THEN
            RAISE EXCEPTION 'Immutable indexing provenance' USING ERRCODE='23514'; END IF;
          IF NEW.status='purged' AND current_user='evidoc_cleanup_fn' AND EXISTS(
            SELECT 1 FROM evidoc.documents d WHERE d.workspace_id=OLD.workspace_id
              AND d.id=OLD.document_id AND d.status='deleted') THEN RETURN NEW; END IF;
          IF OLD.status IN ('succeeded','purged') OR OLD.input_sha<>NEW.input_sha
            OR NOT ((OLD.status='running' AND NEW.status IN ('failed','succeeded')) OR
              (OLD.status IN ('running','failed') AND NEW.status='running'
                AND NEW.attempt=OLD.attempt+1)) THEN
            RAISE EXCEPTION 'Invalid indexing transition' USING ERRCODE='23514'; END IF;
        END IF;
        RETURN NEW;
      END $$;
      REVOKE ALL ON FUNCTION evidoc.index_transition() FROM PUBLIC;
      CREATE TRIGGER index_immutable BEFORE UPDATE ON evidoc.index_runs
        FOR EACH ROW EXECUTE FUNCTION evidoc.index_transition();
      CREATE TRIGGER chunk_immutable BEFORE UPDATE ON evidoc.chunks
        FOR EACH ROW EXECUTE FUNCTION evidoc.index_transition();
      CREATE FUNCTION evidoc.index_complete() RETURNS trigger LANGUAGE plpgsql SECURITY INVOKER
      SET search_path=pg_catalog,pg_temp AS $$
      DECLARE n integer; maximum integer; minimum integer; valid boolean; digest text;
      BEGIN
        IF NEW.status='succeeded' THEN
          SELECT count(*),min(ch.ordinal),max(ch.ordinal),bool_and(
            substring(sp.canonical_text FROM ch.start_offset+1 FOR ch.end_offset-ch.start_offset)
              =ch.body AND encode(sha256(convert_to(ch.body,'UTF8')),'hex')=ch.sha256),
            encode(sha256(convert_to(string_agg(ch.sha256,',' ORDER BY ch.ordinal),'UTF8')),'hex')
          INTO n,minimum,maximum,valid,digest
          FROM evidoc.chunks ch JOIN evidoc.source_spans sp ON sp.workspace_id=ch.workspace_id
            AND sp.id=ch.span_id WHERE ch.workspace_id=NEW.workspace_id AND ch.index_id=NEW.id
            AND ch.status='published';
          IF n<>NEW.chunk_count OR minimum<>1 OR maximum<>n OR NOT coalesce(valid,false)
            OR digest IS DISTINCT FROM NEW.output_sha THEN
            RAISE EXCEPTION 'Incomplete index' USING ERRCODE='23514'; END IF;
        END IF;
        RETURN NULL;
      END $$;
      REVOKE ALL ON FUNCTION evidoc.index_complete() FROM PUBLIC;
      CREATE CONSTRAINT TRIGGER index_complete AFTER UPDATE ON evidoc.index_runs
        DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION evidoc.index_complete();
      CREATE FUNCTION evidoc.index_capacity() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER
      SET search_path=pg_catalog,pg_temp AS $$
      BEGIN
        PERFORM pg_advisory_xact_lock(11824002);
        IF (SELECT count(*) FROM evidoc.index_runs WHERE status<>'purged')>256 OR
          (SELECT coalesce(sum(payload_bytes),0) FROM evidoc.chunks)>67108864 THEN
          RAISE EXCEPTION 'Index capacity reached' USING ERRCODE='54000'; END IF;
        RETURN NULL;
      END $$;
      REVOKE ALL ON FUNCTION evidoc.index_capacity() FROM PUBLIC;
      CREATE TRIGGER index_capacity AFTER INSERT ON evidoc.index_runs
        FOR EACH ROW EXECUTE FUNCTION evidoc.index_capacity();
      CREATE TRIGGER chunk_capacity AFTER INSERT ON evidoc.chunks
        FOR EACH ROW EXECUTE FUNCTION evidoc.index_capacity();
      GRANT CREATE ON SCHEMA evidoc TO evidoc_cleanup_fn;
      ALTER FUNCTION evidoc.index_capacity() OWNER TO evidoc_cleanup_fn;
      REVOKE CREATE ON SCHEMA evidoc FROM evidoc_cleanup_fn;
    """)


def downgrade() -> None:
    op.execute("DROP TABLE evidoc.chunks,evidoc.index_runs")
    op.execute("DROP FUNCTION evidoc.index_transition(),evidoc.index_complete()")
    op.execute("DROP FUNCTION evidoc.index_source_live(uuid,uuid,uuid,uuid,integer,uuid)")
    op.execute("SET LOCAL ROLE evidoc_cleanup_fn")
    op.execute("DROP FUNCTION evidoc.index_capacity()")
    op.execute("SET LOCAL ROLE evidoc_owner")
    op.execute("ALTER TABLE evidoc.source_spans DROP CONSTRAINT uq_span_index_parent")
    op.execute(
        "ALTER TABLE evidoc.document_operations DROP CONSTRAINT document_operations_kind_check"
    )
    op.execute(
        "ALTER TABLE evidoc.document_operations ADD CONSTRAINT document_operations_kind_check "
        "CHECK(kind IN ('upload','delete','extract'))"
    )
