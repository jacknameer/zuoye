from __future__ import annotations

from datetime import UTC, datetime

from app.models.schemas import InstrumentItem, MarketBar, MarketQuote, MarketStatus, MarketTrade


ROLLING_WINDOW_SIZE = 240
SUPPORTED_BASE_INTERVAL = '1m'


class MarketStore:
    def __init__(self) -> None:
        self._instruments = [
            InstrumentItem(symbol='BTCUSDT', label='Bitcoin / USDT', venue='BINANCE', interval='1m'),
            InstrumentItem(symbol='ETHUSDT', label='Ethereum / USDT', venue='BINANCE', interval='1m'),
            InstrumentItem(symbol='SOLUSDT', label='Solana / USDT', venue='BINANCE', interval='1m'),
        ]
        self._bars_1m_by_symbol: dict[str, list[MarketBar]] = {item.symbol: [] for item in self._instruments}
        self._quotes_by_symbol: dict[str, MarketQuote] = {}
        self._trades_by_symbol: dict[str, MarketTrade] = {}
        self._status_by_symbol: dict[str, MarketStatus] = {
            item.symbol: self._empty_status() for item in self._instruments
        }

    def get_instruments(self) -> list[InstrumentItem]:
        return list(self._instruments)

    def seed_historical_bars(self, *, symbol: str, interval: str, bars: list[MarketBar]) -> None:
        self._require_symbol(symbol)
        self._require_base_interval(interval)

        normalized = sorted(bars, key=lambda bar: bar.time)[-ROLLING_WINDOW_SIZE:]
        self._bars_1m_by_symbol[symbol] = normalized

        if normalized:
            self.set_runtime_status(symbol=symbol, last_bar_time=normalized[-1].time)

    def append_bar(self, *, symbol: str, interval: str, bar: MarketBar) -> None:
        self._require_symbol(symbol)
        self._require_base_interval(interval)

        series = list(self._bars_1m_by_symbol[symbol])
        if series and series[-1].time == bar.time:
            series[-1] = bar
        else:
            series.append(bar)

        trimmed = series[-ROLLING_WINDOW_SIZE:]
        self._bars_1m_by_symbol[symbol] = trimmed
        self.set_runtime_status(symbol=symbol, last_bar_time=bar.time)

    def get_bars(self, symbol: str, interval: str, limit: int = 50) -> list[MarketBar]:
        self._require_symbol(symbol)
        self._require_interval(interval)

        series = self._bars_1m_by_symbol[symbol]
        if interval == SUPPORTED_BASE_INTERVAL:
            return series[-limit:]

        aggregated = self._aggregate_bars(series=series, interval=interval)
        return aggregated[-limit:]

    def set_quote(self, *, symbol: str, quote: MarketQuote) -> None:
        self._require_symbol(symbol)
        self._quotes_by_symbol[symbol] = quote
        self.set_runtime_status(symbol=symbol, last_quote_time=quote.time)

    def get_quote(self, symbol: str, interval: str = SUPPORTED_BASE_INTERVAL) -> MarketQuote:
        self._require_symbol(symbol)
        self._require_interval(interval)
        return self._quotes_by_symbol.get(symbol, MarketQuote(time=0, bid=0.0, ask=0.0, spread=0.0, mid=0.0))

    def set_trade(self, *, symbol: str, trade: MarketTrade) -> None:
        self._require_symbol(symbol)
        self._trades_by_symbol[symbol] = trade
        self.set_runtime_status(symbol=symbol, last_trade_time=trade.time)

    def get_trade(self, symbol: str, interval: str = SUPPORTED_BASE_INTERVAL) -> MarketTrade:
        self._require_symbol(symbol)
        self._require_interval(interval)
        return self._trades_by_symbol.get(symbol, MarketTrade(time=0, price=0.0, size=0.0, side='unknown'))

    def set_runtime_status(
        self,
        *,
        symbol: str,
        framework_status: str | None = None,
        venue_status: str | None = None,
        ws_status: str | None = None,
        replay_mode: str | None = None,
        last_bar_time: int | None = None,
        last_quote_time: int | None = None,
        last_trade_time: int | None = None,
    ) -> None:
        self._require_symbol(symbol)

        current = self._status_by_symbol[symbol]
        self._status_by_symbol[symbol] = MarketStatus(
            frameworkStatus=framework_status or current.frameworkStatus,
            venueStatus=venue_status or current.venueStatus,
            wsStatus=ws_status or current.wsStatus,
            replayMode=replay_mode or current.replayMode,
            lastBarTime=self._format_timestamp(last_bar_time) if last_bar_time is not None else current.lastBarTime,
            lastQuoteTime=self._format_timestamp(last_quote_time)
            if last_quote_time is not None
            else current.lastQuoteTime,
            lastTradeTime=self._format_timestamp(last_trade_time)
            if last_trade_time is not None
            else current.lastTradeTime,
        )

    def get_status(self, symbol: str, interval: str = SUPPORTED_BASE_INTERVAL) -> MarketStatus:
        self._require_symbol(symbol)
        self._require_interval(interval)
        return self._status_by_symbol[symbol]

    def has_symbol(self, symbol: str) -> bool:
        return any(item.symbol == symbol for item in self._instruments)

    def _aggregate_bars(self, *, series: list[MarketBar], interval: str) -> list[MarketBar]:
        bucket_seconds = self._interval_to_seconds(interval)
        aggregated: list[MarketBar] = []

        current_bucket_start: int | None = None
        current_bucket: list[MarketBar] = []

        for bar in series:
            bucket_start = bar.time - (bar.time % bucket_seconds)
            if current_bucket_start != bucket_start:
                if current_bucket:
                    aggregated.append(self._merge_bucket(current_bucket_start, current_bucket))
                current_bucket_start = bucket_start
                current_bucket = [bar]
                continue

            current_bucket.append(bar)

        if current_bucket and current_bucket_start is not None:
            aggregated.append(self._merge_bucket(current_bucket_start, current_bucket))

        return aggregated

    @staticmethod
    def _merge_bucket(bucket_start: int, bars: list[MarketBar]) -> MarketBar:
        return MarketBar(
            time=bucket_start,
            open=bars[0].open,
            high=max(bar.high for bar in bars),
            low=min(bar.low for bar in bars),
            close=bars[-1].close,
            volume=round(sum(bar.volume for bar in bars), 2),
        )

    @staticmethod
    def _empty_status() -> MarketStatus:
        return MarketStatus(
            frameworkStatus='starting',
            venueStatus='reconnecting',
            wsStatus='disconnected',
            replayMode='off',
            lastBarTime='',
            lastQuoteTime='',
            lastTradeTime='',
        )

    def _require_symbol(self, symbol: str) -> None:
        if not self.has_symbol(symbol):
            raise KeyError(f'Unknown symbol: {symbol}')

    @staticmethod
    def _require_base_interval(interval: str) -> None:
        if interval != SUPPORTED_BASE_INTERVAL:
            raise ValueError(f'Unsupported base interval: {interval}')

    @staticmethod
    def _require_interval(interval: str) -> None:
        if interval not in {'1m', '5m', '15m', '30m', '1h'}:
            raise ValueError(f'Unsupported interval: {interval}')

    @staticmethod
    def _interval_to_seconds(interval: str) -> int:
        normalized = interval.strip().lower()
        if normalized.endswith('m') and normalized[:-1].isdigit():
            return int(normalized[:-1]) * 60
        if normalized.endswith('h') and normalized[:-1].isdigit():
            return int(normalized[:-1]) * 3_600
        raise ValueError(f'Unsupported interval: {interval}')

    @staticmethod
    def _format_timestamp(timestamp: int | None) -> str:
        if timestamp is None:
            return ''

        return datetime.fromtimestamp(timestamp, tz=UTC).strftime('%Y-%m-%d %H:%M:%S')
