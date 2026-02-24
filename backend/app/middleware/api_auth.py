"""API key authentication middleware — validates X-API-Key header."""

import logging

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from app.db.session import async_session_factory
from app.services.api_key_manager import APIKeyManagerService

logger = logging.getLogger(__name__)

# Paths that never require API key authentication
EXEMPT_PATHS = {
    "/api/v1/health",
    "/docs",
    "/redoc",
    "/openapi.json",
}


class APIKeyAuthMiddleware(BaseHTTPMiddleware):
    """Validate API key from X-API-Key header.

    If an API key is present, it is validated and the associated tenant
    context is attached to the request state. If the key is invalid or
    expired, a 401 response is returned.

    If no API key is present and no other authentication is active, the
    request is allowed through (for backwards compatibility during rollout).
    """

    async def dispatch(self, request: Request, call_next) -> Response:
        # Skip auth for exempt paths
        if request.url.path in EXEMPT_PATHS:
            return await call_next(request)

        api_key = request.headers.get("X-API-Key")

        if api_key:
            # Validate the key
            async with async_session_factory() as db:
                key_manager = APIKeyManagerService()
                key_record = await key_manager.validate_key(api_key, db)

                if key_record is None:
                    return JSONResponse(
                        status_code=401,
                        content={"detail": "Invalid or expired API key"},
                    )

                # Attach tenant context to request state for downstream use
                request.state.tenant_id = str(key_record.tenant_id)
                request.state.api_key_id = str(key_record.id)
                request.state.api_key_scopes = key_record.scopes

        # If no API key and no other auth, allow through (for now)
        return await call_next(request)
