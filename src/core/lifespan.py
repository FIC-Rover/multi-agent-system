from contextlib import asynccontextmanager

from fastapi import FastAPI

from core.config import Settings
from orchestration.graph import build_graph


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.settings = Settings()
    app.state.graph = build_graph(app.state.settings)
    yield
