from __future__ import annotations

import asyncio
import sys
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import app.main as main_module


class DummyBridge:
    def __init__(self, market_store, broadcaster) -> None:
        self.market_store = market_store
        self.broadcaster = broadcaster
        self.events: list[str] = []

    def start(self) -> None:
        self.events.append('start')

    def stop(self) -> None:
        self.events.append('stop')

    def status_snapshot(self) -> dict[str, str]:
        return {'frameworkStatus': 'running'}


class FakeTradingNode:
    def __init__(self) -> None:
        self.run_calls = 0
        self.stop_calls = 0
        self.dispose_calls = 0

    def run(self) -> None:
        self.run_calls += 1

    def stop(self) -> None:
        self.stop_calls += 1

    def dispose(self) -> None:
        self.dispose_calls += 1


def test_app_lifecycle_creates_and_starts_bridge(monkeypatch) -> None:
    monkeypatch.setattr(main_module, 'NautilusBridge', DummyBridge, raising=False)

    app = main_module.create_app()

    assert isinstance(app.state.nautilus_bridge, DummyBridge)

    async def run_lifespan() -> None:
        async with app.router.lifespan_context(app):
            assert app.state.nautilus_bridge.events == ['start']

    asyncio.run(run_lifespan())
    assert app.state.nautilus_bridge.events == ['start', 'stop']


def test_bridge_start_uses_trading_node_run(monkeypatch) -> None:
    from app.bridge.nautilus_bridge import NautilusBridge
    from app.services.broadcaster import Broadcaster
    from app.services.market_store import MarketStore

    bridge = NautilusBridge(market_store=MarketStore(), broadcaster=Broadcaster())
    fake_node = FakeTradingNode()

    def fake_initialize() -> None:
        bridge._node = fake_node

    monkeypatch.setattr(bridge, '_initialize_nautilus', fake_initialize)

    bridge.start()

    assert fake_node.run_calls == 1
