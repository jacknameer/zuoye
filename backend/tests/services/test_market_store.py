from __future__ import annotations

import sys
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.models.schemas import MarketBar, MarketQuote, MarketTrade
from app.services.market_store import MarketStore


BASE_TIME = 1_704_067_200


def make_bar(index: int, *, base_time: int = BASE_TIME, open_price: float = 100.0) -> MarketBar:
    time = base_time + index * 60
    open_value = round(open_price + index, 2)
    close_value = round(open_value + 0.5, 2)
    return MarketBar(
        time=time,
        open=open_value,
        high=round(close_value + 1.0, 2),
        low=round(open_value - 1.0, 2),
        close=close_value,
        volume=round(10.0 + index, 2),
    )


def make_bars(count: int, *, base_time: int = BASE_TIME, open_price: float = 100.0) -> list[MarketBar]:
    return [make_bar(index, base_time=base_time, open_price=open_price) for index in range(count)]


def test_seed_historical_bars_replaces_symbol_series() -> None:
    store = MarketStore()
    bars = make_bars(3)

    store.seed_historical_bars(symbol='BTCUSDT', interval='1m', bars=bars)

    assert store.get_bars(symbol='BTCUSDT', interval='1m', limit=10) == bars


def test_append_bar_replaces_latest_bar_when_timestamp_matches() -> None:
    store = MarketStore()
    bars = make_bars(3)
    revised_last_bar = MarketBar(
        time=bars[-1].time,
        open=222.0,
        high=225.0,
        low=220.0,
        close=224.0,
        volume=77.0,
    )

    store.seed_historical_bars(symbol='BTCUSDT', interval='1m', bars=bars)
    store.append_bar(symbol='BTCUSDT', interval='1m', bar=revised_last_bar)

    assert store.get_bars(symbol='BTCUSDT', interval='1m', limit=10) == [*bars[:-1], revised_last_bar]


def test_append_bar_trims_rolling_window_to_240_bars() -> None:
    store = MarketStore()
    bars = make_bars(240)
    next_bar = make_bar(240)

    store.seed_historical_bars(symbol='BTCUSDT', interval='1m', bars=bars)
    store.append_bar(symbol='BTCUSDT', interval='1m', bar=next_bar)

    latest_bars = store.get_bars(symbol='BTCUSDT', interval='1m', limit=500)

    assert len(latest_bars) == 240
    assert latest_bars[0] == bars[1]
    assert latest_bars[-1] == next_bar


def test_get_bars_aggregates_1m_series_to_5m() -> None:
    store = MarketStore()
    bars = make_bars(10)

    store.seed_historical_bars(symbol='BTCUSDT', interval='1m', bars=bars)

    aggregated = store.get_bars(symbol='BTCUSDT', interval='5m', limit=10)

    assert aggregated == [
        MarketBar(
            time=bars[0].time,
            open=bars[0].open,
            high=max(bar.high for bar in bars[:5]),
            low=min(bar.low for bar in bars[:5]),
            close=bars[4].close,
            volume=round(sum(bar.volume for bar in bars[:5]), 2),
        ),
        MarketBar(
            time=bars[5].time,
            open=bars[5].open,
            high=max(bar.high for bar in bars[5:10]),
            low=min(bar.low for bar in bars[5:10]),
            close=bars[9].close,
            volume=round(sum(bar.volume for bar in bars[5:10]), 2),
        ),
    ]


def test_store_preserves_latest_quote_and_trade_snapshots() -> None:
    store = MarketStore()
    quote = MarketQuote(time=BASE_TIME + 1, bid=101.0, ask=101.5, spread=0.5, mid=101.25)
    trade = MarketTrade(time=BASE_TIME + 2, price=101.3, size=0.42, side='buy')

    store.set_quote(symbol='BTCUSDT', quote=quote)
    store.set_trade(symbol='BTCUSDT', trade=trade)

    assert store.get_quote(symbol='BTCUSDT') == quote
    assert store.get_trade(symbol='BTCUSDT') == trade
