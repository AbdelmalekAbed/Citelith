"""Durable embedding queue, scoped worker capabilities and immutable vector sets."""

from alembic import op

revision = "0008_embedding_worker"
down_revision = "0007_lexical_index"
branch_labels = None
depends_on = None

FUNCTIONS = {
    "embedding_source(uuid,uuid,uuid,uuid)": "",
    "embedding_bind(evidoc.embedding_jobs)": "",
    "embedding_lease(uuid,uuid)": "",
    "embedding_request(uuid,uuid,uuid,uuid,uuid,boolean)": "evidoc_runtime",
    "embedding_cancel(uuid,uuid,uuid,uuid)": "evidoc_runtime",
    "embedding_claim()": "evidoc_worker",
    "embedding_batch(uuid,uuid,integer)": "evidoc_worker",
    "embedding_heartbeat(uuid,uuid,integer)": "evidoc_worker",
    "embedding_finish(uuid,uuid,jsonb)": "evidoc_worker",
    "embedding_fail(uuid,uuid,text)": "evidoc_worker",
    "embedding_signal(text)": "evidoc_worker",
    "embedding_parent_deleted()": "",
}


def upgrade() -> None:
    op.execute("SET LOCAL ROLE evidoc_policy_fn")
    op.execute("GRANT EXECUTE ON FUNCTION evidoc.document_write_ok(uuid) TO evidoc_embedding_fn")
    op.execute("SET LOCAL ROLE evidoc_owner")
    op.execute("""
      GRANT USAGE ON SCHEMA evidoc TO evidoc_worker,evidoc_embedding_fn;
      GRANT USAGE ON SCHEMA extensions TO evidoc_embedding_fn;
      GRANT EXECUTE ON FUNCTION evidoc.context_uuid(text)
        TO evidoc_embedding_fn;
      ALTER TABLE evidoc.document_operations DROP CONSTRAINT document_operations_kind_check;
      ALTER TABLE evidoc.document_operations ADD CONSTRAINT document_operations_kind_check
        CHECK(kind IN ('upload','delete','extract','index','embedding'));
      ALTER TABLE evidoc.chunks ADD CONSTRAINT chunk_embedding_parent
        UNIQUE(workspace_id,document_id,version_id,extraction_id,source_generation,span_id,index_id,id);
      CREATE TABLE evidoc.embedding_jobs(
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),workspace_id uuid NOT NULL,
        document_id uuid NOT NULL,version_id uuid NOT NULL,extraction_id uuid NOT NULL,
        source_generation integer NOT NULL,span_id uuid NOT NULL,index_id uuid NOT NULL,
        profile text NOT NULL DEFAULT 'e5-small-qint8-v1' CHECK(profile='e5-small-qint8-v1'),
        actor_id uuid REFERENCES identity.users(id) ON DELETE RESTRICT,session_id uuid,
        status text NOT NULL DEFAULT 'queued'
          CHECK(status IN ('queued','running','succeeded','failed','cancelled','purged')),
        attempt integer NOT NULL DEFAULT 0 CHECK(attempt BETWEEN 0 AND 3),
        total_chunks integer CHECK(total_chunks BETWEEN 1 AND 1536),
        completed_chunks integer NOT NULL DEFAULT 0 CHECK(completed_chunks BETWEEN 0 AND 1536),
        representation_count integer CHECK(representation_count BETWEEN 1 AND 6144),
        claim_hash bytea,lease_until timestamptz,
        error_code text CHECK(error_code IN ('authority_lost','interrupted','model_unavailable',
          'model_deadline','model_protocol','coverage_limit','capacity','job_deadline','worker_failed')),
        created_at timestamptz NOT NULL DEFAULT statement_timestamp(),
        queued_at timestamptz NOT NULL DEFAULT statement_timestamp(),
        claimed_at timestamptz,heartbeat_at timestamptz,recovered_at timestamptz,
        cancelled_at timestamptz,finished_at timestamptz,
        CHECK((status='running')=(claim_hash IS NOT NULL AND lease_until IS NOT NULL)),
        CHECK(status='purged' OR (actor_id IS NOT NULL AND session_id IS NOT NULL
          AND total_chunks IS NOT NULL AND completed_chunks<=total_chunks)),
        CHECK((status='succeeded')=(representation_count IS NOT NULL)),
        FOREIGN KEY(workspace_id,document_id,version_id,extraction_id,
          source_generation,span_id,index_id)
          REFERENCES evidoc.index_runs(workspace_id,document_id,version_id,extraction_id,
            source_generation,span_id,id) ON DELETE CASCADE,
        UNIQUE(index_id,profile),
        UNIQUE(workspace_id,document_id,version_id,extraction_id,source_generation,span_id,index_id,id)
      );
      CREATE UNIQUE INDEX ix_embedding_one_active ON evidoc.embedding_jobs((status))
        WHERE status='running';
      CREATE INDEX ix_embedding_job_queue ON evidoc.embedding_jobs(queued_at,id)
        WHERE status='queued';
      CREATE TABLE evidoc.embedding_vectors(
        workspace_id uuid NOT NULL,document_id uuid NOT NULL,version_id uuid NOT NULL,
        extraction_id uuid NOT NULL,source_generation integer NOT NULL,span_id uuid NOT NULL,
        index_id uuid NOT NULL,job_id uuid NOT NULL,chunk_id uuid NOT NULL,
        ordinal integer NOT NULL CHECK(ordinal BETWEEN 1 AND 16),
        start_offset integer,end_offset integer,text_sha text,
        embedding extensions.vector(384),
        payload_bytes integer GENERATED ALWAYS AS (
          CASE WHEN embedding IS NULL THEN 0 ELSE 1728 END) STORED,
        PRIMARY KEY(job_id,chunk_id,ordinal),
        FOREIGN KEY(workspace_id,document_id,version_id,extraction_id,source_generation,span_id,
          index_id,job_id) REFERENCES evidoc.embedding_jobs(workspace_id,document_id,version_id,
          extraction_id,source_generation,span_id,index_id,id) ON DELETE CASCADE,
        FOREIGN KEY(workspace_id,document_id,version_id,extraction_id,source_generation,span_id,
          index_id,chunk_id) REFERENCES evidoc.chunks(workspace_id,document_id,version_id,
          extraction_id,source_generation,span_id,index_id,id) ON DELETE CASCADE,
        CHECK((embedding IS NULL AND start_offset IS NULL AND end_offset IS NULL AND text_sha IS
          NULL)
           OR (embedding IS NOT NULL AND start_offset IS NOT NULL AND end_offset IS NOT NULL
             AND text_sha IS NOT NULL AND text_sha ~ '^[0-9a-f]{64}$'
             AND start_offset>=0 AND end_offset>start_offset AND end_offset<=1048576
             AND abs(extensions.vector_norm(embedding)-1.0)<0.0001))
      );
      CREATE INDEX ix_embedding_vector_cleanup ON evidoc.embedding_vectors(workspace_id,version_id);
      CREATE TABLE evidoc.embedding_worker_health(
        id boolean PRIMARY KEY DEFAULT true CHECK(id),
        state text NOT NULL CHECK(state IN ('ready','unavailable','stopped')),
        checked_at timestamptz NOT NULL DEFAULT statement_timestamp()
      );
      GRANT SELECT(id,workspace_id,document_id,version_id,index_id,profile,status,attempt,
        total_chunks,
        completed_chunks,representation_count,error_code,created_at,finished_at)
        ON evidoc.embedding_jobs TO evidoc_runtime;
      GRANT SELECT ON evidoc.embedding_vectors TO evidoc_runtime;
      GRANT SELECT ON evidoc.embedding_worker_health TO evidoc_runtime;
      GRANT SELECT,INSERT,UPDATE ON evidoc.embedding_jobs TO evidoc_embedding_fn;
      GRANT SELECT(payload_bytes),INSERT ON evidoc.embedding_vectors TO evidoc_embedding_fn;
      GRANT INSERT,UPDATE ON evidoc.embedding_worker_health TO evidoc_embedding_fn;
      GRANT SELECT(id) ON evidoc.embedding_worker_health TO evidoc_embedding_fn;
      GRANT SELECT(id,workspace_id,document_id,version_id,status) ON evidoc.embedding_jobs
        TO evidoc_cleanup_fn;
      GRANT UPDATE(actor_id,session_id,status,total_chunks,completed_chunks,representation_count,
        claim_hash,lease_until,error_code,claimed_at,heartbeat_at,recovered_at,cancelled_at)
        ON evidoc.embedding_jobs TO evidoc_cleanup_fn;
      GRANT SELECT(workspace_id,document_id,version_id,payload_bytes)
        ON evidoc.embedding_vectors TO evidoc_cleanup_fn;
      GRANT UPDATE(embedding,start_offset,end_offset,text_sha)
        ON evidoc.embedding_vectors TO evidoc_cleanup_fn;
      GRANT SELECT(id,workspace_id,current_version_id,generation,status)
        ON evidoc.documents TO evidoc_embedding_fn;
      GRANT SELECT(id,workspace_id,document_id,status)
        ON evidoc.document_versions TO evidoc_embedding_fn;
      GRANT SELECT(id,workspace_id,document_id,version_id,extraction_id,source_generation,
        span_id,status,chunk_count) ON evidoc.index_runs TO evidoc_embedding_fn;
      GRANT SELECT(id,workspace_id,index_id,ordinal,body,start_offset,end_offset,status)
        ON evidoc.chunks TO evidoc_embedding_fn;
      GRANT SELECT(id,workspace_id,document_id,version_id,source_generation,status)
        ON evidoc.ingestion_runs TO evidoc_embedding_fn;
      GRANT SELECT(id,workspace_id,document_id,version_id,source_generation,run_id,status)
        ON evidoc.source_spans TO evidoc_embedding_fn;
      CREATE POLICY embedding_extraction ON evidoc.ingestion_runs FOR SELECT TO evidoc_embedding_fn
        USING(EXISTS(SELECT 1 FROM evidoc.index_runs i
          WHERE i.workspace_id=ingestion_runs.workspace_id
          AND i.extraction_id=ingestion_runs.id));
      CREATE POLICY embedding_span ON evidoc.source_spans FOR SELECT TO evidoc_embedding_fn
        USING(EXISTS(SELECT 1 FROM evidoc.index_runs i
          WHERE i.workspace_id=source_spans.workspace_id
          AND i.span_id=source_spans.id));
      GRANT SELECT(workspace_id,actor_id,kind,key,request_hash),
        INSERT(workspace_id,actor_id,kind,key,request_hash,document_id)
        ON evidoc.document_operations TO evidoc_embedding_fn;
      CREATE POLICY embedding_document ON evidoc.documents FOR SELECT TO evidoc_embedding_fn
        USING(workspace_id=evidoc.context_uuid('app.workspace_id')
          AND id::text=current_setting('app.embedding_document',true));
      CREATE POLICY embedding_version ON evidoc.document_versions FOR SELECT TO evidoc_embedding_fn
        USING(workspace_id=evidoc.context_uuid('app.workspace_id')
          AND document_id::text=current_setting('app.embedding_document',true));
      CREATE POLICY embedding_index ON evidoc.index_runs FOR SELECT TO evidoc_embedding_fn
        USING(workspace_id=evidoc.context_uuid('app.workspace_id')
          AND id::text=current_setting('app.embedding_index',true));
      CREATE POLICY embedding_chunk ON evidoc.chunks FOR SELECT TO evidoc_embedding_fn
        USING(workspace_id=evidoc.context_uuid('app.workspace_id')
          AND index_id::text=current_setting('app.embedding_index',true));
      CREATE POLICY embedding_intent ON evidoc.document_operations FOR ALL TO evidoc_embedding_fn
        USING(kind='embedding' AND workspace_id=evidoc.context_uuid('app.workspace_id')
          AND actor_id=evidoc.context_uuid('app.actor_id'))
        WITH CHECK(kind='embedding' AND workspace_id=evidoc.context_uuid('app.workspace_id')
          AND actor_id=evidoc.context_uuid('app.actor_id')
          AND document_id::text=current_setting('app.embedding_document',true));
      ALTER TABLE evidoc.embedding_worker_health ENABLE ROW LEVEL SECURITY;
      ALTER TABLE evidoc.embedding_worker_health FORCE ROW LEVEL SECURITY;
      CREATE POLICY embedding_signal_read ON evidoc.embedding_worker_health FOR SELECT
        TO evidoc_runtime,evidoc_embedding_fn USING(true);
      CREATE POLICY embedding_signal_write ON evidoc.embedding_worker_health FOR ALL
        TO evidoc_embedding_fn USING(true) WITH CHECK(true);
    """)
    for table in ("embedding_jobs", "embedding_vectors"):
        op.execute(f"""
          ALTER TABLE evidoc.{table} ENABLE ROW LEVEL SECURITY;
          ALTER TABLE evidoc.{table} FORCE ROW LEVEL SECURITY;
          CREATE POLICY embedding_helper ON evidoc.{table} FOR ALL TO evidoc_embedding_fn
            USING(true) WITH CHECK(true);
          CREATE POLICY embedding_runtime ON evidoc.{table} FOR SELECT TO evidoc_runtime
            USING(evidoc.index_source_live(workspace_id,document_id,version_id,extraction_id,
                source_generation,span_id) AND EXISTS(SELECT 1 FROM evidoc.index_runs i
                WHERE i.id={table}.index_id AND i.status='succeeded'));
          CREATE POLICY embedding_cleanup_read ON evidoc.{table} FOR SELECT TO evidoc_cleanup_fn
            USING(EXISTS(SELECT 1 FROM evidoc.documents d WHERE
              d.workspace_id={table}.workspace_id AND d.id={table}.document_id
              AND d.status='deleted'));
          CREATE POLICY embedding_cleanup_change ON evidoc.{table} FOR UPDATE TO evidoc_cleanup_fn
            USING(EXISTS(SELECT 1 FROM evidoc.documents d WHERE
              d.workspace_id={table}.workspace_id AND d.id={table}.document_id
              AND d.status='deleted')) WITH CHECK(
              {"status='purged'" if table == "embedding_jobs" else "payload_bytes=0"});
        """)
    op.execute("""
      CREATE POLICY embedding_complete_only ON evidoc.embedding_vectors AS RESTRICTIVE FOR SELECT
        TO evidoc_runtime USING(embedding IS NOT NULL AND EXISTS(SELECT 1 FROM
          evidoc.embedding_jobs j
          WHERE j.id=job_id AND j.status='succeeded'));
      CREATE POLICY embedding_not_purged ON evidoc.embedding_jobs AS RESTRICTIVE FOR SELECT
        TO evidoc_runtime USING(status<>'purged');
    """)
    op.execute("GRANT CREATE ON SCHEMA evidoc TO evidoc_session_fn")
    op.execute("""
      CREATE FUNCTION evidoc.embedding_session_live(sid uuid,uid uuid) RETURNS boolean
      LANGUAGE sql VOLATILE STRICT SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
        SELECT EXISTS(SELECT 1 FROM identity.auth_sessions s JOIN identity.users u ON u.id=s.user_id
          WHERE s.id=sid AND u.id=uid AND s.revoked_at IS NULL
            AND s.expires_at>clock_timestamp() AND u.is_active)
      $$;
      REVOKE ALL ON FUNCTION evidoc.embedding_session_live(uuid,uuid) FROM PUBLIC;
      GRANT EXECUTE ON FUNCTION evidoc.embedding_session_live(uuid,uuid) TO evidoc_embedding_fn;
      ALTER FUNCTION evidoc.embedding_session_live(uuid,uuid) OWNER TO evidoc_session_fn;
      REVOKE CREATE ON SCHEMA evidoc FROM evidoc_session_fn;
    """)
    _functions()
    op.execute("GRANT CREATE ON SCHEMA evidoc TO evidoc_embedding_fn")
    for signature, role in FUNCTIONS.items():
        op.execute(f"REVOKE ALL ON FUNCTION evidoc.{signature} FROM PUBLIC")
        if role:
            op.execute(f"GRANT EXECUTE ON FUNCTION evidoc.{signature} TO {role}")
        op.execute(f"ALTER FUNCTION evidoc.{signature} OWNER TO evidoc_embedding_fn")
    op.execute("REVOKE CREATE ON SCHEMA evidoc FROM evidoc_embedding_fn")


