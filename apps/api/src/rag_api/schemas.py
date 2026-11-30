from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from rag_api.models import DocumentStatus


class HealthComponent(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    ok: bool
    detail: str | None = None


class HealthResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: str
    components: list[HealthComponent]


class Identity(BaseModel):
    model_config = ConfigDict(extra="forbid")

    user_id: str
    tenant_id: str


class DevTokenRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    user_id: str = Field(min_length=1, max_length=64)
    tenant_id: str = Field(min_length=1, max_length=64)


class DevTokenResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    access_token: str
    token_type: str = "bearer"


class DocumentUploadAccepted(BaseModel):
    """DocumentUploadSchema response after POST /api/v1/documents."""

    model_config = ConfigDict(extra="forbid")

    id: UUID
    filename: str
    status: DocumentStatus
    detail: str = "Documento aceito para processamento assincrono."


class DocumentStatusResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: UUID
    filename: str
    status: DocumentStatus
    tenant_id: str
    user_id: str
    error_message: str | None = None
    created_at: datetime


class VectorQuerySchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    query: str = Field(min_length=1, max_length=8000)
    top_k: int = Field(default=5, ge=1, le=20)


class VectorHit(BaseModel):
    model_config = ConfigDict(extra="forbid")

    chunk_id: UUID
    document_id: UUID
    content: str
    score: float


class DocumentChunkCreate(BaseModel):
    """Input for a chunk; identity fields come from the authenticated user."""

    model_config = ConfigDict(extra="forbid")

    document_id: UUID
    chunk_text: str = Field(min_length=1)
    embedding: list[float] = Field(min_length=768, max_length=768)


class DocumentChunkResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True, extra="forbid")

    id: UUID
    chunk_text: str
    tenant_id: str
    user_id: str
    created_at: datetime


class VectorQueryResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    hits: list[VectorHit]


class StreamChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    prompt: str = Field(min_length=1, max_length=8000)
    stream: bool = True
    top_k: int = Field(default=5, ge=1, le=20)
