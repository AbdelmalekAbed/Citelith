"""Empty application baseline: only Alembic metadata and its read grant.

No users, workspaces, documents or other product tables in P1.1.
"""

from alembic import op

revision = "0001_foundation"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("GRANT SELECT ON evidoc.alembic_version TO evidoc_runtime")


def downgrade() -> None:
    op.execute("REVOKE SELECT ON evidoc.alembic_version FROM evidoc_runtime")
