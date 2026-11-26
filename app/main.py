from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.contracts import DomainError
from app.core.config import Settings, get_settings
from app.core.db import Database
from app.api.v1.auth import router as auth_router
from app.features.assets.router import router as assets_router
from app.features.cards.router import router as cards_router
from app.features.works.router import router as works_router
from app.jobs.router import router as jobs_router
from app.features.copy.router import router as copy_router
from app.jobs.load import load_handlers
from app.api.v1.settings import router as settings_router
from app.features.layouts.router import router as layouts_router
from app.features.audio.router import router as audio_router
from app.features.templates.router import router as templates_router
from app.features.templates.batch_router import router as batches_router
from app.features.exports.router import router as exports_router


def create_app(settings: Settings | None = None, database: Database | None = None) -> FastAPI:
    load_handlers()
    cfg = settings or get_settings()

    @asynccontextmanager
    async def lifespan(application):
        cfg.validate_runtime()
        application.state.db = database or Database(cfg.database_url)
        yield
        if database is None:
            await application.state.db.close()

    application = FastAPI(title="电商内容创作平台", version="0.1.0", lifespan=lifespan)
    application.state.settings = cfg
    application.state.db = database
    application.include_router(auth_router)
    for router in (assets_router, cards_router, works_router, jobs_router, copy_router, settings_router, layouts_router, audio_router, templates_router, batches_router, exports_router):
        application.include_router(router)
    application.add_middleware(
        CORSMiddleware, allow_origins=cfg.cors_origins.split(","), allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE"],
        allow_headers=["Content-Type", "X-CSRF-Token", "Idempotency-Key"],
    )

    @application.exception_handler(DomainError)
    async def domain_error(request, exc):
        return JSONResponse(status_code=exc.status, content={"code": exc.code, "message": exc.message})

    @application.exception_handler(RequestValidationError)
    async def validation_error(request, exc):
        details = [{"loc": list(e["loc"]), "type": e["type"], "message": e["msg"]} for e in exc.errors()]
        return JSONResponse(status_code=422, content={"code": "invalid_input", "message": "请检查输入", "details": details})

    @application.get("/health/live")
    async def live():
        return {"status": "ok"}

    @application.get("/health/ready")
    async def ready():
        healthy = application.state.db is not None and await application.state.db.ready()
        return JSONResponse(status_code=200 if healthy else 503, content={"status": "ok" if healthy else "unavailable"})

    return application


app = create_app()
