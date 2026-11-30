from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from starlette.exceptions import HTTPException as StarletteHTTPException


class ProblemDetails(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: str = Field(examples=["https://api.rag.local/errors/llm-rate-limit"])
    title: str
    status: int
    detail: str
    instance: str


class AppError(Exception):
    def __init__(
        self,
        *,
        type: str,
        title: str,
        status: int,
        detail: str,
        instance: str = "/",
    ) -> None:
        self.type = type
        self.title = title
        self.status = status
        self.detail = detail
        self.instance = instance
        super().__init__(detail)


def problem_response(
    *,
    type: str,
    title: str,
    status: int,
    detail: str,
    instance: str,
) -> JSONResponse:
    payload = ProblemDetails(
        type=type,
        title=title,
        status=status,
        detail=detail,
        instance=instance,
    )
    return JSONResponse(
        status_code=status,
        content=payload.model_dump(),
        media_type="application/problem+json",
    )


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
        return problem_response(
            type=exc.type,
            title=exc.title,
            status=exc.status,
            detail=exc.detail,
            instance=exc.instance or str(request.url.path),
        )

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_error(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        title_map = {
            401: "Nao autenticado",
            403: "Acesso negado",
            404: "Recurso nao encontrado",
            409: "Conflito",
            429: "Limite de taxa excedido",
        }
        return problem_response(
            type=f"https://api.rag.local/errors/http-{exc.status_code}",
            title=title_map.get(exc.status_code, "Erro HTTP"),
            status=exc.status_code,
            detail=str(exc.detail),
            instance=str(request.url.path),
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation(request: Request, exc: RequestValidationError) -> JSONResponse:
        return problem_response(
            type="https://api.rag.local/errors/validation",
            title="Erro de validacao",
            status=422,
            detail=_format_validation(exc.errors()),
            instance=str(request.url.path),
        )

    @app.exception_handler(Exception)
    async def handle_unexpected(request: Request, exc: Exception) -> JSONResponse:
        return problem_response(
            type="https://api.rag.local/errors/internal",
            title="Erro interno",
            status=500,
            detail="Falha inesperada no servidor.",
            instance=str(request.url.path),
        )


def _format_validation(errors: list[dict[str, Any]]) -> str:
    parts: list[str] = []
    for item in errors:
        loc = ".".join(str(part) for part in item.get("loc", ()))
        msg = item.get("msg", "invalido")
        parts.append(f"{loc}: {msg}")
    return "; ".join(parts) or "Payload invalido."