def _functions() -> None:
    op.execute("""
      CREATE FUNCTION evidoc.embedding_source(w uuid,d uuid,v uuid,idx uuid)
      RETURNS record LANGUAGE sql STABLE SET search_path=pg_catalog,pg_temp AS $$
        SELECT i.extraction_id,i.source_generation,i.span_id,i.chunk_count
        FROM evidoc.index_runs i JOIN evidoc.documents doc
          ON doc.workspace_id=i.workspace_id AND doc.id=i.document_id
        JOIN evidoc.document_versions ver ON ver.workspace_id=i.workspace_id
          AND ver.document_id=i.document_id AND ver.id=i.version_id
        JOIN evidoc.ingestion_runs ir ON ir.workspace_id=i.workspace_id
          AND ir.document_id=i.document_id AND ir.version_id=i.version_id
          AND ir.source_generation=i.source_generation AND ir.id=i.extraction_id
        JOIN evidoc.source_spans sp ON sp.workspace_id=i.workspace_id
          AND sp.document_id=i.document_id AND sp.version_id=i.version_id
          AND sp.source_generation=i.source_generation AND sp.id=i.span_id AND sp.run_id=ir.id
        WHERE i.workspace_id=w AND i.document_id=d AND i.version_id=v AND i.id=idx
          AND ir.status='succeeded' AND sp.status='published'
          AND i.status='succeeded' AND doc.status='active' AND doc.current_version_id=v
          AND doc.generation=i.source_generation AND ver.status='stored'
          AND evidoc.document_write_ok(w)
      $$;
      CREATE FUNCTION evidoc.embedding_bind(j evidoc.embedding_jobs) RETURNS boolean
      LANGUAGE plpgsql SET search_path=pg_catalog,pg_temp AS $$
      BEGIN
        IF j.id IS NULL OR NOT coalesce(
          evidoc.embedding_session_live(j.session_id,j.actor_id),false)
          THEN RETURN false; END IF;
        PERFORM set_config('app.actor_id',j.actor_id::text,true);
        PERFORM set_config('app.session_id',j.session_id::text,true);
        PERFORM set_config('app.workspace_id',j.workspace_id::text,true);
        PERFORM set_config('app.access_mode','workspace',true);
        PERFORM set_config('app.embedding_document',j.document_id::text,true);
        PERFORM set_config('app.embedding_index',j.index_id::text,true);
        RETURN EXISTS(SELECT 1 FROM evidoc.embedding_source(j.workspace_id,j.document_id,
          j.version_id,j.index_id) AS s(extraction_id uuid,generation integer,span_id uuid,n
            integer)
          WHERE s.extraction_id=j.extraction_id AND s.generation=j.source_generation
          AND s.span_id=j.span_id AND s.n=j.total_chunks);
      END $$;
      CREATE FUNCTION evidoc.embedding_lease(jid uuid,token uuid) RETURNS evidoc.embedding_jobs
      LANGUAGE plpgsql SET search_path=pg_catalog,pg_temp AS $$
      DECLARE j evidoc.embedding_jobs;
      BEGIN
        SELECT * INTO j FROM evidoc.embedding_jobs WHERE id=jid AND status='running'
          AND claim_hash=sha256(uuid_send(token)) AND lease_until>clock_timestamp() FOR UPDATE;
        RETURN j;
      END $$;
      CREATE FUNCTION evidoc.embedding_request(w uuid,d uuid,v uuid,idx uuid,k uuid,retry boolean)
      RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
      DECLARE j evidoc.embedding_jobs; src record; fingerprint text; prior text;
      BEGIN
        IF w IS DISTINCT FROM evidoc.context_uuid('app.workspace_id')
          OR current_setting('app.access_mode',true) IS DISTINCT FROM 'workspace'
          OR evidoc.document_write_ok(w) IS DISTINCT FROM true THEN
          RAISE EXCEPTION 'Embedding write denied' USING ERRCODE='42501'; END IF;
        PERFORM pg_advisory_xact_lock(hashtextextended(d::text,42));
        PERFORM pg_advisory_xact_lock(881009,1);
        PERFORM set_config('app.embedding_document',d::text,true);
        PERFORM set_config('app.embedding_index',idx::text,true);
        SELECT * INTO src FROM evidoc.embedding_source(w,d,v,idx)
          AS s(extraction_id uuid,generation integer,span_id uuid,n integer);
        IF NOT FOUND THEN RAISE EXCEPTION 'Source unavailable' USING ERRCODE='P0002'; END IF;
        fingerprint:=encode(sha256(convert_to(idx::text||':'||retry::text,'UTF8')),'hex');
        SELECT request_hash INTO prior FROM evidoc.document_operations WHERE workspace_id=w
          AND actor_id=evidoc.context_uuid('app.actor_id') AND kind='embedding' AND key=k;
        SELECT * INTO j FROM evidoc.embedding_jobs WHERE index_id=idx FOR UPDATE;
        IF FOUND AND prior=fingerprint THEN RETURN j.id; END IF;
        IF prior IS NOT NULL THEN RAISE EXCEPTION 'Conflicting intent' USING ERRCODE='23505'; END
          IF;
        IF retry AND (j.id IS NULL OR j.status NOT IN ('failed','cancelled') OR j.attempt>=3)
          THEN RAISE EXCEPTION 'Cannot retry' USING ERRCODE='23505'; END IF;
        IF retry OR j.id IS NULL THEN
          IF (SELECT count(*) FROM evidoc.embedding_jobs WHERE status IN ('queued','running'))>=16
            OR (SELECT count(*) FROM evidoc.embedding_jobs WHERE workspace_id=w
                  AND status IN ('queued','running'))>=4
            OR (j.id IS NULL AND (SELECT count(*) FROM evidoc.embedding_jobs
                  WHERE status<>'purged')>=512) THEN
            RAISE EXCEPTION 'Queue capacity' USING ERRCODE='54000'; END IF;
        END IF;
        IF retry THEN
          UPDATE evidoc.embedding_jobs SET status='queued',queued_at=clock_timestamp(),
            actor_id=evidoc.context_uuid('app.actor_id'),session_id=evidoc.context_uuid('app.session_id'),
            completed_chunks=0,error_code=NULL,finished_at=NULL,cancelled_at=NULL,claimed_at=NULL,
            heartbeat_at=NULL WHERE id=j.id;
        ELSIF j.id IS NULL THEN
          INSERT INTO evidoc.embedding_jobs(workspace_id,document_id,version_id,extraction_id,
            source_generation,span_id,index_id,actor_id,session_id,total_chunks)
          VALUES(w,d,v,src.extraction_id,src.generation,src.span_id,idx,
              evidoc.context_uuid('app.actor_id'),evidoc.context_uuid('app.session_id'),src.n)
          RETURNING id INTO j.id;
        END IF;
        INSERT INTO evidoc.document_operations(workspace_id,actor_id,kind,key,
          request_hash,document_id)
          VALUES(w,evidoc.context_uuid('app.actor_id'),'embedding',k,fingerprint,d);
        RETURN j.id;
      END $$;
      CREATE FUNCTION evidoc.embedding_cancel(w uuid,d uuid,v uuid,idx uuid) RETURNS boolean
      LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
      BEGIN
        IF w IS DISTINCT FROM evidoc.context_uuid('app.workspace_id')
          OR current_setting('app.access_mode',true) IS DISTINCT FROM 'workspace'
          OR evidoc.document_write_ok(w) IS DISTINCT FROM true THEN
          RAISE EXCEPTION 'Embedding write denied' USING ERRCODE='42501'; END IF;
        PERFORM pg_advisory_xact_lock(hashtextextended(d::text,42));
        PERFORM set_config('app.embedding_document',d::text,true);
        PERFORM set_config('app.embedding_index',idx::text,true);
        IF NOT EXISTS(SELECT 1 FROM evidoc.embedding_source(w,d,v,idx)
          AS s(extraction_id uuid,generation integer,span_id uuid,n integer)) THEN
          RAISE EXCEPTION 'Source unavailable' USING ERRCODE='P0002'; END IF;
        UPDATE evidoc.embedding_jobs SET status='cancelled',claim_hash=NULL,lease_until=NULL,
          cancelled_at=clock_timestamp(),finished_at=clock_timestamp()
          WHERE workspace_id=w AND document_id=d AND version_id=v AND index_id=idx
            AND status IN ('queued','running');
        RETURN FOUND;
      END $$;
      CREATE FUNCTION evidoc.embedding_claim() RETURNS TABLE(job_id uuid,token uuid,n integer)
      LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
      DECLARE j evidoc.embedding_jobs; fresh uuid;
      BEGIN
        PERFORM pg_advisory_xact_lock(881009,1);
        UPDATE evidoc.embedding_jobs SET status=CASE WHEN attempt>=3 THEN 'failed' ELSE 'queued'
          END,
          claim_hash=NULL,lease_until=NULL,queued_at=clock_timestamp(),completed_chunks=0,
          recovered_at=clock_timestamp(),error_code=CASE WHEN attempt>=3 THEN 'interrupted' END,
          finished_at=CASE WHEN attempt>=3 THEN clock_timestamp() END
          WHERE status='running' AND lease_until<=clock_timestamp();
        IF EXISTS(SELECT 1 FROM evidoc.embedding_jobs WHERE status='running') THEN RETURN; END IF;
        SELECT * INTO j FROM evidoc.embedding_jobs WHERE status='queued'
          ORDER BY queued_at,id FOR UPDATE SKIP LOCKED LIMIT 1;
        IF j.id IS NULL THEN RETURN; END IF;
        IF NOT evidoc.embedding_bind(j) THEN
          UPDATE evidoc.embedding_jobs SET status='failed',error_code='authority_lost',
            finished_at=clock_timestamp() WHERE id=j.id;
          RETURN;
        END IF;
        fresh:=gen_random_uuid();
        UPDATE evidoc.embedding_jobs SET status='running',claim_hash=sha256(uuid_send(fresh)),
          lease_until=clock_timestamp()+interval '35 seconds',claimed_at=clock_timestamp(),
          heartbeat_at=clock_timestamp(),attempt=attempt+1,error_code=NULL WHERE id=j.id;
        RETURN QUERY SELECT j.id,fresh,j.total_chunks;
      END $$;
      CREATE FUNCTION evidoc.embedding_batch(jid uuid,token uuid,cursor_ordinal integer)
      RETURNS TABLE(chunk_id uuid,ordinal integer,source_start integer,source_end integer,body text)
      LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
      DECLARE j evidoc.embedding_jobs; doc uuid;
      BEGIN
        SELECT document_id INTO doc FROM evidoc.embedding_jobs WHERE id=jid AND status='running'
          AND claim_hash=sha256(uuid_send(token)) AND lease_until>clock_timestamp();
        IF NOT FOUND THEN RETURN; END IF;
        PERFORM pg_advisory_xact_lock_shared(hashtextextended(doc::text,42));
        j:=evidoc.embedding_lease(jid,token);
        IF NOT evidoc.embedding_bind(j) OR cursor_ordinal<>j.completed_chunks THEN RETURN; END IF;
        RETURN QUERY SELECT c.id,c.ordinal,c.start_offset,c.end_offset,c.body
          FROM evidoc.chunks c WHERE c.workspace_id=j.workspace_id AND c.index_id=j.index_id
            AND c.status='published' AND c.ordinal>cursor_ordinal ORDER BY c.ordinal LIMIT 8;
        IF j.lease_until<=clock_timestamp() OR NOT evidoc.embedding_bind(j) THEN
          RAISE EXCEPTION 'Embedding authority changed' USING ERRCODE='42501'; END IF;
      END $$;
      CREATE FUNCTION evidoc.embedding_heartbeat(jid uuid,token uuid,progress integer)
      RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
      DECLARE j evidoc.embedding_jobs;
      BEGIN
        j:=evidoc.embedding_lease(jid,token);
        IF NOT evidoc.embedding_bind(j) OR progress NOT BETWEEN j.completed_chunks AND
            least(j.completed_chunks+8,j.total_chunks) THEN RETURN false; END IF;
        UPDATE evidoc.embedding_jobs SET completed_chunks=progress,heartbeat_at=clock_timestamp(),
          lease_until=least(clock_timestamp()+interval '35 seconds',claimed_at+interval '330
            seconds')
          WHERE id=j.id;
        RETURN FOUND;
      END $$;
      CREATE FUNCTION evidoc.embedding_fail(jid uuid,token uuid,code text)
      RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
      DECLARE j evidoc.embedding_jobs;
      BEGIN
        j:=evidoc.embedding_lease(jid,token);
        IF j.id IS NULL THEN RETURN false; END IF;
        UPDATE evidoc.embedding_jobs SET status='failed',claim_hash=NULL,lease_until=NULL,
          finished_at=clock_timestamp(),error_code=CASE WHEN code IN ('authority_lost',
            'interrupted','model_unavailable','model_deadline','model_protocol','coverage_limit',
            'capacity','job_deadline') THEN code ELSE 'worker_failed' END WHERE id=j.id;
        RETURN FOUND;
      END $$;
      CREATE FUNCTION evidoc.embedding_signal(s text) RETURNS void
      LANGUAGE sql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
        INSERT INTO evidoc.embedding_worker_health(id,state) VALUES(true,s)
          ON CONFLICT(id) DO UPDATE SET state=s,checked_at=clock_timestamp()
      $$;
      CREATE FUNCTION evidoc.embedding_parent_deleted() RETURNS trigger
      LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
      BEGIN
        UPDATE evidoc.embedding_jobs SET status='cancelled',claim_hash=NULL,lease_until=NULL,
          cancelled_at=clock_timestamp(),finished_at=clock_timestamp(),error_code=NULL
          WHERE workspace_id=NEW.workspace_id AND document_id=NEW.id
            AND status IN ('queued','running');
        RETURN NULL;
      END $$;
      CREATE TRIGGER embedding_cancel_on_delete AFTER UPDATE OF status ON evidoc.documents
        FOR EACH ROW WHEN (NEW.status='deleted' AND OLD.status<>NEW.status)
        EXECUTE FUNCTION evidoc.embedding_parent_deleted();
    """)
    _finish()


