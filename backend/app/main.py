import os
from contextlib import asynccontextmanager, nullcontext
from sqlite3 import IntegrityError

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes.model_settings import router as model_settings_router
from app.api.routes.research import workspace_routes
from app.core.config import Environment, Settings
from app.core.shared import WorkspaceGuard, allowed_origins, shared_database, workspace_lock
from app.execution import ConfiguredResearchRunner
from app.services.research_jobs import PersistentResearchJobStore


def create_app(settings: Settings | None = None) -> FastAPI:
    if settings is None:
        server_profile = os.getenv("WRA_SHARED_WORKSPACE") or os.getenv("WRA_ENVIRONMENT", "").lower() == "production"
        settings = Settings(_env_file=None) if server_profile else Settings()
    shared = bool(settings.shared_workspace or settings.shared_data_dir or settings.shared_token
                  or settings.environment is Environment.PRODUCTION)
    origins = allowed_origins(settings, shared)
    path = shared_database(settings) if shared else None
    store = PersistentResearchJobStore(path, migrate_legacy=not shared, recover=not shared)
    if shared:
        store.limit_inflight(6)
        settings = settings.model_copy(update={
            "research_timeout_seconds": min(settings.research_timeout_seconds, 180),
            "research_max_searches": min(settings.research_max_searches, 8),
            "research_max_follow_up_searches": min(settings.research_max_follow_up_searches, 2),
            "research_max_page_fetches": min(settings.research_max_page_fetches, 8),
            "research_retry_attempts": min(settings.research_retry_attempts, 1),
        })
    routes, jobs, worker = workspace_routes(store, ConfiguredResearchRunner(settings if shared else None))

    @asynccontextmanager
    async def lifespan(_application):
        with workspace_lock(path) if path else nullcontext():
            if shared:
                store.recover_interrupted_jobs()
            worker.start()
            try:
                yield
            finally:
                worker.stop(wait_seconds=30 if shared else 2)

    application = FastAPI(title="FieldNote", version="0.1.0", lifespan=lifespan,
                          docs_url=None if shared else "/docs", redoc_url=None if shared else "/redoc",
                          openapi_url=None if shared else "/openapi.json")
    application.state.research_service = jobs
    application.state.shared = shared
    application.include_router(routes)
    if shared:
        application.add_middleware(WorkspaceGuard, name=settings.shared_workspace,
                                   token=settings.shared_token.get_secret_value())
    else:
        application.include_router(model_settings_router)
    if origins:
        application.add_middleware(
            CORSMiddleware,
            allow_origins=origins,
            allow_credentials=False,
            allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
            allow_headers=["Content-Type", "Authorization", "X-Model-Settings-Token", "X-Fieldnote-Workspace"],
        )

    @application.exception_handler(RequestValidationError)
    async def invalid_input(_request: Request, _error: RequestValidationError) -> JSONResponse:
        return JSONResponse({"detail": "The request is invalid."}, status_code=422)

    @application.exception_handler(IntegrityError)
    async def integrity_error(_request: Request, error: IntegrityError) -> JSONResponse:
        if str(error) == "workspace_queue_full":
            return JSONResponse({"detail": "The research queue is full. Try again after a run finishes."},
                                status_code=429, headers={"Retry-After": "15"})
        return JSONResponse({"detail": "The operation conflicts with saved workspace data."}, status_code=409)

    @application.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @application.get("/v1/workspace")
    def workspace() -> dict[str, str]:
        return {"workspace": settings.shared_workspace or "local"}

    return application


app = create_app()
