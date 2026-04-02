from __future__ import annotations

from typing import Literal

from pydantic import BaseModel


TimeframeOption = Literal['1m', '5m', '15m', '30m', '1h', '1d']


class InstrumentItem(BaseModel):
    symbol: str
    label: str
    venue: str
    interval: TimeframeOption


class MarketBar(BaseModel):
    time: int
    open: float
    high: float
    low: float
    close: float
    volume: float


class MarketStatus(BaseModel):
    frameworkStatus: Literal['starting', 'running', 'stopped', 'error']
    venueStatus: Literal['connected', 'reconnecting', 'disconnected']
    wsStatus: Literal['connected', 'connecting', 'disconnected']
    replayMode: Literal['on', 'off']
    lastBarTime: str
    lastQuoteTime: str
    lastTradeTime: str


class MarketQuote(BaseModel):
    time: int
    bid: float
    ask: float
    spread: float
    mid: float


class MarketTrade(BaseModel):
    time: int
    price: float
    size: float
    side: Literal['buy', 'sell', 'unknown']


class BarEvent(BaseModel):
    type: Literal['bar'] = 'bar'
    symbol: str
    interval: TimeframeOption
    data: MarketBar


class QuoteEvent(BaseModel):
    type: Literal['quote'] = 'quote'
    symbol: str
    data: MarketQuote


class TradeEvent(BaseModel):
    type: Literal['trade'] = 'trade'
    symbol: str
    data: MarketTrade


class StatusEvent(BaseModel):
    type: Literal['status'] = 'status'
    symbol: str
    data: MarketStatus
