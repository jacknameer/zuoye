from __future__ import annotations

from datetime import UTC, datetime, timedelta
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(PROJECT_ROOT / 'nautilus_trader'))

from app.bridge.nautilus_bridge import NautilusBridge
from app.models.schemas import MarketBar, MarketQuote, MarketTrade
from app.services.broadcaster import Broadcaster
from app.services.market_store import MarketStore
from nautilus_trader.model import Bar, BarType, InstrumentId, Price, Quantity, QuoteTick, TradeTick
from nautilus_trader.model.enums import AggressorSide
from nautilus_trader.model.identifiers import TradeId


def make_bridge() -> NautilusBridge:
    return NautilusBridge(market_store=MarketStore(), broadcaster=Broadcaster())


def make_bar(ts_event: int = 1_704_067_200_000_000_000) -> Bar:
    return Bar(
        BarType.from_str('BTCUSDT.BINANCE-1-MINUTE-LAST-EXTERNAL'),
        Price.from_str('100'),
        Price.from_str('101'),
        Price.from_str('99'),
        Price.from_str('100.5'),
        Quantity.from_str('12.3'),
        ts_event,
        ts_event,
    )


def make_quote(ts_event: int = 1_704_067_201_000_000_000) -> QuoteTick:
    instrument_id = InstrumentId.from_str('BTCUSDT.BINANCE')
    return QuoteTick(
        instrument_id,
        Price.from_str('100'),
        Price.from_str('101'),
        Quantity.from_str('2'),
        Quantity.from_str('3'),
        ts_event,
        ts_event,
    )


def make_trade(
    ts_event: int = 1_704_067_202_000_000_000,
    aggressor_side: AggressorSide = AggressorSide.BUYER,
) -> TradeTick:
    instrument_id = InstrumentId.from_str('BTCUSDT.BINANCE')
    return TradeTick(
        instrument_id,
        Price.from_str('100.5'),
        Quantity.from_str('0.25'),
        aggressor_side,
        TradeId('trade-1'),
        ts_event,
        ts_event,
    )


class FakeStrategy:
    def __init__(self) -> None:
        self.quote_subscriptions: list[InstrumentId] = []
        self.trade_subscriptions: list[InstrumentId] = []
        self.bar_subscriptions: list[BarType] = []
        self.bar_requests: list[tuple[BarType, dict[str, object]]] = []

    def subscribe_quote_ticks(self, instrument_id: InstrumentId) -> None:
        self.quote_subscriptions.append(instrument_id)

    def subscribe_trade_ticks(self, instrument_id: InstrumentId) -> None:
        self.trade_subscriptions.append(instrument_id)

    def request_bars(self, bar_type: BarType, **kwargs: object) -> None:
        self.bar_requests.append((bar_type, kwargs))

    def subscribe_bars(self, bar_type: BarType) -> None:
        self.bar_subscriptions.append(bar_type)


def test_normalize_bar_maps_nautilus_bar_to_market_bar() -> None:
    bridge = make_bridge()

    normalized = bridge.normalize_bar(make_bar())

    assert normalized == MarketBar(time=1_704_067_200, open=100.0, high=101.0, low=99.0, close=100.5, volume=12.3)


def test_normalize_quote_maps_nautilus_quote_to_market_quote() -> None:
    bridge = make_bridge()

    normalized = bridge.normalize_quote(make_quote())

    assert normalized == MarketQuote(time=1_704_067_201, bid=100.0, ask=101.0, spread=1.0, mid=100.5)


def test_normalize_trade_maps_aggressor_side_to_market_trade() -> None:
    bridge = make_bridge()

    normalized = bridge.normalize_trade(make_trade())

    assert normalized == MarketTrade(time=1_704_067_202, price=100.5, size=0.25, side='buy')


def test_recording_market_data_updates_store_snapshots_and_status() -> None:
    bridge = make_bridge()

    bridge.record_bar(make_bar())
    bridge.record_quote(make_quote())
    bridge.record_trade(make_trade(aggressor_side=AggressorSide.SELLER))

    assert bridge.market_store.get_bars('BTCUSDT', '1m', 1) == [
        MarketBar(time=1_704_067_200, open=100.0, high=101.0, low=99.0, close=100.5, volume=12.3)
    ]
    assert bridge.market_store.get_quote('BTCUSDT') == MarketQuote(
        time=1_704_067_201,
        bid=100.0,
        ask=101.0,
        spread=1.0,
        mid=100.5,
    )
    assert bridge.market_store.get_trade('BTCUSDT') == MarketTrade(
        time=1_704_067_202,
        price=100.5,
        size=0.25,
        side='sell',
    )

    status = bridge.market_store.get_status('BTCUSDT')
    assert status.lastBarTime == '2024-01-01 00:00:00'
    assert status.lastQuoteTime == '2024-01-01 00:00:01'
    assert status.lastTradeTime == '2024-01-01 00:00:02'


def test_start_market_data_requests_historical_bars_with_start_timestamp() -> None:
    bridge = make_bridge()
    instrument_id = InstrumentId.from_str('BTCUSDT.BINANCE')
    bar_type = BarType.from_str('BTCUSDT.BINANCE-1-MINUTE-LAST-EXTERNAL')
    strategy = FakeStrategy()
    reference_now = datetime(2026, 4, 2, 4, 0, tzinfo=UTC)

    bridge._instrument_ids = [instrument_id]
    bridge._bar_types = [bar_type]

    bridge._start_market_data(strategy, now=reference_now)

    assert strategy.quote_subscriptions == [instrument_id]
    assert strategy.trade_subscriptions == [instrument_id]
    assert strategy.bar_subscriptions == [bar_type]
    assert strategy.bar_requests == [
        (
            bar_type,
            {
                'start': reference_now - timedelta(minutes=240),
                'limit': 240,
            },
        ),
    ]


def test_record_historical_data_updates_market_store_for_bar_payloads() -> None:
    bridge = make_bridge()

    bridge.record_historical_data(make_bar())

    assert bridge.market_store.get_bars('BTCUSDT', '1m', 1) == [
        MarketBar(time=1_704_067_200, open=100.0, high=101.0, low=99.0, close=100.5, volume=12.3)
    ]


def test_initialize_nautilus_strategy_routes_quote_and_trade_ticks_into_store() -> None:
    bridge = make_bridge()

    bridge._initialize_nautilus()
    bridge._strategy.on_quote_tick(make_quote())
    bridge._strategy.on_trade_tick(make_trade(aggressor_side=AggressorSide.SELLER))

    assert bridge.market_store.get_quote('BTCUSDT') == MarketQuote(
        time=1_704_067_201,
        bid=100.0,
        ask=101.0,
        spread=1.0,
        mid=100.5,
    )
    assert bridge.market_store.get_trade('BTCUSDT') == MarketTrade(
        time=1_704_067_202,
        price=100.5,
        size=0.25,
        side='sell',
    )

    bridge._safe_dispose_node()


def test_initialize_nautilus_builds_a_real_strategy_instance() -> None:
    bridge = make_bridge()

    bridge._initialize_nautilus()

    assert bridge._node is not None
    assert bridge._strategy is not None
    assert hasattr(bridge._strategy, 'on_bar')
    assert hasattr(bridge._strategy, 'on_quote_tick')
    assert hasattr(bridge._strategy, 'on_trade_tick')

    bridge._safe_dispose_node()
