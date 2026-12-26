"""Admit paragraph and sentence passages, and replace an earlier index when they are published."""

from alembic import op

revision = "0012_passage_profile"
down_revision = "0011_binary_profiles"
branch_labels = None
depends_on = None

FIXED_WINDOWS = """(profile_version='1.0.0' AND
  config_sha='715c629254447ff246c656a013ee027c8b0f8507d20264291754466e0fe16fd9')"""
CURRENT = "b7c70d21974dd2308f1c56223634ff9d437ae656ab5d953254a8d29f478ca72c"
PASSAGES = f"(profile_version='2.0.0' AND config_sha='{CURRENT}')"
COUNTS = (
    ("index_runs", "chunk_count", 1),
    ("chunks", "ordinal", 1),
    ("embedding_jobs", "total_chunks", 1),
    ("embedding_jobs", "completed_chunks", 0),
)


def limits(maximum: int) -> None:
    for table, column, minimum in COUNTS:
        name = f"{table}_{column}_check"
        op.execute(f"""
          ALTER TABLE evidoc.{table} DROP CONSTRAINT {name},
            ADD CONSTRAINT {name} CHECK({column} BETWEEN {minimum} AND {maximum})
        """)


def capacity(scope: str) -> None:
    # Creating a trigger needs EXECUTE on its function, which belongs to the cleanup role.
    op.execute("SET LOCAL ROLE evidoc_cleanup_fn")
    op.execute("GRANT EXECUTE ON FUNCTION evidoc.index_capacity() TO evidoc_owner")
    op.execute("SET LOCAL ROLE evidoc_owner")
    op.execute("DROP TRIGGER chunk_capacity ON evidoc.chunks")
    op.execute(f"""
      CREATE TRIGGER chunk_capacity AFTER INSERT ON evidoc.chunks
        FOR EACH {scope} EXECUTE FUNCTION evidoc.index_capacity()
    """)
    op.execute("SET LOCAL ROLE evidoc_cleanup_fn")
    op.execute("REVOKE EXECUTE ON FUNCTION evidoc.index_capacity() FROM evidoc_owner")
    op.execute("SET LOCAL ROLE evidoc_owner")


def upgrade() -> None:
    limits(2100)
    # Without defaults, an older process that is still running cannot label its fixed windows
    # with the new profile. Its insert fails instead.
    op.execute(f"""
      ALTER TABLE evidoc.index_runs
        DROP CONSTRAINT index_runs_profile_version_check,
        DROP CONSTRAINT index_runs_config_sha_check,
        ADD CONSTRAINT index_runs_profile_check CHECK({FIXED_WINDOWS} OR {PASSAGES}),
        ALTER COLUMN profile_version DROP DEFAULT,
        ALTER COLUMN config_sha DROP DEFAULT;
      GRANT INSERT(profile_version,config_sha) ON evidoc.index_runs TO evidoc_runtime;
      CREATE POLICY index_current_profile ON evidoc.index_runs AS RESTRICTIVE FOR INSERT
        TO evidoc_runtime WITH CHECK(config_sha='{CURRENT}');
    """)
    # The total is the same after a statement as after its last row.
    capacity("STATEMENT")
    # Success of the current profile removes the earlier index of the same extraction in the
    # same transaction. Foreign keys remove its passages, embedding job and vectors. The policy
    # keeps an index of the current profile out of reach.
    op.execute(f"""
      GRANT SELECT(span_id),DELETE ON evidoc.index_runs TO evidoc_cleanup_fn;
      CREATE POLICY cleanup_replaced ON evidoc.index_runs FOR DELETE TO evidoc_cleanup_fn
        USING(config_sha<>'{CURRENT}');
      CREATE FUNCTION evidoc.index_replace() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER
      SET search_path=pg_catalog,pg_temp AS $$
      BEGIN
        DELETE FROM evidoc.index_runs WHERE workspace_id=NEW.workspace_id
          AND document_id=NEW.document_id AND version_id=NEW.version_id
          AND span_id=NEW.span_id AND id<>NEW.id;
        RETURN NULL;
      END $$;
      REVOKE ALL ON FUNCTION evidoc.index_replace() FROM PUBLIC;
      CREATE TRIGGER index_replace AFTER UPDATE ON evidoc.index_runs FOR EACH ROW
        WHEN (NEW.status='succeeded' AND OLD.status='running')
        EXECUTE FUNCTION evidoc.index_replace();
      GRANT CREATE ON SCHEMA evidoc TO evidoc_cleanup_fn;
      ALTER FUNCTION evidoc.index_replace() OWNER TO evidoc_cleanup_fn;
      REVOKE CREATE ON SCHEMA evidoc FROM evidoc_cleanup_fn;
    """)


def downgrade() -> None:
    # Validation covers every row, including rows hidden by FORCE RLS. It refuses the downgrade
    # once a document has been indexed again, because the earlier index no longer exists.
    op.execute(f"""
      ALTER TABLE evidoc.index_runs
        ADD CONSTRAINT index_runs_fixed_windows_only CHECK({FIXED_WINDOWS})
    """)
    op.execute("DROP TRIGGER index_replace ON evidoc.index_runs")
    op.execute("SET LOCAL ROLE evidoc_cleanup_fn")
    op.execute("DROP FUNCTION evidoc.index_replace()")
    op.execute("SET LOCAL ROLE evidoc_owner")
    op.execute("""
      DROP POLICY cleanup_replaced ON evidoc.index_runs;
      DROP POLICY index_current_profile ON evidoc.index_runs;
      REVOKE SELECT(span_id),DELETE ON evidoc.index_runs FROM evidoc_cleanup_fn;
      REVOKE INSERT(profile_version,config_sha) ON evidoc.index_runs FROM evidoc_runtime;
      ALTER TABLE evidoc.index_runs
        DROP CONSTRAINT index_runs_profile_check,
        DROP CONSTRAINT index_runs_fixed_windows_only,
        ADD CONSTRAINT index_runs_profile_version_check CHECK(profile_version='1.0.0'),
        ADD CONSTRAINT index_runs_config_sha_check CHECK(config_sha=
          '715c629254447ff246c656a013ee027c8b0f8507d20264291754466e0fe16fd9'),
        ALTER COLUMN profile_version SET DEFAULT '1.0.0',
        ALTER COLUMN config_sha SET DEFAULT
          '715c629254447ff246c656a013ee027c8b0f8507d20264291754466e0fe16fd9';
    """)
    capacity("ROW")
    limits(1536)
