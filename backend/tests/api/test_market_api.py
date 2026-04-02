from __future__ import annotations

import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(PROJECT_ROOT / 'nautilus_trader' / '.venv' / 'Lib' / 'site-packages'))

from fastapi.testclient import TestClient

import app.main as main_module
from app.models.schemas import MarketBar


class DummyBridge:
    def __init__(self, market_store, broadcaster) -> None:
        self.market_store = market_store
        self.broadcaster = broadcaster

    def start(self) -> None:
        return None

    def stop(self) -> None:
        return None

    def status_snapshot(self) -> dict[str, str]:
        return {'frameworkStatus': 'running'}


BASE_TIME = 1_704_067_200


def make_bars(count: int) -> list[MarketBar]:
    bars: list[MarketBar] = []
    for index in range(count):
        open_value = 100.0 + index
        bars.append(
            MarketBar(
                time=BASE_TIME + index * 60,
                open=open_value,
                high=open_value + 1.0,
                low=open_value - 1.0,
                close=open_value + 0.5,
                volume=10.0 + index,
            ),
        )
    return bars


def build_app(monkeypatch):
    monkeypatch.setattr(main_module, 'NautilusBridge', DummyBridge, raising=False)
    app = main_module.create_app()
    bars = make_bars(60)
    app.state.market_store.seed_historical_bars(symbol='BTCUSDT', interval='1m', bars=bars)
    app.state.market_store.set_runtime_status(
        symbol='BTCUSDT',
        framework_status='running',
        venue_status='connected',
        ws_status='connected',
        last_bar_time=bars[-1].time,
    )
    return app


def test_market_api_returns_bars_for_supported_intervals(monkeypatch) -> None:
    app = build_app(monkeypatch)

    with TestClient(app) as client:
        for interval in ('1m', '5m', '15m', '30m', '1h'):
            response = client.get('/api/bars', params={'symbol': 'BTCUSDT', 'interval': interval, 'limit': 10})
            assert response.status_code == 200
            assert len(response.json()) > 0


def test_market_api_rejects_unknown_symbols(monkeypatch) -> None:
    app = build_app(monkeypatch)

    with TestClient(app) as client:
        response = client.get('/api/bars', params={'symbol': 'UNKNOWN', 'interval': '1m', 'limit': 10})

    assert response.status_code == 404


def test_market_api_rejects_unsupported_live_interval(monkeypatch) -> None:
    app = build_app(monkeypatch)

    with TestClient(app) as client:
        response = client.get('/api/bars', params={'symbol': 'BTCUSDT', 'interval': '1d', 'limit': 10})

    assert response.status_code == 400
