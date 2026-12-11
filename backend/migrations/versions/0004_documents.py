"""Private originals, immutable version identities and durable lifecycle operations."""

from alembic import op

revision = "0004_documents"
down_revision = "0003_workspaces"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
      CREATE TABLE evidoc.documents (
        id uuid PRIMARY KEY, workspace_id uuid NOT NULL REFERENCES evidoc.workspaces(id)
          ON DELETE RESTRICT,
        uploaded_by uuid NOT NULL REFERENCES identity.users(id) ON DELETE RESTRICT,
        status text NOT NULL DEFAULT 'receiving'
          CHECK(status IN ('receiving','active','deleted','purged')),
        current_version_id uuid, generation integer NOT NULL DEFAULT 1 CHECK(generation>0),
        created_at timestamptz NOT NULL DEFAULT statement_timestamp(),
        updated_at timestamptz NOT NULL DEFAULT statement_timestamp(),
        deleted_at timestamptz, purged_at timestamptz,
        UNIQUE(workspace_id,id),
        CHECK((status IN ('deleted','purged'))=(deleted_at IS NOT NULL)),
        CHECK((status='purged')=(purged_at IS NOT NULL)),
        CHECK(status<>'active' OR current_version_id IS NOT NULL)
      );
      CREATE TABLE evidoc.document_versions (
        id uuid PRIMARY KEY, workspace_id uuid NOT NULL, document_id uuid NOT NULL,
        ordinal integer NOT NULL DEFAULT 1 CHECK(ordinal>0),
        storage_key uuid UNIQUE, original_filename varchar(160),
        content_type text CHECK(content_type IN ('text/plain','text/markdown')),
        byte_size bigint CHECK(byte_size BETWEEN 1 AND 2097152),
        sha256 text CHECK(sha256 ~ '^[0-9a-f]{64}$'),
        status text NOT NULL DEFAULT 'receiving'
          CHECK(status IN ('receiving','stored','missing','deleted','purged')),
        created_at timestamptz NOT NULL DEFAULT statement_timestamp(),
        updated_at timestamptz NOT NULL DEFAULT statement_timestamp(),
        FOREIGN KEY(workspace_id,document_id) REFERENCES evidoc.documents(workspace_id,id)
          ON DELETE RESTRICT,
        UNIQUE(workspace_id,document_id,id), UNIQUE(document_id,ordinal),
        CHECK((status='purged')=(storage_key IS NULL)),
        CHECK(status='purged' OR (original_filename IS NOT NULL AND content_type IS NOT NULL
          AND byte_size IS NOT NULL AND sha256 IS NOT NULL)),
        CHECK(status<>'purged' OR (original_filename IS NULL AND content_type IS NULL
          AND byte_size IS NULL AND sha256 IS NULL))
      );
      ALTER TABLE evidoc.documents ADD CONSTRAINT fk_document_current_version
        FOREIGN KEY(workspace_id,id,current_version_id)
        REFERENCES evidoc.document_versions(workspace_id,document_id,id)
        DEFERRABLE INITIALLY DEFERRED;
      CREATE UNIQUE INDEX uq_live_workspace_hash ON evidoc.document_versions(workspace_id,sha256)
        WHERE status IN ('receiving','stored','missing');
      CREATE INDEX ix_documents_workspace ON evidoc.documents(workspace_id,status,id);
      CREATE TABLE evidoc.document_operations (
        workspace_id uuid NOT NULL, actor_id uuid NOT NULL REFERENCES identity.users(id)
          ON DELETE RESTRICT,
        kind text NOT NULL CHECK(kind IN ('upload','delete')), key uuid NOT NULL,
        request_hash text CHECK(request_hash ~ '^[0-9a-f]{64}$'), document_id uuid NOT NULL,
        created_at timestamptz NOT NULL DEFAULT statement_timestamp(),
        PRIMARY KEY(workspace_id,actor_id,kind,key),
        FOREIGN KEY(workspace_id,document_id) REFERENCES evidoc.documents(workspace_id,id)
          ON DELETE RESTRICT
      );
      CREATE FUNCTION evidoc.document_write_ok(wid uuid) RETURNS boolean
      LANGUAGE sql STABLE STRICT SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
        SELECT evidoc.membership_ok(wid) AND EXISTS(
          SELECT 1 FROM evidoc.memberships m WHERE m.workspace_id=wid
          AND m.user_id=evidoc.context_uuid('app.actor_id') AND m.is_active
          AND m.role IN ('owner','admin'))
      $$;
      REVOKE ALL ON FUNCTION evidoc.document_write_ok(uuid) FROM PUBLIC;
      GRANT EXECUTE ON FUNCTION evidoc.document_write_ok(uuid) TO evidoc_runtime,evidoc_cleanup_fn;
      GRANT CREATE ON SCHEMA evidoc TO evidoc_policy_fn;
      ALTER FUNCTION evidoc.document_write_ok(uuid) OWNER TO evidoc_policy_fn;
      REVOKE CREATE ON SCHEMA evidoc FROM evidoc_policy_fn;
      CREATE FUNCTION evidoc.document_transition() RETURNS trigger
      LANGUAGE plpgsql SECURITY INVOKER SET search_path=pg_catalog,pg_temp AS $$
      BEGIN
        IF TG_TABLE_NAME='documents' THEN
          IF (to_jsonb(NEW)-ARRAY['status','current_version_id','generation','updated_at',
              'deleted_at','purged_at']) IS DISTINCT FROM
             (to_jsonb(OLD)-ARRAY['status','current_version_id','generation','updated_at',
              'deleted_at','purged_at']) THEN
            RAISE EXCEPTION 'Immutable document provenance' USING ERRCODE='23514';
          END IF;
          IF NOT ((OLD.status='receiving' AND NEW.status IN ('active','deleted')) OR
                  (OLD.status='active' AND NEW.status='deleted') OR
                  (OLD.status='deleted' AND NEW.status='purged')) OR
             NEW.generation<>OLD.generation+(CASE WHEN NEW.status='deleted' THEN 1 ELSE 0 END) OR
             (NEW.status='deleted' AND NEW.deleted_at IS NULL) OR
             (NEW.status='active' AND NEW.current_version_id IS NULL) THEN
            RAISE EXCEPTION 'Invalid document transition' USING ERRCODE='23514';
          END IF;
        ELSE
          IF NEW.status='purged' THEN
            IF current_user<>'evidoc_cleanup_fn' OR OLD.status<>'deleted' OR
               NOT EXISTS(SELECT 1 FROM evidoc.documents d WHERE
                 d.workspace_id=OLD.workspace_id AND d.id=OLD.document_id AND
                 d.status='deleted' AND d.deleted_at IS NOT NULL) OR
               (to_jsonb(NEW)-ARRAY['status','storage_key','original_filename','content_type',
                  'byte_size','sha256','updated_at']) IS DISTINCT FROM
               (to_jsonb(OLD)-ARRAY['status','storage_key','original_filename','content_type',
                  'byte_size','sha256','updated_at']) THEN
              RAISE EXCEPTION 'Invalid version purge' USING ERRCODE='23514';
            END IF;
          ELSIF (to_jsonb(NEW)-ARRAY['status','updated_at']) IS DISTINCT FROM
                (to_jsonb(OLD)-ARRAY['status','updated_at']) OR NOT (
              (OLD.status='receiving' AND NEW.status IN ('stored','deleted')) OR
              (OLD.status IN ('stored','missing') AND NEW.status='deleted') OR
              (OLD.status='stored' AND NEW.status='missing' AND
                current_user='evidoc_cleanup_fn')) THEN
            RAISE EXCEPTION 'Immutable version or invalid transition' USING ERRCODE='23514';
          END IF;
        END IF;
        RETURN NEW;
      END $$;
      REVOKE ALL ON FUNCTION evidoc.document_transition() FROM PUBLIC;
      CREATE TRIGGER document_transition BEFORE UPDATE ON evidoc.documents
        FOR EACH ROW EXECUTE FUNCTION evidoc.document_transition();
      CREATE TRIGGER version_transition BEFORE UPDATE ON evidoc.document_versions
        FOR EACH ROW EXECUTE FUNCTION evidoc.document_transition();
      GRANT SELECT ON evidoc.documents,evidoc.document_versions,evidoc.document_operations
        TO evidoc_runtime;
      GRANT INSERT(id,workspace_id,uploaded_by) ON evidoc.documents TO evidoc_runtime;
      GRANT UPDATE(status,current_version_id,updated_at)
        ON evidoc.documents TO evidoc_runtime;
      GRANT INSERT(id,workspace_id,document_id,storage_key,original_filename,content_type,
        byte_size,sha256) ON evidoc.document_versions TO evidoc_runtime;
      GRANT UPDATE(status,updated_at) ON evidoc.document_versions TO evidoc_runtime;
      GRANT INSERT(workspace_id,actor_id,kind,key,request_hash,document_id,created_at)
        ON evidoc.document_operations TO evidoc_runtime;
      GRANT USAGE ON SCHEMA evidoc TO evidoc_cleanup_fn;
      GRANT SELECT(id,workspace_id,status,current_version_id,generation,created_at,updated_at,
        deleted_at,purged_at) ON evidoc.documents TO evidoc_cleanup_fn;
      GRANT SELECT(id,workspace_id,document_id,storage_key,sha256,byte_size,status,created_at,
        updated_at) ON evidoc.document_versions TO evidoc_cleanup_fn;
      GRANT UPDATE(status,current_version_id,generation,updated_at,deleted_at,purged_at)
        ON evidoc.documents TO evidoc_cleanup_fn;
      GRANT UPDATE(status,storage_key,original_filename,content_type,byte_size,sha256,updated_at)
        ON evidoc.document_versions TO evidoc_cleanup_fn;
      GRANT SELECT,DELETE ON evidoc.document_operations TO evidoc_cleanup_fn;
      GRANT UPDATE(request_hash) ON evidoc.document_operations TO evidoc_cleanup_fn;
    """)
    guard = """current_setting('app.access_mode',true)='workspace' AND
        workspace_id=evidoc.context_uuid('app.workspace_id') AND
        evidoc.membership_ok(workspace_id)"""
    for table in ("documents", "document_versions", "document_operations"):
        op.execute(f"ALTER TABLE evidoc.{table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE evidoc.{table} FORCE ROW LEVEL SECURITY")
        op.execute(
            f"CREATE POLICY document_guard ON evidoc.{table} AS RESTRICTIVE FOR ALL "
            f"TO evidoc_runtime USING({guard}) WITH CHECK({guard})"
        )
        op.execute(
            f"CREATE POLICY document_insert ON evidoc.{table} FOR INSERT TO evidoc_runtime "
            "WITH CHECK(evidoc.document_write_ok(workspace_id) AND "
            + {
                "documents": (
                    "uploaded_by=evidoc.context_uuid('app.actor_id') AND status='receiving'"
                ),
                "document_versions": "status='receiving' AND EXISTS(SELECT 1 "
                "FROM evidoc.documents d "
                "WHERE d.workspace_id=document_versions.workspace_id AND "
                "d.id=document_versions.document_id AND d.status='receiving' AND "
                "d.uploaded_by=evidoc.context_uuid('app.actor_id'))",
                "document_operations": "actor_id=evidoc.context_uuid('app.actor_id')",
            }[table]
            + ")"
        )
    op.execute("""
      CREATE POLICY document_read ON evidoc.documents FOR SELECT TO evidoc_runtime
        USING(status IN ('receiving','active'));
      CREATE POLICY version_read ON evidoc.document_versions FOR SELECT TO evidoc_runtime
        USING(status IN ('receiving','stored','missing') AND EXISTS(
          SELECT 1 FROM evidoc.documents d WHERE d.workspace_id=document_versions.workspace_id
          AND d.id=document_versions.document_id AND d.status IN ('receiving','active')));
      CREATE POLICY operation_read ON evidoc.document_operations FOR SELECT TO evidoc_runtime
        USING(actor_id=evidoc.context_uuid('app.actor_id') AND
          evidoc.document_write_ok(workspace_id));
      CREATE POLICY document_update ON evidoc.documents FOR UPDATE TO evidoc_runtime
        USING(status IN ('receiving','active') AND evidoc.document_write_ok(workspace_id))
        WITH CHECK(status='active' AND evidoc.document_write_ok(workspace_id));
      CREATE POLICY version_update ON evidoc.document_versions FOR UPDATE TO evidoc_runtime
        USING(status IN ('receiving','stored','missing') AND evidoc.document_write_ok(workspace_id))
        WITH CHECK(status='stored' AND evidoc.document_write_ok(workspace_id));
      CREATE POLICY cleanup_read ON evidoc.documents FOR SELECT TO evidoc_cleanup_fn USING(true);
      CREATE POLICY cleanup_read ON evidoc.document_versions FOR SELECT TO evidoc_cleanup_fn
        USING(true);
      CREATE POLICY cleanup_update ON evidoc.documents FOR UPDATE TO evidoc_cleanup_fn
        USING((status='active' AND evidoc.document_write_ok(workspace_id) AND
          workspace_id=evidoc.context_uuid('app.workspace_id') AND
          current_setting('app.access_mode',true)='workspace') OR
          status='deleted' OR (status='receiving' AND
          updated_at < statement_timestamp()-interval '1 hour'))
        WITH CHECK(status IN ('deleted','purged'));
      CREATE POLICY cleanup_update ON evidoc.document_versions FOR UPDATE TO evidoc_cleanup_fn
        USING(status IN ('stored','deleted') OR (status='receiving' AND
          updated_at < statement_timestamp()-interval '1 hour'))
        WITH CHECK(status IN ('missing','deleted','purged'));
      CREATE POLICY cleanup_read ON evidoc.document_operations FOR SELECT TO evidoc_cleanup_fn
        USING(true);
      CREATE POLICY cleanup_update ON evidoc.document_operations FOR UPDATE TO evidoc_cleanup_fn
        USING(true) WITH CHECK(request_hash IS NULL);
      CREATE POLICY cleanup_delete ON evidoc.document_operations FOR DELETE TO evidoc_cleanup_fn
        USING(created_at<statement_timestamp()-interval '24 hours');
    """)

    op.execute("""
      GRANT EXECUTE ON FUNCTION evidoc.context_uuid(text) TO evidoc_cleanup_fn;
      CREATE FUNCTION evidoc.logical_delete_document(wid uuid,did uuid) RETURNS timestamptz
      LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
      DECLARE t timestamptz;
      BEGIN
        IF current_setting('app.access_mode',true) IS DISTINCT FROM 'workspace' OR
           wid IS DISTINCT FROM evidoc.context_uuid('app.workspace_id') OR
           NOT COALESCE(evidoc.document_write_ok(wid),false) THEN RETURN NULL; END IF;
        PERFORM pg_advisory_xact_lock(hashtextextended(did::text,42));
        PERFORM 1 FROM evidoc.documents WHERE workspace_id=wid AND id=did
          AND status='active' FOR UPDATE;
        IF NOT FOUND THEN RETURN NULL; END IF;
        t:=clock_timestamp();
        UPDATE evidoc.document_versions SET status='deleted',updated_at=t
          WHERE workspace_id=wid AND document_id=did AND status IN ('stored','missing');
        UPDATE evidoc.documents SET status='deleted',deleted_at=t,updated_at=t,
          generation=generation+1 WHERE workspace_id=wid AND id=did;
        RETURN t;
      END $$;
      REVOKE ALL ON FUNCTION evidoc.logical_delete_document(uuid,uuid) FROM PUBLIC;
      GRANT EXECUTE ON FUNCTION evidoc.logical_delete_document(uuid,uuid) TO evidoc_runtime;
      GRANT CREATE ON SCHEMA evidoc TO evidoc_cleanup_fn;
      ALTER FUNCTION evidoc.logical_delete_document(uuid,uuid) OWNER TO evidoc_cleanup_fn;
      REVOKE CREATE ON SCHEMA evidoc FROM evidoc_cleanup_fn;
    """)


def downgrade() -> None:
    # Destructive; only the recorded empty disposable database is used for roundtrips.
    op.execute("SET LOCAL ROLE evidoc_cleanup_fn")
    op.execute("DROP FUNCTION evidoc.logical_delete_document(uuid,uuid)")
    op.execute("SET LOCAL ROLE evidoc_owner")
    op.execute("ALTER TABLE evidoc.documents DROP CONSTRAINT fk_document_current_version")
    op.execute("DROP TABLE evidoc.document_operations,evidoc.document_versions,evidoc.documents")
    op.execute("DROP FUNCTION evidoc.document_transition()")
    op.execute("SET LOCAL ROLE evidoc_policy_fn")
    op.execute("DROP FUNCTION evidoc.document_write_ok(uuid)")
    op.execute("SET LOCAL ROLE evidoc_owner")
