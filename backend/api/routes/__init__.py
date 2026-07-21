from fastapi import FastAPI

from backend.config import settings
from backend.api.routes.auth import router as auth_router
from backend.api.routes.dashboard import router as dashboard_router
from backend.api.routes.alerts import router as alerts_router
from backend.api.routes.incidents import router as incidents_router
from backend.api.routes.events import router as events_router
from backend.api.routes.assets import router as assets_router
from backend.api.routes.agents import router as agents_router
from backend.api.routes.reports import router as reports_router
from backend.api.routes.automation import router as automation_router
from backend.api.routes.threat_intel import router as threat_intel_router
from backend.api.routes.users import router as users_router
from backend.api.routes.settings import router as settings_router


def register_routes(app: FastAPI) -> None:
    prefix = settings.API_V1_PREFIX
    app.include_router(auth_router, prefix=prefix)
    app.include_router(dashboard_router, prefix=prefix)
    app.include_router(alerts_router, prefix=prefix)
    app.include_router(incidents_router, prefix=prefix)
    app.include_router(events_router, prefix=prefix)
    app.include_router(assets_router, prefix=prefix)
    app.include_router(agents_router, prefix=prefix)
    app.include_router(reports_router, prefix=prefix)
    app.include_router(automation_router, prefix=prefix)
    app.include_router(threat_intel_router, prefix=prefix)
    app.include_router(users_router, prefix=prefix)
    app.include_router(settings_router, prefix=prefix)
