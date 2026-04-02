from __future__ import annotations

import asyncio
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from app.models.schemas import BarEvent, MarketBar, MarketQuote, MarketTrade, QuoteEvent, TradeEvent
from app.services.broadcaster import Broadcaster
from app.services.market_store import MarketStore


SYMBOLS = ('BTCUSDT', 'ETHUSDT', 'SOLUSDT')
BASE_INTERVAL = '1m'
HISTORICAL_BAR_LIMIT = 240
NANOSECONDS_PER_SECOND = 1_000_000_000


class NautilusBridge:
    def __init__(self, market_store: MarketStore, broadcaster: Broadcaster) -> None:
        self.market_store = market_store
        self.broadcaster = broadcaster
        self._running = False
        self._last_error: str | None = None
        self._node: Any | None = None
        self._strategy: Any | None = None
        self._event_loop: asyncio.AbstractEventLoop | None = None
        self._owns_event_loop = False
        self._instrument_ids: list[Any] = []
        self._bar_types: list[Any] = []

    def start(self) -> None:
        if self._running:
            return

        self._event_loop = self._get_running_loop()

        try:
            self._initialize_nautilus()
            self._node.run()
            self._running = True
            self._last_error = None
            self._set_all_statuses(framework_status='running', venue_status='connected')
        except Exception as exc:
            self._running = False
            self._last_error = str(exc)
            self._set_all_statuses(framework_status='error', venue_status='disconnected')
            self._safe_dispose_node()

    def stop(self) -> None:
        if self._node is not None:
            try:
                self._node.stop()
            finally:
                if self._owns_event_loop:
                    self._safe_dispose_node()
                else:
                    self._node = None
                    self._strategy = None
                    self._instrument_ids = []
                    self._bar_types = []

        self._running = False
        self._set_all_statuses(framework_status='stopped', venue_status='disconnected')

    def status_snapshot(self) -> dict[str, str]:
        if self._running:
            framework_status = 'running'
        elif self._last_error:
            framework_status = 'error'
        else:
            framework_status = 'stopped'

        return {
            'frameworkStatus': framework_status,
            'detail': self._last_error or '',
        }

    def normalize_bar(self, bar: Any) -> MarketBar:
        return MarketBar(
            time=self._to_epoch_seconds(bar.ts_event),
            open=float(bar.open),
            high=float(bar.high),
            low=float(bar.low),
            close=float(bar.close),
            volume=float(bar.volume),
        )

    def normalize_quote(self, quote: Any) -> MarketQuote:
        bid = float(quote.bid_price)
        ask = float(quote.ask_price)
        return MarketQuote(
            time=self._to_epoch_seconds(quote.ts_event),
            bid=bid,
            ask=ask,
            spread=round(ask - bid, 8),
            mid=round((bid + ask) / 2, 8),
        )

    def normalize_trade(self, trade: Any) -> MarketTrade:
        side_name = getattr(trade.aggressor_side, 'name', '')
        if side_name == 'BUYER':
            side = 'buy'
        elif side_name == 'SELLER':
            side = 'sell'
        else:
            side = 'unknown'

        return MarketTrade(
            time=self._to_epoch_seconds(trade.ts_event),
            price=float(trade.price),
            size=float(trade.size),
            side=side,
        )

    def record_bar(self, bar: Any) -> dict[str, Any]:
        symbol = self._symbol_from_bar(bar)
        interval = self._interval_from_bar(bar)
        normalized = self.normalize_bar(bar)

        self.market_store.append_bar(symbol=symbol, interval=interval, bar=normalized)
        payload = BarEvent(symbol=symbol, interval=interval, data=normalized).model_dump()
        self._schedule_broadcast(payload)
        return payload

    def record_quote(self, quote: Any) -> dict[str, Any]:
        symbol = self._symbol_from_instrument(quote.instrument_id)
        normalized = self.normalize_quote(quote)

        self.market_store.set_quote(symbol=symbol, quote=normalized)
        payload = QuoteEvent(symbol=symbol, data=normalized).model_dump()
        self._schedule_broadcast(payload)
        return payload

    def record_trade(self, trade: Any) -> dict[str, Any]:
        symbol = self._symbol_from_instrument(trade.instrument_id)
        normalized = self.normalize_trade(trade)

        self.market_store.set_trade(symbol=symbol, trade=normalized)
        payload = TradeEvent(symbol=symbol, data=normalized).model_dump()
        self._schedule_broadcast(payload)
        return payload

    def record_historical_data(self, data: Any) -> None:
        if not self._is_bar_payload(data):
            return

        symbol = self._symbol_from_bar(data)
        interval = self._interval_from_bar(data)
        normalized = self.normalize_bar(data)
        self.market_store.append_bar(symbol=symbol, interval=interval, bar=normalized)

    def _start_market_data(self, strategy: Any, now: datetime | None = None) -> None:
        for instrument_id in self._instrument_ids:
            strategy.subscribe_quote_ticks(instrument_id)
            strategy.subscribe_trade_ticks(instrument_id)

        historical_start = self._historical_bars_start(now)
        for bar_type in self._bar_types:
            strategy.request_bars(
                bar_type,
                start=historical_start,
                limit=HISTORICAL_BAR_LIMIT,
            )
            strategy.subscribe_bars(bar_type)

    def _initialize_nautilus(self) -> None:
        if self._node is not None:
            return

        self._ensure_nautilus_on_path()

        from nautilus_trader.adapters.binance import BINANCE
        from nautilus_trader.adapters.binance import BinanceAccountType
        from nautilus_trader.adapters.binance import BinanceDataClientConfig
        from nautilus_trader.adapters.binance import BinanceLiveDataClientFactory
        from nautilus_trader.config import InstrumentProviderConfig
        from nautilus_trader.config import LoggingConfig
        from nautilus_trader.config import TradingNodeConfig
        from nautilus_trader.live.node import TradingNode
        from nautilus_trader.model import BarType
        from nautilus_trader.model.identifiers import InstrumentId
        from nautilus_trader.model.identifiers import TraderId
        from nautilus_trader.trading import Strategy
        from nautilus_trader.trading.config import StrategyConfig

        bridge = self

        class MarketDataBridgeStrategy(Strategy):
            def __init__(self) -> None:
                super().__init__(StrategyConfig())

            def on_start(self) -> None:
                bridge._start_market_data(self)

            def on_historical_data(self, data: Any) -> None:
                bridge.record_historical_data(data)

            def on_bar(self, bar: Any) -> None:
                bridge.record_bar(bar)

            def on_quote_tick(self, quote: Any) -> None:
                bridge.record_quote(quote)

            def on_trade_tick(self, trade: Any) -> None:
                bridge.record_trade(trade)

        self._instrument_ids = [InstrumentId.from_str(f'{symbol}.BINANCE') for symbol in SYMBOLS]
        self._bar_types = [
            BarType.from_str(f'{instrument_id}-1-MINUTE-LAST-EXTERNAL') for instrument_id in self._instrument_ids
        ]

        config = TradingNodeConfig(
            trader_id=TraderId('DASHBOARD-001'),
            logging=LoggingConfig(log_level='ERROR', use_pyo3=True),
            data_clients={
                BINANCE: BinanceDataClientConfig(
                    api_key=None,
                    api_secret=None,
                    account_type=BinanceAccountType.SPOT,
                    instrument_provider=InstrumentProviderConfig(load_ids=frozenset(self._instrument_ids)),
                ),
            },
            timeout_connection=20.0,
            timeout_disconnection=10.0,
            timeout_post_stop=1.0,
        )

        self._event_loop = self._ensure_event_loop()
        self._node = TradingNode(config=config, loop=self._event_loop)
        self._strategy = MarketDataBridgeStrategy()
        self._node.trader.add_strategy(self._strategy)
        self._node.add_data_client_factory(BINANCE, BinanceLiveDataClientFactory)
        self._node.build()

    def _safe_dispose_node(self) -> None:
        if self._node is not None and hasattr(self._node, 'dispose'):
            self._node.dispose()

        self._node = None
        self._strategy = None
        self._instrument_ids = []
        self._bar_types = []
        if self._owns_event_loop and self._event_loop is not None and not self._event_loop.is_running():
            self._event_loop.close()
            self._event_loop = None
            self._owns_event_loop = False

    def _set_all_statuses(self, *, framework_status: str, venue_status: str) -> None:
        for symbol in SYMBOLS:
            self.market_store.set_runtime_status(
                symbol=symbol,
                framework_status=framework_status,
                venue_status=venue_status,
            )

    def _schedule_broadcast(self, payload: dict[str, Any]) -> None:
        if self._event_loop is None or not self._event_loop.is_running():
            return

        asyncio.run_coroutine_threadsafe(self.broadcaster.broadcast(payload), self._event_loop)

    @staticmethod
    def _to_epoch_seconds(timestamp_ns: int) -> int:
        return timestamp_ns // NANOSECONDS_PER_SECOND

    @staticmethod
    def _symbol_from_instrument(instrument_id: Any) -> str:
        return str(instrument_id.symbol)

    def _symbol_from_bar(self, bar: Any) -> str:
        return self._symbol_from_instrument(bar.bar_type.instrument_id)

    @staticmethod
    def _interval_from_bar(bar: Any) -> str:
        parts = str(bar.bar_type).split('-')
        if len(parts) < 3:
            raise ValueError(f'Unsupported bar type: {bar.bar_type}')

        step = parts[1]
        unit = parts[2]
        if unit == 'MINUTE':
            return f'{step}m'
        if unit == 'HOUR':
            return f'{step}h'
        if unit == 'DAY':
            return f'{step}d'
        raise ValueError(f'Unsupported bar type unit: {unit}')

    @staticmethod
    def _get_running_loop() -> asyncio.AbstractEventLoop | None:
        try:
            return asyncio.get_running_loop()
        except RuntimeError:
            return None

    def _ensure_event_loop(self) -> asyncio.AbstractEventLoop:
        if self._event_loop is not None:
            return self._event_loop

        running_loop = self._get_running_loop()
        if running_loop is not None:
            self._owns_event_loop = False
            return running_loop

        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        self._owns_event_loop = True
        return loop

    @staticmethod
    def _ensure_nautilus_on_path() -> None:
        repo_root = Path(__file__).resolve().parents[3] / 'nautilus_trader'
        if repo_root.exists():
            repo_root_str = str(repo_root)
            if repo_root_str not in sys.path:
                sys.path.insert(0, repo_root_str)

    @staticmethod
    def _historical_bars_start(now: datetime | None = None) -> datetime:
        reference = now or datetime.now(tz=UTC)
        if reference.tzinfo is None:
            reference = reference.replace(tzinfo=UTC)
        return reference - timedelta(minutes=HISTORICAL_BAR_LIMIT)

    @staticmethod
    def _is_bar_payload(data: Any) -> bool:
        return all(hasattr(data, attr) for attr in ('bar_type', 'open', 'high', 'low', 'close', 'volume'))
