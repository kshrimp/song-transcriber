"""App factory. Run with `uvicorn --factory app.main:create_app`; tests pass fake engines."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api import router
from app.jobs import JobRunner, JobStore
from app.pipeline.engines import Engines, default_engines
from app.settings import Settings

FRONTEND_DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"


def create_app(settings: Settings | None = None, engines: Engines | None = None) -> FastAPI:
    settings = settings or Settings()
    store = JobStore(settings.data_dir)
    runner = JobRunner(store, engines or default_engines(settings))

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        runner.resume_unfinished()
        yield
        runner.shutdown()

    app = FastAPI(title="Song Transcriber", lifespan=lifespan)
    app.state.settings = settings
    app.state.store = store
    app.state.runner = runner
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(router)
    if FRONTEND_DIST.exists():  # production build served by the same process
        app.mount("/", StaticFiles(directory=FRONTEND_DIST, html=True), name="frontend")
    return app
