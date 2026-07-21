import uuid
from datetime import datetime, timezone

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from sqlalchemy import select

from backend.database.connection import async_session_factory
from backend.models.audit_log import AuditLog

SKIP_PATHS = {"/docs", "/openapi.json", "/redoc", "/health"}
SKIP_METHODS = {"OPTIONS", "HEAD"}


class AuditLoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        response = await call_next(request)

        if request.url.path in SKIP_PATHS or request.method in SKIP_METHODS:
            return response

        user_id = None
        token = request.headers.get("Authorization")
        if token and token.startswith("Bearer "):
            try:
                from backend.auth.jwt import verify_token
                payload = verify_token(token[7:])
                user_id = uuid.UUID(payload.sub)
            except Exception:
                user_id = None

        resource_type = "api"
        path_parts = [p for p in request.url.path.strip("/").split("/") if p]
        if len(path_parts) >= 2:
            resource_type = path_parts[1]

        async with async_session_factory() as session:
            log_entry = AuditLog(
                user_id=user_id,
                action=f"{request.method} {request.url.path}",
                resource_type=resource_type,
                resource_id=None,
                details={
                    "method": request.method,
                    "path": request.url.path,
                    "query_params": str(request.query_params),
                    "status_code": response.status_code,
                },
                ip_address=request.client.host if request.client else None,
            )
            session.add(log_entry)
            await session.commit()

        return response
