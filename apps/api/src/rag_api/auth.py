from datetime import UTC, datetime, timedelta
from typing import Annotated

import jwt
from fastapi import Depends, Header

from rag_api.config import Settings, get_settings
from rag_api.errors import AppError
from rag_api.schemas import Identity


def create_access_token(
    *,
    user_id: str,
    tenant_id: str,
    settings: Settings,
) -> str:
    now = datetime.now(UTC)
    payload = {
        "sub": user_id,
        "user_id": user_id,
        "tenant_id": tenant_id,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=settings.jwt_expire_minutes)).timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str, settings: Settings) -> Identity:
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret,
            algorithms=[settings.jwt_algorithm],
        )
    except jwt.ExpiredSignatureError as exc:
        raise AppError(
            type="https://api.rag.local/errors/token-expired",
            title="Token expirado",
            status=401,
            detail="O token JWT expirou.",
            instance="/api/v1",
        ) from exc
    except jwt.InvalidTokenError as exc:
        raise AppError(
            type="https://api.rag.local/errors/invalid-token",
            title="Token invalido",
            status=401,
            detail="Nao foi possivel validar o token JWT.",
            instance="/api/v1",
        ) from exc

    user_id = payload.get("user_id") or payload.get("sub")
    tenant_id = payload.get("tenant_id")
    if not isinstance(user_id, str) or not isinstance(tenant_id, str):
        raise AppError(
            type="https://api.rag.local/errors/invalid-token",
            title="Token invalido",
            status=401,
            detail="Claims user_id e tenant_id sao obrigatorias.",
            instance="/api/v1",
        )
    return Identity(user_id=user_id, tenant_id=tenant_id)


async def get_current_identity(
    authorization: Annotated[str | None, Header()] = None,
    settings: Annotated[Settings, Depends(get_settings)] = None,  # type: ignore[assignment]
) -> Identity:
    resolved = settings or get_settings()
    if not authorization or not authorization.lower().startswith("bearer "):
        raise AppError(
            type="https://api.rag.local/errors/unauthenticated",
            title="Nao autenticado",
            status=401,
            detail="Cabecalho Authorization Bearer e obrigatorio.",
            instance="/api/v1",
        )
    token = authorization.split(" ", 1)[1].strip()
    return decode_access_token(token, resolved)
