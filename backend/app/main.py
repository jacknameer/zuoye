from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.market import router as market_router
from app.bridge.nautilus_bridge import NautilusBridge
from app.services.broadcaster import Broadcaster
from app.services.market_store import MarketStore
from app.ws.market import router as market_ws_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.nautilus_bridge.start()
    try:
        yield
    finally:
        app.state.nautilus_bridge.stop()


def create_app() -> FastAPI:
    app = FastAPI(title='Nautilus Market Dashboard API', version='0.1.0', lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=['*'],
        allow_methods=['*'],
        allow_headers=['*'],
    )
    app.state.market_store = MarketStore()
    app.state.broadcaster = Broadcaster()
    app.state.nautilus_bridge = NautilusBridge(
        market_store=app.state.market_store,
        broadcaster=app.state.broadcaster,
    )
    app.include_router(market_router)
    app.include_router(market_ws_router)
    return app


app = create_app()
