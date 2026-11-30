import asyncio
from pathlib import Path
from typing import Annotated
from uuid import UUID, uuid4

import aiofiles
from fastapi import APIRouter, File, Request, UploadFile

from rag_api.deps import IdentityDep, SessionDep, SettingsDep
from rag_api.errors import AppError
from rag_api.models import Document, DocumentStatus
from rag_api.schemas import DocumentStatusResponse, DocumentUploadAccepted
from rag_api.services.ingestion import get_tenant_document

router = APIRouter(prefix="/api/v1/documents", tags=["documents"])

_ALLOWED = {
    "application/pdf": ".pdf",
    "text/plain": ".txt",
}


@router.post("", response_model=DocumentUploadAccepted, status_code=202)
async def upload_document(
    request: Request,
    identity: IdentityDep,
    session: SessionDep,
    settings: SettingsDep,
    file: Annotated[UploadFile, File()],
) -> DocumentUploadAccepted:
    content_type = file.content_type or ""
    suffix = _ALLOWED.get(content_type)
    filename = file.filename or ""
    filename_suffix = Path(filename).suffix.lower()
    if suffix is None or filename_suffix != suffix:
        raise AppError(
            type="https://api.rag.local/errors/unsupported-media",
            title="Tipo de arquivo nao suportado",
            status=415,
            detail="Envie um arquivo PDF ou TXT com tipo e extensao correspondentes.",
            instance="/api/v1/documents",
        )

    document_id = uuid4()
    upload_root = Path(settings.upload_dir)
    await asyncio.to_thread(upload_root.mkdir, parents=True, exist_ok=True)
    storage_path = upload_root / f"{document_id}{suffix}"
    payload = await file.read(settings.max_upload_bytes + 1)
    if not payload:
        raise AppError(
            type="https://api.rag.local/errors/empty-file",
            title="Arquivo vazio",
            status=400,
            detail="O arquivo enviado nao possui conteudo.",
            instance="/api/v1/documents",
        )
    if len(payload) > settings.max_upload_bytes:
        raise AppError(
            type="https://api.rag.local/errors/file-too-large",
            title="Arquivo excede o tamanho permitido",
            status=413,
            detail=f"O tamanho máximo para upload é {settings.max_upload_bytes} bytes.",
            instance="/api/v1/documents",
        )
    if suffix == ".pdf" and not payload.startswith(b"%PDF-"):
        raise AppError(
            type="https://api.rag.local/errors/invalid-file-signature",
            title="Conteudo do arquivo invalido",
            status=415,
            detail="O conteudo enviado nao corresponde a um arquivo PDF.",
            instance="/api/v1/documents",
        )
    if suffix == ".txt":
        try:
            payload.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise AppError(
                type="https://api.rag.local/errors/invalid-text-encoding",
                title="Codificacao de texto invalida",
                status=415,
                detail="Envie um arquivo TXT codificado em UTF-8.",
                instance="/api/v1/documents",
            ) from exc
    async with aiofiles.open(storage_path, "wb") as handle:
        await handle.write(payload)

    document = Document(
        id=document_id,
        user_id=identity.user_id,
        tenant_id=identity.tenant_id,
        filename=file.filename or storage_path.name,
        content_type=content_type,
        storage_path=str(storage_path),
        status=DocumentStatus.pending,
    )
    try:
        session.add(document)
        await session.commit()
    except Exception:
        await session.rollback()
        await asyncio.to_thread(storage_path.unlink, missing_ok=True)
        raise

    try:
        await request.app.state.arq.enqueue_job(
            "ingest_document",
            str(document_id),
            _job_id=f"ingest:{document_id}",
            _expires=3600,
            tenant_id=identity.tenant_id,
            user_id=identity.user_id,
        )
    except Exception as exc:
        document.status = DocumentStatus.failed
        document.error_message = "Falha ao enfileirar o processamento."
        await session.commit()
        await asyncio.to_thread(storage_path.unlink, missing_ok=True)
        raise AppError(
            type="https://api.rag.local/errors/ingestion-queue-unavailable",
            title="Fila de ingestao indisponivel",
            status=503,
            detail="O arquivo foi recebido, mas nao foi possivel iniciar seu processamento.",
            instance="/api/v1/documents",
        ) from exc

    return DocumentUploadAccepted(
        id=document.id,
        filename=document.filename,
        status=document.status,
    )


@router.get("/{document_id}", response_model=DocumentStatusResponse)
async def get_document(
    document_id: UUID,
    identity: IdentityDep,
    session: SessionDep,
) -> DocumentStatusResponse:
    document = await get_tenant_document(
        session,
        document_id=document_id,
        tenant_id=identity.tenant_id,
        user_id=identity.user_id,
    )
    if document is None:
        raise AppError(
            type="https://api.rag.local/errors/document-not-found",
            title="Documento nao encontrado",
            status=404,
            detail="Documento inexistente para este tenant.",
            instance=f"/api/v1/documents/{document_id}",
        )
    return DocumentStatusResponse(
        id=document.id,
        filename=document.filename,
        status=document.status,
        tenant_id=document.tenant_id,
        user_id=document.user_id,
        error_message=document.error_message,
        created_at=document.created_at,
    )
