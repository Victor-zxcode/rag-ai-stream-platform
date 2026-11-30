from rag_api.main import create_app


def test_openapi_contains_rf_contracts() -> None:
    """GIVEN modelos Pydantic WHEN openapi.json THEN contratos RF001-RF003 existem."""
    spec = create_app().openapi()
    paths = spec["paths"]
    assert "/api/v1/documents" in paths
    assert "/api/v1/documents/{document_id}" in paths
    assert "/api/v1/search" in paths
    assert "/api/v1/chat/stream" in paths
    schemas = spec["components"]["schemas"]
    assert "DocumentUploadAccepted" in schemas
    assert "VectorQuerySchema" in schemas
    assert "StreamChatRequest" in schemas
    assert "HealthResponse" in schemas
    assert "ProblemDetails" in schemas or "HTTPValidationError" in schemas