def _finish() -> None:
    op.execute("""
      CREATE FUNCTION evidoc.embedding_finish(jid uuid,token uuid,payload jsonb)
      RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
      DECLARE j evidoc.embedding_jobs; doc uuid; n integer; covered integer; valid boolean;
      BEGIN
        SELECT document_id INTO doc FROM evidoc.embedding_jobs WHERE id=jid AND status='running'
          AND claim_hash=sha256(uuid_send(token)) AND lease_until>clock_timestamp();
        IF NOT FOUND THEN RETURN false; END IF;
        PERFORM pg_advisory_xact_lock(hashtextextended(doc::text,42));
        j:=evidoc.embedding_lease(jid,token);
        IF NOT evidoc.embedding_bind(j) OR j.completed_chunks<>j.total_chunks THEN RETURN false;
          END IF;
        IF jsonb_typeof(payload)<>'array' OR pg_column_size(payload)>41943040 THEN
          RAISE EXCEPTION 'Invalid publication' USING ERRCODE='23514'; END IF;
        n:=jsonb_array_length(payload);
        IF n NOT BETWEEN 1 AND 6144 THEN
          RAISE EXCEPTION 'Invalid publication' USING ERRCODE='23514'; END IF;
        PERFORM pg_advisory_xact_lock(881009,2);
        IF (SELECT coalesce(sum(payload_bytes),0) FROM evidoc.embedding_vectors)+n*1728>67108864
          THEN RAISE EXCEPTION 'Embedding storage capacity' USING ERRCODE='54000'; END IF;
        WITH ranges AS (
          SELECT p.*,row_number() OVER(PARTITION BY chunk ORDER BY ord) AS seq,
            lag(hi) OVER(PARTITION BY chunk ORDER BY ord) AS last_end,
            max(hi) OVER(PARTITION BY chunk) AS end_max
          FROM jsonb_to_recordset(payload) p(chunk uuid,ord integer,lo integer,hi integer,
            sha text,vec text)
        )
        SELECT count(DISTINCT c.id),bool_and(coalesce(c.id IS NOT NULL AND
          r.ord=r.seq AND r.ord BETWEEN 1 AND 16 AND r.hi>r.lo AND
          r.lo=coalesce(r.last_end,c.start_offset) AND r.end_max=c.end_offset AND
          r.lo>=c.start_offset AND r.hi<=c.end_offset AND r.vec IS NOT NULL AND
          r.sha=encode(sha256(convert_to(substring(c.body FROM r.lo-c.start_offset+1
            FOR greatest(r.hi-r.lo,0)),'UTF8')),'hex'),false))
        INTO covered,valid FROM ranges r LEFT JOIN evidoc.chunks c ON c.id=r.chunk
          AND c.index_id=j.index_id AND c.workspace_id=j.workspace_id AND c.status='published';
        IF covered<>j.total_chunks OR valid IS DISTINCT FROM true THEN
          RAISE EXCEPTION 'Incomplete coverage' USING ERRCODE='23514'; END IF;
        INSERT INTO evidoc.embedding_vectors(workspace_id,document_id,version_id,extraction_id,
          source_generation,span_id,index_id,job_id,chunk_id,ordinal,start_offset,end_offset,text_sha,
          embedding)
        SELECT j.workspace_id,j.document_id,j.version_id,j.extraction_id,j.source_generation,
          j.span_id,j.index_id,j.id,p.chunk,p.ord,p.lo,p.hi,p.sha,
          CAST(p.vec AS extensions.vector(384))
        FROM jsonb_to_recordset(payload) p(chunk uuid,ord integer,lo integer,hi integer,sha
          text,vec text);
        -- Recheck after SQL work. An exception rolls both the vectors and status back.
        IF j.lease_until<=clock_timestamp() OR NOT evidoc.embedding_bind(j) THEN
          RAISE EXCEPTION 'Embedding authority changed' USING ERRCODE='42501'; END IF;
        UPDATE evidoc.embedding_jobs SET status='succeeded',claim_hash=NULL,lease_until=NULL,
          representation_count=n,finished_at=clock_timestamp() WHERE id=j.id;
        RETURN true;
      END $$;
    """)


