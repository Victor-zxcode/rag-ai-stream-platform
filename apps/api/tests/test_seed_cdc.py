import pytest

from rag_api.scripts.seed_cdc import chunk_cdc_text


def test_chunk_cdc_preserves_chapter_and_article_boundaries() -> None:
    """GIVEN CDC sections WHEN chunked THEN each article retains its headings."""
    source = """LEI Nº 8.078
TÍTULO I
Dos Direitos do Consumidor
CAPÍTULO I
Disposições Gerais
Art. 1º Primeiro artigo.
6
Parágrafo do primeiro artigo.
CAPÍTULO II
Da Política Nacional
Art. 2º Segundo artigo.
"""

    chunks = chunk_cdc_text(source)

    assert len(chunks) == 2
    assert "TÍTULO I" in chunks[0]
    assert "CAPÍTULO I" in chunks[0]
    assert "Art. 1º" in chunks[0]
    assert "CAPÍTULO II" in chunks[1]
    assert "Art. 2º" in chunks[1]
    assert "Art. 1º" not in chunks[1]
    assert "\n6\n" not in chunks[0]


def test_chunk_cdc_rejects_replacement_characters() -> None:
    with pytest.raises(ValueError, match="codificação UTF-8"):
        chunk_cdc_text("Art. 1º Texto corrompido �")


def test_chunk_cdc_splits_oversized_article_and_keeps_legal_context() -> None:
    """GIVEN an oversized article WHEN chunked THEN each piece keeps legal context."""
    body = "I - regra extensa. " * 500
    chunks = chunk_cdc_text(
        "CAPITULO I\nArt. 10. Introducao.\n" + body
    )

    assert len(chunks) > 1
    assert all(len(chunk) <= 6_000 for chunk in chunks)
    assert all("CAPITULO I" in chunk for chunk in chunks)
    assert all("Art. 10." in chunk for chunk in chunks)


def test_chunk_cdc_ignores_later_laws_and_decrees() -> None:
    source = """LEI Nº 8.078, DE 11 DE SETEMBRO DE 1990
Art. 1º Texto do CDC.
LEI Nº 10.962, DE 11 DE OUTUBRO DE 2004
Art. 1º Texto de outra lei.
"""

    chunks = chunk_cdc_text(source)

    assert len(chunks) == 1
    assert "Art. 1º Texto do CDC." in chunks[0]
    assert "10.962" not in chunks[0]
