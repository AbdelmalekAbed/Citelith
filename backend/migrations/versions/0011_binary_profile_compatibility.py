"""Admit the reviewed binary profiles without relabelling historical runs."""

from alembic import op

revision = "0011_binary_profiles"
down_revision = "0010_semantic_visibility"
branch_labels = None
depends_on = None

LEGACY = """
    (extractor_name='evidoc-text' AND
     config_sha='d7b3c43233205bf9c7f49a67d634dbb3ca02e1820f763c28e2ef77805829e135') OR
    (extractor_name='evidoc-pdf' AND
     config_sha='2c89da8ee92a795a218c7acaf891046c70b4b9c0fa713b6b466a32ff6fcb0efa') OR
    (extractor_name='evidoc-docx' AND
     config_sha='58a7e52d2275c159bcf65b1a86d6bd346c8008dcab8ab530afcf767365ffbe2b')
"""
CANDIDATE = """
    (extractor_name='evidoc-pdf' AND
     config_sha='41b83a4b9d03b8a36de1af14e6b6bc35bfb6c5593da9c291e08909a4ee8197c6') OR
    (extractor_name='evidoc-docx' AND
     config_sha='149f0440146fef610dabd12e9c21e53fe3c52b3781a61f062ab1cb6261531514')
"""


def upgrade() -> None:
    # The separate extractor_version = '1.0.0' constraint remains in force.
    op.execute(f"""
        ALTER TABLE evidoc.ingestion_runs
          DROP CONSTRAINT ingestion_runs_profile_check,
          ADD CONSTRAINT ingestion_runs_profile_check CHECK ({LEGACY} OR {CANDIDATE})
    """)
    op.execute("""
        CREATE UNIQUE INDEX uq_extraction_live_version
        ON evidoc.ingestion_runs (workspace_id, version_id)
        WHERE status IN ('running','succeeded')
    """)


def downgrade() -> None:
    # Validated DDL checks every row, even purged rows hidden by FORCE RLS.
    # Fail before removing either guard if any candidate provenance exists.
    op.execute(f"""
        ALTER TABLE evidoc.ingestion_runs
          ADD CONSTRAINT ingestion_runs_legacy_only CHECK ({LEGACY})
    """)
    op.execute("ALTER TABLE evidoc.ingestion_runs DROP CONSTRAINT ingestion_runs_profile_check")
    op.execute("""
        ALTER TABLE evidoc.ingestion_runs
          RENAME CONSTRAINT ingestion_runs_legacy_only TO ingestion_runs_profile_check
    """)
    op.execute("DROP INDEX evidoc.uq_extraction_live_version")
