from rag_api.services.text import chunk_text


def test_chunk_text_overlap() -> None:
    text = "a" * 1000
    chunks = chunk_text(text, size=300, overlap=50)
    assert len(chunks) > 1
    assert chunks[0][:10] == "aaaaaaaaaa"


def test_chunk_text_empty() -> None:
    assert chunk_text("   ") == []
