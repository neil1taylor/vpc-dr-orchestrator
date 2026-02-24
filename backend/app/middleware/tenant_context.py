"""Tenant context middleware — extracts tenant ID from request headers or JWT claims."""

import contextvars

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

current_tenant_id: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "current_tenant_id", default=None
)


class TenantContextMiddleware(BaseHTTPMiddleware):
    """Extract tenant context from incoming requests.

    Checks for tenant identification in the following order:
    1. X-Tenant-ID header (explicit tenant selection)
    2. JWT claims (if authentication adds tenant info to request state)

    The resolved tenant ID is stored in a contextvar so that services
    and database queries can access it without passing it explicitly.
    """

    async def dispatch(self, request: Request, call_next) -> Response:
        # Extract tenant from X-Tenant-ID header
        tenant_id = request.headers.get("X-Tenant-ID")

        # Fallback: check request state (may be set by auth middleware)
        if not tenant_id and hasattr(request.state, "tenant_id"):
            tenant_id = request.state.tenant_id

        token = current_tenant_id.set(tenant_id)
        try:
            response = await call_next(request)
            return response
        finally:
            current_tenant_id.reset(token)
