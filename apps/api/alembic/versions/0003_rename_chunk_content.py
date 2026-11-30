"""Rename stored chunk text column.

Revision ID: 0003
Revises: 0002
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.alter_column("document_chunks", "content", new_column_name="chunk_text")


def downgrade() -> None:
    op.alter_column("document_chunks", "chunk_text", new_column_name="content")
