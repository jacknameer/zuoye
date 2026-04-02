from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query, Request

from app.models.schemas import InstrumentItem, MarketBar, MarketStatus, TimeframeOption
from app.services.market_store import MarketStore

router = APIRouter(prefix='/api', tags=['market'])
SUPPORTED_LIVE_INTERVALS = {'1m', '5m', '15m', '30m', '1h'}


def _store(request: Request) -> MarketStore:
    return request.app.state.market_store


def _ensure_symbol_supported(store: MarketStore, symbol: str) -> None:
    if symbol not in {instrument.symbol for instrument in store.get_instruments()}:
        raise HTTPException(status_code=404, detail=f'Unknown symbol: {symbol}')


def _ensure_interval_supported(interval: TimeframeOption) -> None:
    if interval not in SUPPORTED_LIVE_INTERVALS:
        raise HTTPException(status_code=400, detail=f'Unsupported live interval: {interval}')


@router.get('/instruments', response_model=list[InstrumentItem])
async def instruments(request: Request) -> list[InstrumentItem]:
    return _store(request).get_instruments()


@router.get('/bars', response_model=list[MarketBar])
async def bars(
    request: Request,
    symbol: str = 'BTCUSDT',
    interval: TimeframeOption = '1m',
    limit: int = Query(50, ge=1, le=500),
) -> list[MarketBar]:
    store = _store(request)

    _ensure_symbol_supported(store, symbol)
    _ensure_interval_supported(interval)

    return store.get_bars(symbol=symbol, interval=interval, limit=limit)


@router.get('/status', response_model=MarketStatus)
async def status(
    request: Request,
    symbol: str = 'BTCUSDT',
    interval: TimeframeOption = '1m',
) -> MarketStatus:
    store = _store(request)

    _ensure_symbol_supported(store, symbol)
    _ensure_interval_supported(interval)

    return store.get_status(symbol=symbol, interval=interval)
