"""Check lexical read eligibility once per exact index parent."""

from alembic import op

revision = "0009_lexical_visibility"
down_revision = "0008_embedding_worker"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Every chunk references the full, immutable parent tuple, and index_runs
    # still applies source_guard under the caller's runtime identity.
    # ALTER POLICY preserves the separate WITH CHECK for writes.
    op.execute("""
      ALTER POLICY source_guard ON evidoc.chunks USING(
        workspace_id=(SELECT evidoc.context_uuid('app.workspace_id'))
        AND index_id IN (
          SELECT ir.id FROM evidoc.index_runs ir
          WHERE ir.workspace_id=(SELECT evidoc.context_uuid('app.workspace_id'))
            AND ir.status='succeeded'
        )
      );
      ALTER POLICY chunk_read ON evidoc.chunks USING(status='published');
    """)


def downgrade() -> None:
    op.execute("""
      ALTER POLICY source_guard ON evidoc.chunks USING(
        evidoc.index_source_live(workspace_id,document_id,version_id,extraction_id,
          source_generation,span_id)
      );
      ALTER POLICY chunk_read ON evidoc.chunks USING(
        status='published' AND EXISTS(
          SELECT 1 FROM evidoc.index_runs ir
          WHERE ir.workspace_id=chunks.workspace_id AND ir.id=chunks.index_id
            AND ir.status='succeeded'
        )
      );
    """)