def downgrade() -> None:
    op.execute("DROP TRIGGER embedding_cancel_on_delete ON evidoc.documents")
    op.execute("SET LOCAL ROLE evidoc_session_fn")
    op.execute("DROP FUNCTION evidoc.embedding_session_live(uuid,uuid)")
    op.execute("SET LOCAL ROLE evidoc_embedding_fn")
    for signature in reversed(FUNCTIONS):
        op.execute(f"DROP FUNCTION evidoc.{signature}")
    op.execute("SET LOCAL ROLE evidoc_owner")
    for relation, policy in (
        ("documents", "embedding_document"),
        ("document_versions", "embedding_version"),
        ("index_runs", "embedding_index"),
        ("chunks", "embedding_chunk"),
        ("document_operations", "embedding_intent"),
        ("ingestion_runs", "embedding_extraction"),
        ("source_spans", "embedding_span"),
    ):
        op.execute(f"DROP POLICY {policy} ON evidoc.{relation}")
        op.execute(f"REVOKE ALL PRIVILEGES ON evidoc.{relation} FROM evidoc_embedding_fn")
    op.execute("""
      DROP TABLE evidoc.embedding_vectors,evidoc.embedding_jobs,evidoc.embedding_worker_health;
      ALTER TABLE evidoc.chunks DROP CONSTRAINT chunk_embedding_parent;
      ALTER TABLE evidoc.document_operations DROP CONSTRAINT document_operations_kind_check;
      ALTER TABLE evidoc.document_operations ADD CONSTRAINT document_operations_kind_check
        CHECK(kind IN ('upload','delete','extract','index'));
      REVOKE USAGE ON SCHEMA evidoc FROM evidoc_worker,evidoc_embedding_fn;
      REVOKE USAGE ON SCHEMA extensions FROM evidoc_embedding_fn;
      REVOKE EXECUTE ON FUNCTION evidoc.context_uuid(text)
        FROM evidoc_embedding_fn;
    """)
    op.execute("SET LOCAL ROLE evidoc_policy_fn")
    op.execute("REVOKE EXECUTE ON FUNCTION evidoc.document_write_ok(uuid) FROM evidoc_embedding_fn")
    op.execute("SET LOCAL ROLE evidoc_owner")
