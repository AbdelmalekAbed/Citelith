"""Admit passages that keep short headings with their text, in place of the first passage rules."""

from alembic import op

revision = "0013_passage_headings"
down_revision = "0012_passage_profile"
branch_labels = None
depends_on = None

FIXED_WINDOWS = """(profile_version='1.0.0' AND
  config_sha='715c629254447ff246c656a013ee027c8b0f8507d20264291754466e0fe16fd9')"""
FIRST = "b7c70d21974dd2308f1c56223634ff9d437ae656ab5d953254a8d29f478ca72c"
FIRST_PASSAGES = f"(profile_version='2.0.0' AND config_sha='{FIRST}')"
CURRENT = "7500108b29e3f1e3ceda37fb96dcebbde747f0824bc9b45453d22efd6d2f6b5a"
PASSAGES = f"(profile_version='2.1.0' AND config_sha='{CURRENT}')"


def admit(sha: str) -> None:
    """Let the application insert only this profile, and protect its indexes from replacement."""
    op.execute(f"""
      DROP POLICY index_current_profile ON evidoc.index_runs;
      CREATE POLICY index_current_profile ON evidoc.index_runs AS RESTRICTIVE FOR INSERT
        TO evidoc_runtime WITH CHECK(config_sha='{sha}');
      DROP POLICY cleanup_replaced ON evidoc.index_runs;
      CREATE POLICY cleanup_replaced ON evidoc.index_runs FOR DELETE TO evidoc_cleanup_fn
        USING(config_sha<>'{sha}');
    """)


def upgrade() -> None:
    op.execute(f"""
      ALTER TABLE evidoc.index_runs
        DROP CONSTRAINT index_runs_profile_check,
        ADD CONSTRAINT index_runs_profile_check
          CHECK({FIXED_WINDOWS} OR {FIRST_PASSAGES} OR {PASSAGES});
    """)
    admit(CURRENT)


def downgrade() -> None:
    # Refused once a document has been indexed with the current rules, as in 0012.
    op.execute(f"""
      ALTER TABLE evidoc.index_runs
        ADD CONSTRAINT index_runs_first_passages_only CHECK({FIXED_WINDOWS} OR {FIRST_PASSAGES});
      ALTER TABLE evidoc.index_runs
        DROP CONSTRAINT index_runs_profile_check,
        DROP CONSTRAINT index_runs_first_passages_only,
        ADD CONSTRAINT index_runs_profile_check CHECK({FIXED_WINDOWS} OR {FIRST_PASSAGES});
    """)
    admit(FIRST)
