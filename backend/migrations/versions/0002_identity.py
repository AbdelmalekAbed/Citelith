"""Private authentication entities and narrow non-owner session validity helper.

Offline roles must be provisioned first. No tenant entities/policies.
"""

import sqlalchemy as sa
from alembic import op

revision = "0002_identity"
down_revision = "0001_foundation"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE SCHEMA identity AUTHORIZATION evidoc_owner")
    op.execute("REVOKE ALL ON SCHEMA identity FROM PUBLIC")
    op.execute(
        "ALTER DEFAULT PRIVILEGES IN SCHEMA identity REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC"
    )
    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("email", sa.String(320), nullable=False, unique=True),
        sa.Column("hashed_password", sa.String(1024), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("is_superuser", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("is_verified", sa.Boolean(), nullable=False, server_default=sa.false()),
        schema="identity",
    )
    op.create_index(
        "uq_users_email_lower",
        "users",
        [sa.text("pg_catalog.lower(email)")],
        unique=True,
        schema="identity",
    )
    op.create_table(
        "auth_sessions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey("identity.users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("token_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("csrf_hash", sa.String(64), nullable=False),
        sa.Column(
            "issued_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint("token_hash ~ '^[0-9a-f]{64}$'", name="token_digest_only"),
        sa.CheckConstraint("csrf_hash ~ '^[0-9a-f]{64}$'", name="session_csrf_digest_only"),
        schema="identity",
    )
    op.create_index("ix_sessions_expiry", "auth_sessions", ["expires_at"], schema="identity")
    op.create_index("ix_sessions_user", "auth_sessions", ["user_id"], schema="identity")
    op.create_table(
        "preauth_sessions",
        sa.Column("handle_hash", sa.String(64), primary_key=True),
        sa.Column("csrf_hash", sa.String(64), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("consumed", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.CheckConstraint("handle_hash ~ '^[0-9a-f]{64}$'", name="preauth_handle_digest_only"),
        sa.CheckConstraint("csrf_hash ~ '^[0-9a-f]{64}$'", name="preauth_csrf_digest_only"),
        schema="identity",
    )
    op.create_index("ix_preauth_expiry", "preauth_sessions", ["expires_at"], schema="identity")
    op.execute("GRANT USAGE ON SCHEMA identity TO evidoc_identity,evidoc_session_fn")
    op.execute(
        "GRANT SELECT,INSERT,UPDATE,DELETE ON identity.users,identity.auth_sessions,"
        "identity.preauth_sessions TO evidoc_identity"
    )
    op.execute("GRANT SELECT(id,is_active) ON identity.users TO evidoc_session_fn")
    op.execute(
        "GRANT SELECT(id,user_id,expires_at,revoked_at) ON identity.auth_sessions "
        "TO evidoc_session_fn"
    )
    op.execute("""
        CREATE FUNCTION identity.revoke_credentials() RETURNS trigger
        LANGUAGE plpgsql SECURITY INVOKER SET search_path=pg_catalog,pg_temp AS $$
        BEGIN
          IF (OLD.is_active AND NOT NEW.is_active)
             OR OLD.hashed_password IS DISTINCT FROM NEW.hashed_password THEN
            UPDATE identity.auth_sessions SET revoked_at=statement_timestamp()
              WHERE user_id=NEW.id AND revoked_at IS NULL;
          END IF;
          RETURN NEW;
        END $$
    """)
    op.execute("REVOKE ALL ON FUNCTION identity.revoke_credentials() FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION identity.revoke_credentials() TO evidoc_identity")
    op.execute(
        "CREATE TRIGGER credential_change AFTER UPDATE OF is_active,hashed_password "
        "ON identity.users FOR EACH ROW EXECUTE FUNCTION identity.revoke_credentials()"
    )
    op.execute("""
        CREATE FUNCTION evidoc.session_valid(sid uuid, uid uuid) RETURNS boolean
        LANGUAGE sql STABLE STRICT SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
          SELECT EXISTS(SELECT 1 FROM identity.auth_sessions s
            JOIN identity.users u ON u.id=s.user_id
            WHERE s.id=sid AND u.id=uid AND s.revoked_at IS NULL
              AND s.expires_at>pg_catalog.statement_timestamp() AND u.is_active)
        $$
    """)
    op.execute("REVOKE ALL ON FUNCTION evidoc.session_valid(uuid,uuid) FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION evidoc.session_valid(uuid,uuid) TO evidoc_runtime")
    # PostgreSQL requires CREATE for ownership transfer. Remove it before COMMIT.
    op.execute("GRANT USAGE,CREATE ON SCHEMA evidoc TO evidoc_session_fn")
    op.execute("ALTER FUNCTION evidoc.session_valid(uuid,uuid) OWNER TO evidoc_session_fn")
    op.execute("REVOKE CREATE ON SCHEMA evidoc FROM evidoc_session_fn")


def downgrade() -> None:
    # Destructive to auth data: execute only with explicit approval or in an empty test DB.
    op.execute("SET LOCAL ROLE evidoc_session_fn")
    op.execute("DROP FUNCTION evidoc.session_valid(uuid,uuid)")
    op.execute("SET LOCAL ROLE evidoc_owner")
    op.execute("REVOKE USAGE ON SCHEMA evidoc FROM evidoc_session_fn")
    op.drop_table("preauth_sessions", schema="identity")
    op.drop_table("auth_sessions", schema="identity")
    op.drop_table("users", schema="identity")
    op.execute("DROP FUNCTION identity.revoke_credentials()")
    op.execute("DROP SCHEMA identity")
