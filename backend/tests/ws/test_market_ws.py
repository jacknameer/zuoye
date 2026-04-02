from __future__ import annotations

import asyncio
import sys
import time
from pathlib import Path

import pytest


PROJECT_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(PROJECT_ROOT / 'nautilus_trader' / '.venv' / 'Lib' / 'site-packages'))

from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

import app.main as main_module
from app.models.schemas import BarEvent, MarketBar, MarketQuote, MarketTrade


class DummyBridge:
    def __init__(self, market_store, broadcaster) -> None:
        self.market_store = market_store
        self.broadcaster = broadcaster
        self.started = False
        self.stopped = False

    def start(self) -> None:
        self.started = True

    def stop(self) -> None:
        self.stopped = True

    def status_snapshot(self) -> dict[str, str]:
        return {'frameworkStatus': 'running'}


def build_app(monkeypatch):
    monkeypatch.setattr(main_module, 'NautilusBridge', DummyBridge, raising=False)
    app = main_module.create_app()

    bar = MarketBar(time=1_704_067_200, open=100.0, high=101.0, low=99.0, close=100.5, volume=12.3)
    quote = MarketQuote(time=1_704_067_201, bid=100.0, ask=101.0, spread=1.0, mid=100.5)
    trade = MarketTrade(time=1_704_067_202, price=100.5, size=0.25, side='buy')

    app.state.market_store.seed_historical_bars(symbol='BTCUSDT', interval='1m', bars=[bar])
    app.state.market_store.set_quote(symbol='BTCUSDT', quote=quote)
    app.state.market_store.set_trade(symbol='BTCUSDT', trade=trade)
    app.state.market_store.set_runtime_status(
        symbol='BTCUSDT',
        framework_status='running',
        venue_status='connected',
        ws_status='disconnected',
        last_bar_time=bar.time,
        last_quote_time=quote.time,
        last_trade_time=trade.time,
    )
    return app


def test_market_websocket_sends_initial_snapshot(monkeypatch) -> None:
    app = build_app(monkeypatch)

    with TestClient(app) as client:
        with client.websocket_connect('/ws/market?symbol=BTCUSDT&interval=1m') as websocket:
            payloads = [websocket.receive_json() for _ in range(4)]

    assert [payload['type'] for payload in payloads] == ['status', 'quote', 'trade', 'bar']
    assert payloads[0]['data']['wsStatus'] == 'connected'
    assert payloads[-1]['data']['close'] == 100.5


def test_market_websocket_forwards_bridge_broadcasts(monkeypatch) -> None:
    app = build_app(monkeypatch)
    payload = BarEvent(
        symbol='BTCUSDT',
        interval='1m',
        data=MarketBar(time=1_704_067_260, open=101.0, high=102.0, low=100.0, close=101.5, volume=13.0),
    ).model_dump()

    with TestClient(app) as client:
        with client.websocket_connect('/ws/market?symbol=BTCUSDT&interval=1m') as websocket:
            for _ in range(4):
                websocket.receive_json()

            asyncio.run(app.state.broadcaster.broadcast(payload))

            forwarded = websocket.receive_json()

    assert forwarded == payload


def test_market_websocket_rejects_unknown_symbols(monkeypatch) -> None:
    app = build_app(monkeypatch)

    with TestClient(app) as client:
        with pytest.raises(WebSocketDisconnect) as exc_info:
            with client.websocket_connect('/ws/market?symbol=UNKNOWN&interval=1m'):
                pass

    assert exc_info.value.code == 1008


def test_market_websocket_does_not_poll_mock_stream_when_idle(monkeypatch) -> None:
    app = build_app(monkeypatch)
    stream_calls = 0

    def track_stream_next(*args, **kwargs):
        nonlocal stream_calls
        stream_calls += 1
        return (
            MarketBar(time=1_704_067_260, open=101.0, high=102.0, low=100.0, close=101.5, volume=13.0),
            MarketQuote(time=1_704_067_261, bid=101.0, ask=102.0, spread=1.0, mid=101.5),
            MarketTrade(time=1_704_067_262, price=101.5, size=0.3, side='buy'),
            app.state.market_store.get_status('BTCUSDT'),
        )

    monkeypatch.setattr(app.state.market_store, 'stream_next', track_stream_next, raising=False)

    with TestClient(app) as client:
        with client.websocket_connect('/ws/market?symbol=BTCUSDT&interval=1m') as websocket:
            for _ in range(4):
                websocket.receive_json()

            time.sleep(2.2)
            websocket.send_text('ping')
            websocket.receive_json()

    assert stream_calls == 0
