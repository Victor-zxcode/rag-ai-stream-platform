"""Use the 1024-dimensional local Qwen embedding model.

Revision ID: 0004
Revises: 0003
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _require_no_embeddings() -> None:
    connection = op.get_bind()
    embedded_chunks = connection.execute(
        sa.text("SELECT count(*) FROM document_chunks WHERE embedding IS NOT NULL")
    ).scalar_one()
    if embedded_chunks:
        raise RuntimeError(
            "A migracao de dimensoes exige reprocessar os embeddings existentes. "
            "Exporte/reprocesse os documentos antes de alterar a dimensao."
        )


def upgrade() -> None:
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


def downgrade() -> None:
    _require_no_embeddings()
    op.execute("DROP INDEX IF EXISTS ix_chunks_embedding_hnsw")
    op.execute(
        "ALTER TABLE document_chunks "
        "ALTER COLUMN embedding TYPE vector(1536) USING embedding::vector(1536)"
    )
    op.execute(
        "CREATE INDEX ix_chunks_embedding_hnsw "
        "ON document_chunks USING hnsw (embedding vector_cosine_ops)"
    )
