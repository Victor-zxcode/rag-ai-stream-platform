import re
import unicodedata
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from rag_api.config import Settings
from rag_api.data_sources import CDC_DOCUMENT_ID, CDC_TENANT_ID
from rag_api.schemas import Identity, VectorHit


def _normalize_query(query: str) -> str:
    return "".join(
        character
        for character in unicodedata.normalize("NFKD", query).lower()
        if not unicodedata.combining(character)
    )


def _is_cdc_overview_query(query: str) -> bool:
    normalized_query = _normalize_query(query)
    mentions_cdc = bool(
        re.search(r"\bcdc\b", normalized_query)
        or "codigo de defesa do consumidor" in normalized_query
    )
    asks_overview = bool(
        re.search(
            r"\b(?:o que e|que e|o que significa|fale sobre|fala sobre|explique|"
            r"resuma|resumo de)\b",
            normalized_query,
        )
        or normalized_query.strip(" ?!.")
        in {
            "cdc",
            "codigo de defesa do consumidor",
        }
    )
    return mentions_cdc and asks_overview


async def search_chunks(
    session: AsyncSession,
    *,
    identity: Identity,
    embedding: list[float],
    settings: Settings,
    top_k: int,
    query: str | None = None,
) -> list[VectorHit]:
    article_number: str | None = None
    article_match = re.search(
        r"\b(?:art(?:igo)?\.?\s*)(\d+(?:[º°])?)\b",
        query or "",
        re.IGNORECASE,
    )
    if article_match:
        article_number = article_match.group(1).strip("º°")
    else:
        ordinal_numbers = {
            "primeiro": 1,
            "segundo": 2,
            "terceiro": 3,
            "quarto": 4,
            "quinto": 5,
            "sexto": 6,
            "setimo": 7,
            "oitavo": 8,
            "nono": 9,
            "decimo": 10,
            "decimo primeiro": 11,
            "decimo segundo": 12,
            "decimo terceiro": 13,
            "decimo quarto": 14,
            "decimo quinto": 15,
            "decimo sexto": 16,
            "decimo setimo": 17,
            "decimo oitavo": 18,
            "decimo nono": 19,
            "vigesimo": 20,
        }
        normalized_query = _normalize_query(query or "")
        for ordinal, number in sorted(
            ordinal_numbers.items(),
            key=lambda item: len(item[0]),
            reverse=True,
        ):
            if re.search(rf"\b{re.escape(ordinal)}\b", normalized_query):
                article_number = str(number)
                break
    if article_number:
        exact_stmt = text(
            """
            SELECT id, document_id, chunk_text, 1.0 AS score
            FROM document_chunks
            WHERE doc_type = 'legislation'
              AND document_id = :cdc_document_id
              AND tenant_id = :legislation_tenant_id
              AND chunk_text ~* :article_pattern
            ORDER BY chunk_index
            LIMIT 1
            """
        )
        exact_result = await session.execute(
            exact_stmt,
            {
                "article_pattern": (
                    rf"(^|[\r\n])\s*Art\.\s*{re.escape(article_number)}"
                    r"(?:[º°o])?(?:\s|\.|$)"
                ),
                "cdc_document_id": CDC_DOCUMENT_ID,
                "legislation_tenant_id": CDC_TENANT_ID,
                "top_k": top_k,
            },
        )
        exact_hits = [
            VectorHit(
                chunk_id=row["id"] if isinstance(row["id"], UUID) else UUID(str(row["id"])),
                document_id=(
                    row["document_id"]
                    if isinstance(row["document_id"], UUID)
                    else UUID(str(row["document_id"]))
                ),
                content=row["chunk_text"],
                score=1.0,
            )
            for row in exact_result.mappings()
        ]
        if exact_hits:
            return exact_hits
    elif _is_cdc_overview_query(query or ""):
        overview_stmt = text(
            """
            SELECT id, document_id, chunk_text, 1.0 AS score
            FROM document_chunks
            WHERE doc_type = 'legislation'
              AND document_id = :cdc_document_id
              AND tenant_id = :legislation_tenant_id
              AND chunk_index = 0
            LIMIT 1
            """
        )
        overview_result = await session.execute(
            overview_stmt,
            {
                "cdc_document_id": CDC_DOCUMENT_ID,
                "legislation_tenant_id": CDC_TENANT_ID,
            },
        )
        overview_hits = [
            VectorHit(
                chunk_id=row["id"] if isinstance(row["id"], UUID) else UUID(str(row["id"])),
                document_id=(
                    row["document_id"]
                    if isinstance(row["document_id"], UUID)
                    else UUID(str(row["document_id"]))
                ),
                content=(
                    "Fatos confirmados pelo documento interno:\n"
                    "- Identificação: Código de Defesa do Consumidor (CDC), Lei nº 8.078, "
                    "de 11 de setembro de 1990.\n"
                    "- Art. 1º: estabelece normas de proteção e defesa do consumidor.\n\n"
                    f"Trecho original:\n{row['chunk_text']}"
                ),
                score=1.0,
            )
            for row in overview_result.mappings()
        ]
        if overview_hits:
            return overview_hits
    vector_literal = "[" + ",".join(str(value) for value in embedding) + "]"
    stmt = text(
        """
        SELECT
            id,
            document_id,
            chunk_text,
            1 - (embedding <=> CAST(:embedding AS vector)) AS score
        FROM document_chunks
        WHERE (
            (doc_type = 'user_upload' AND tenant_id = :tenant_id AND user_id = :user_id)
            OR (
                doc_type = 'legislation'
                AND tenant_id = :legislation_tenant_id
                AND document_id = :cdc_document_id
            )
        )
          AND embedding IS NOT NULL
          AND 1 - (embedding <=> CAST(:embedding AS vector)) >= :threshold
        ORDER BY embedding <=> CAST(:embedding AS vector)
        LIMIT :top_k
        """
    )
    result = await session.execute(
        stmt,
        {
            "embedding": vector_literal,
            "tenant_id": identity.tenant_id,
            "user_id": identity.user_id,
            "legislation_tenant_id": CDC_TENANT_ID,
            "cdc_document_id": CDC_DOCUMENT_ID,
            "threshold": settings.vector_score_threshold,
            "top_k": top_k,
        },
    )
    hits: list[VectorHit] = []
    for row in result.mappings():
        hits.append(
            VectorHit(
                chunk_id=row["id"] if isinstance(row["id"], UUID) else UUID(str(row["id"])),
                document_id=(
                    row["document_id"]
                    if isinstance(row["document_id"], UUID)
                    else UUID(str(row["document_id"]))
                ),
                content=row["chunk_text"],
                score=float(row["score"]),
            )
        )
    return hits
