"""Migrate embeddings to the Gemini 768-dimensional representation.

Revision ID: 0005
Revises: 0004
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _require_no_embeddings() -> None:
    embedded_chunks = op.get_bind().execute(
        sa.text("SELECT count(*) FROM document_chunks WHERE embedding IS NOT NULL")
    ).scalar_one()
    if embedded_chunks:
        raise RuntimeError(
            "A migracao para Gemini exige regenerar os embeddings existentes. "
            "Remova/reprocesse os documentos antes de alterar a dimensao."
        )


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector;")
    _require_no_embeddings()
    op.execute("DROP INDEX IF EXISTS ix_chunks_embedding_hnsw")
    op.execute(
        "ALTER TABLE document_chunks "
        "ALTER COLUMN embedding TYPE vector(768) USING embedding::vector(768)"
    )
    op.execute(
        "CREATE INDEX ix_chunks_embedding_hnsw "
        "ON document_chunks USING hnsw (embedding vector_cosine_ops)"
    )


def downgrade() -> None:
    _require_no_embeddings()
    op.execute("DROP INDEX IF EXISTS ix_chunks_embedding_hnsw")
    op.execute(
        "ALTER TABLE document_chunks "
        "ALTER COLUMN embedding TYPE vector(1024) USING embedding::vector(1024)"
    )
    op.execute(
        "CREATE INDEX ix_chunks_embedding_hnsw "
        "ON document_chunks USING hnsw (embedding vector_cosine_ops)"
    )
