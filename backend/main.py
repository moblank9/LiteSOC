import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.config import settings
from backend.api.routes import register_routes
from backend.database.connection import init_db, async_session_factory
from backend.services.user_service import UserService
from backend.websocket.routes import router as websocket_router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting LiteSOC backend...")
    await init_db()
    logger.info("Database initialized")

    async with async_session_factory() as session:
        await UserService.create_default_admin(session)
    logger.info("Default admin user ensured")

    yield

    logger.info("Shutting down LiteSOC backend...")


app = FastAPI(
    title="LiteSOC",
    description="Lightweight Security Operations Center API",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

from backend.api.middleware.logging import AuditLoggingMiddleware

register_routes(app)
app.include_router(websocket_router)
app.add_middleware(AuditLoggingMiddleware)


@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": "litesoc-api", "version": "1.0.0"}
