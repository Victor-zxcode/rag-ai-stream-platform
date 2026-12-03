"""Classify user uploads and shared legislation chunks.

Revision ID: 0006
Revises: 0005
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "document_chunks",
        sa.Column(
            "doc_type",
            sa.String(length=32),
            server_default="user_upload",
            nullable=False,
        ),
    )
    op.create_index(
        "ix_chunks_doc_type_tenant_id",
        "document_chunks",
        ["doc_type", "tenant_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_chunks_doc_type_tenant_id", table_name="document_chunks")
    op.drop_column("document_chunks", "doc_type")
