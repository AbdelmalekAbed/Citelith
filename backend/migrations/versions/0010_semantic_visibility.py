"""Check vector read eligibility through exact, visible parent index and job sets."""

from alembic import op

revision = "0010_semantic_visibility"
down_revision = "0009_lexical_visibility"
branch_labels = None
depends_on = None

INDEX_SET = """
  workspace_id=(SELECT evidoc.context_uuid('app.workspace_id')) AND index_id IN (
    SELECT i.id FROM evidoc.index_runs i
    WHERE i.workspace_id=(SELECT evidoc.context_uuid('app.workspace_id'))
      AND i.status='succeeded'
  )
"""


def upgrade() -> None:
    # 0008 enforces a validated exact parent tuple at both relationships.
    for table in ("embedding_jobs", "embedding_vectors"):
        op.execute(f"ALTER POLICY embedding_runtime ON evidoc.{table} USING({INDEX_SET})")
    op.execute("""
      ALTER POLICY embedding_complete_only ON evidoc.embedding_vectors USING(
        embedding IS NOT NULL AND job_id IN (
          SELECT j.id FROM evidoc.embedding_jobs j
          WHERE j.workspace_id=(SELECT evidoc.context_uuid('app.workspace_id'))
            AND j.status='succeeded'
        )
      );
    """)


def downgrade() -> None:
    for table in ("embedding_jobs", "embedding_vectors"):
        op.execute(f"""
          ALTER POLICY embedding_runtime ON evidoc.{table}
            USING(evidoc.index_source_live(workspace_id,document_id,version_id,extraction_id,
                source_generation,span_id) AND EXISTS(SELECT 1 FROM evidoc.index_runs i
                WHERE i.id={table}.index_id AND i.status='succeeded'));
        """)
    op.execute("""
      ALTER POLICY embedding_complete_only ON evidoc.embedding_vectors USING(
        embedding IS NOT NULL AND EXISTS(SELECT 1 FROM evidoc.embedding_jobs j
          WHERE j.id=job_id AND j.status='succeeded')
      );
    """)
