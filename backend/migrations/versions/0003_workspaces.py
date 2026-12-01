"""Minimal forced-RLS workspace bootstrap and own-membership discovery."""

from alembic import op

revision = "0003_workspaces"
down_revision = "0002_identity"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
      CREATE TABLE evidoc.workspaces (
        id uuid PRIMARY KEY, name varchar(160) NOT NULL CHECK(length(btrim(name)) BETWEEN
        1 AND 160),
        status text NOT NULL DEFAULT 'active' CHECK(status IN ('active','archived')),
        created_by uuid NOT NULL REFERENCES identity.users(id) ON DELETE RESTRICT,
        creation_key uuid NOT NULL,
        created_at timestamptz NOT NULL DEFAULT statement_timestamp(),
        updated_at timestamptz NOT NULL DEFAULT statement_timestamp(), archived_at timestamptz,
        UNIQUE(created_by,creation_key), CHECK((status='active')=(archived_at IS NULL))
      );
      CREATE TABLE evidoc.memberships (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        workspace_id uuid NOT NULL REFERENCES evidoc.workspaces(id) ON DELETE CASCADE,
        user_id uuid NOT NULL REFERENCES identity.users(id) ON DELETE RESTRICT,
        role text NOT NULL CHECK(role IN ('owner','admin','member')),
        is_active boolean NOT NULL DEFAULT true, revoked_at timestamptz,
        created_at timestamptz NOT NULL DEFAULT statement_timestamp(),
        updated_at timestamptz NOT NULL DEFAULT statement_timestamp(),
        UNIQUE(workspace_id,user_id), CHECK(is_active=(revoked_at IS NULL))
      );
      CREATE INDEX ix_memberships_user_active ON evidoc.memberships(user_id,is_active,workspace_id);
      ALTER TABLE evidoc.workspaces ENABLE ROW LEVEL SECURITY;
      ALTER TABLE evidoc.workspaces FORCE ROW LEVEL SECURITY;
      ALTER TABLE evidoc.memberships ENABLE ROW LEVEL SECURITY;
      ALTER TABLE evidoc.memberships FORCE ROW LEVEL SECURITY;
      GRANT SELECT ON evidoc.workspaces,evidoc.memberships TO evidoc_runtime;
      GRANT INSERT(id,name,created_by,creation_key) ON evidoc.workspaces TO evidoc_runtime;
      GRANT INSERT(workspace_id,user_id,role,is_active) ON evidoc.memberships TO evidoc_runtime;
      GRANT USAGE ON SCHEMA evidoc TO evidoc_policy_fn;
      GRANT SELECT(id,status,created_by,creation_key) ON evidoc.workspaces TO evidoc_policy_fn;
      GRANT SELECT(workspace_id,user_id,role,is_active) ON evidoc.memberships TO evidoc_policy_fn;
      CREATE POLICY policy_helper_read ON evidoc.workspaces FOR SELECT TO
      evidoc_policy_fn USING(true);
      CREATE POLICY policy_helper_read ON evidoc.memberships FOR SELECT TO
      evidoc_policy_fn USING(true);
    """)
    op.execute("""
      CREATE FUNCTION evidoc.context_uuid(k text) RETURNS uuid
      LANGUAGE plpgsql STABLE SECURITY INVOKER SET search_path=pg_catalog,pg_temp AS $$
      DECLARE v text;
      BEGIN
        IF k NOT IN ('app.actor_id','app.session_id','app.workspace_id','app.creation_key') THEN
          RETURN NULL;
        END IF;
        v:=pg_catalog.current_setting(k,true);
        IF v ~* '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$' THEN
          RETURN v::uuid;
        END IF;
        RETURN NULL;
      END $$;
      REVOKE ALL ON FUNCTION evidoc.context_uuid(text) FROM PUBLIC;
      GRANT EXECUTE ON FUNCTION evidoc.context_uuid(text) TO evidoc_runtime,evidoc_policy_fn;
    """)
    op.execute("SET LOCAL ROLE evidoc_session_fn")
    op.execute("GRANT EXECUTE ON FUNCTION evidoc.session_valid(uuid,uuid) TO evidoc_policy_fn")
    op.execute("SET LOCAL ROLE evidoc_owner")
    op.execute("""
      CREATE FUNCTION evidoc.membership_ok(wid uuid) RETURNS boolean
      LANGUAGE sql STABLE STRICT SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
        SELECT COALESCE(evidoc.session_valid(evidoc.context_uuid('app.session_id'),
                       evidoc.context_uuid('app.actor_id')),false)
        AND EXISTS(SELECT 1 FROM evidoc.memberships m JOIN evidoc.workspaces w ON
        w.id=m.workspace_id
          WHERE m.workspace_id=wid AND m.user_id=evidoc.context_uuid('app.actor_id')
          AND m.is_active AND w.status='active')
      $$;
      CREATE FUNCTION evidoc.initial_owner_allowed(wid uuid) RETURNS boolean
      LANGUAGE sql STABLE STRICT SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
        SELECT COALESCE(evidoc.session_valid(evidoc.context_uuid('app.session_id'),
                       evidoc.context_uuid('app.actor_id')),false)
        AND pg_catalog.current_setting('app.access_mode',true)='bootstrap'
        AND wid=evidoc.context_uuid('app.workspace_id')
        AND EXISTS(SELECT 1 FROM evidoc.workspaces w WHERE w.id=wid AND w.status='active'
          AND w.created_by=evidoc.context_uuid('app.actor_id')
          AND w.creation_key=evidoc.context_uuid('app.creation_key'))
        AND NOT EXISTS(SELECT 1 FROM evidoc.memberships m WHERE m.workspace_id=wid)
      $$;
      REVOKE ALL ON FUNCTION
      evidoc.membership_ok(uuid),evidoc.initial_owner_allowed(uuid) FROM PUBLIC;
      GRANT EXECUTE ON FUNCTION evidoc.membership_ok(uuid),evidoc.initial_owner_allowed(uuid)
        TO evidoc_runtime;
      CREATE FUNCTION evidoc.require_workspace_owner() RETURNS trigger
      LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
      DECLARE wid uuid;
      BEGIN
        IF TG_OP='UPDATE' THEN
          IF TG_TABLE_NAME='memberships' THEN
            IF OLD.id<>NEW.id OR OLD.workspace_id<>NEW.workspace_id OR OLD.user_id<>NEW.user_id THEN
              RAISE EXCEPTION 'Immutable membership identity' USING ERRCODE='23514';
            END IF;
          ELSIF OLD.id<>NEW.id OR OLD.created_by<>NEW.created_by OR
          OLD.creation_key<>NEW.creation_key THEN
            RAISE EXCEPTION 'Immutable workspace provenance' USING ERRCODE='23514';
          END IF;
        END IF;
        IF TG_TABLE_NAME='workspaces' THEN wid:=NEW.id;
        ELSIF TG_OP='DELETE' THEN wid:=OLD.workspace_id;
        ELSE wid:=NEW.workspace_id; END IF;
        PERFORM pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended(wid::text,0));
        IF EXISTS(SELECT 1 FROM evidoc.workspaces w WHERE w.id=wid AND w.status='active')
           AND NOT EXISTS(SELECT 1 FROM evidoc.memberships m
             WHERE m.workspace_id=wid AND m.is_active AND m.role='owner') THEN
          RAISE EXCEPTION 'Active workspace requires an owner' USING ERRCODE='23514';
        END IF;
        RETURN NULL;
      END $$;
      REVOKE ALL ON FUNCTION evidoc.require_workspace_owner() FROM PUBLIC;
      CREATE CONSTRAINT TRIGGER workspace_owner_required AFTER INSERT OR UPDATE
        ON evidoc.workspaces DEFERRABLE INITIALLY DEFERRED FOR EACH ROW
        EXECUTE FUNCTION evidoc.require_workspace_owner();
      CREATE CONSTRAINT TRIGGER membership_owner_required AFTER INSERT OR UPDATE OR DELETE
        ON evidoc.memberships DEFERRABLE INITIALLY DEFERRED FOR EACH ROW
        EXECUTE FUNCTION evidoc.require_workspace_owner();
    """)
    guard = """COALESCE(evidoc.session_valid(evidoc.context_uuid('app.session_id'),
                  evidoc.context_uuid('app.actor_id')),false)
               AND current_setting('app.access_mode',true)
                 IN ('discovery','workspace','bootstrap')"""
    for table in ("workspaces", "memberships"):
        op.execute(
            f"CREATE POLICY runtime_guard ON evidoc.{table} AS RESTRICTIVE "
            f"FOR ALL TO evidoc_runtime USING({guard}) WITH CHECK({guard})"
        )
        op.execute(
            f"CREATE POLICY runtime_update_denied ON evidoc.{table} FOR UPDATE "
            "TO evidoc_runtime USING(false) WITH CHECK(false)"
        )
        op.execute(
            f"CREATE POLICY runtime_delete_denied ON evidoc.{table} FOR DELETE "
            "TO evidoc_runtime USING(false)"
        )
    op.execute("""
      CREATE POLICY workspace_read ON evidoc.workspaces FOR SELECT TO evidoc_runtime USING(
        (current_setting('app.access_mode',true)='discovery' AND evidoc.membership_ok(id)) OR
        (current_setting('app.access_mode',true)='workspace' AND
        id=evidoc.context_uuid('app.workspace_id')
          AND evidoc.membership_ok(id)) OR
        (current_setting('app.access_mode',true)='bootstrap' AND
        id=evidoc.context_uuid('app.workspace_id')
          AND created_by=evidoc.context_uuid('app.actor_id')
          AND creation_key=evidoc.context_uuid('app.creation_key') AND status='active')
      );
      CREATE POLICY workspace_insert ON evidoc.workspaces FOR INSERT TO evidoc_runtime WITH CHECK(
        current_setting('app.access_mode',true)='bootstrap' AND
        id=evidoc.context_uuid('app.workspace_id')
        AND created_by=evidoc.context_uuid('app.actor_id')
        AND creation_key=evidoc.context_uuid('app.creation_key') AND status='active' AND
        archived_at IS NULL
      );
      CREATE POLICY membership_read ON evidoc.memberships FOR SELECT TO evidoc_runtime USING(
        user_id=evidoc.context_uuid('app.actor_id') AND is_active
        AND evidoc.membership_ok(workspace_id) AND (
          current_setting('app.access_mode',true)='discovery' OR
          (current_setting('app.access_mode',true) IN ('workspace','bootstrap')
            AND workspace_id=evidoc.context_uuid('app.workspace_id') AND
            evidoc.membership_ok(workspace_id)))
      );
      CREATE POLICY membership_insert ON evidoc.memberships FOR INSERT TO evidoc_runtime WITH CHECK(
        user_id=evidoc.context_uuid('app.actor_id') AND role='owner' AND is_active
        AND revoked_at IS NULL AND evidoc.initial_owner_allowed(workspace_id)
      );
      GRANT CREATE ON SCHEMA evidoc TO evidoc_policy_fn;
      ALTER FUNCTION evidoc.membership_ok(uuid) OWNER TO evidoc_policy_fn;
      ALTER FUNCTION evidoc.initial_owner_allowed(uuid) OWNER TO evidoc_policy_fn;
      ALTER FUNCTION evidoc.require_workspace_owner() OWNER TO evidoc_policy_fn;
      REVOKE CREATE ON SCHEMA evidoc FROM evidoc_policy_fn;
    """)


def downgrade() -> None:
    # Destructive to tenant data: only in recorded empty disposable DB, or separate approval.
    op.execute("DROP TABLE evidoc.memberships")
    op.execute("DROP TABLE evidoc.workspaces")
    op.execute("SET LOCAL ROLE evidoc_policy_fn")
    op.execute("DROP FUNCTION evidoc.require_workspace_owner()")
    op.execute("DROP FUNCTION evidoc.initial_owner_allowed(uuid)")
    op.execute("DROP FUNCTION evidoc.membership_ok(uuid)")
    op.execute("SET LOCAL ROLE evidoc_owner")
    op.execute("DROP FUNCTION evidoc.context_uuid(text)")
    op.execute("SET LOCAL ROLE evidoc_session_fn")
    op.execute("REVOKE EXECUTE ON FUNCTION evidoc.session_valid(uuid,uuid) FROM evidoc_policy_fn")
    op.execute("SET LOCAL ROLE evidoc_owner")
    op.execute("REVOKE USAGE ON SCHEMA evidoc FROM evidoc_policy_fn")
