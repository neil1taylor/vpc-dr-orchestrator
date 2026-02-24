from fastapi import APIRouter

from app.api.v1.agents import router as agents_router
from app.api.v1.alerts import router as alerts_router
from app.api.v1.api_keys import router as api_keys_router
from app.api.v1.applications import router as applications_router
from app.api.v1.continuous_replication import router as continuous_replication_router
from app.api.v1.discovery import router as discovery_router
from app.api.v1.health import router as health_router
from app.api.v1.integrations import router as integrations_router
from app.api.v1.recovery import router as recovery_router
from app.api.v1.replication import router as replication_router
from app.api.v1.reports import router as reports_router
from app.api.v1.resources import router as resources_router
from app.api.v1.settings import router as settings_router
from app.api.v1.tenants import router as tenants_router
from app.api.v1.terraform import router as terraform_router
from app.api.v1.tests import router as tests_router

api_router = APIRouter()
api_router.include_router(health_router)
api_router.include_router(applications_router)
api_router.include_router(discovery_router)
api_router.include_router(resources_router)
api_router.include_router(recovery_router)
api_router.include_router(tests_router)
api_router.include_router(replication_router)
api_router.include_router(reports_router)
api_router.include_router(alerts_router)
api_router.include_router(settings_router)
api_router.include_router(agents_router)
api_router.include_router(integrations_router)
api_router.include_router(tenants_router)
api_router.include_router(terraform_router)
api_router.include_router(api_keys_router)
api_router.include_router(continuous_replication_router)
