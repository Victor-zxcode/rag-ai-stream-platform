from fastapi import APIRouter

from rag_api.auth import create_access_token
from rag_api.deps import SettingsDep
from rag_api.errors import AppError
from rag_api.schemas import DevTokenRequest, DevTokenResponse

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


@router.post("/dev-token", response_model=DevTokenResponse)
async def issue_dev_token(payload: DevTokenRequest, settings: SettingsDep) -> DevTokenResponse:
    if not settings.dev_auth_enabled:
        raise AppError(
            type="https://api.rag.local/errors/dev-auth-disabled",
            title="Auth de desenvolvimento desabilitada",
            status=403,
            detail="DEV_AUTH_ENABLED=false.",
            instance="/api/v1/auth/dev-token",
        )
    token = create_access_token(
        user_id=payload.user_id,
        tenant_id=payload.tenant_id,
        settings=settings,
    )
    return DevTokenResponse(access_token=token)
