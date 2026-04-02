from __future__ import annotations

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.models.schemas import BarEvent, QuoteEvent, StatusEvent, TimeframeOption, TradeEvent
from app.services.broadcaster import Broadcaster
from app.services.market_store import MarketStore

router = APIRouter(tags=['market-ws'])


def _store(websocket: WebSocket) -> MarketStore:
    return websocket.app.state.market_store


def _broadcaster(websocket: WebSocket) -> Broadcaster:
    return websocket.app.state.broadcaster


def _connected_status(store: MarketStore, symbol: str, interval: TimeframeOption):
    return store.get_status(symbol, interval).model_copy(update={'wsStatus': 'connected'})


@router.websocket('/ws/market')
async def market_socket(websocket: WebSocket, symbol: str = 'BTCUSDT', interval: TimeframeOption = '1m') -> None:
    broadcaster = _broadcaster(websocket)
    store = _store(websocket)

    if symbol not in {instrument.symbol for instrument in store.get_instruments()}:
        await websocket.close(code=1008, reason=f'Unknown symbol: {symbol}')
        return

    await broadcaster.connect(websocket, symbol=symbol, interval=interval)
    try:
        status = _connected_status(store, symbol, interval)
        quote = store.get_quote(symbol, interval)
        trade = store.get_trade(symbol, interval)
        bar = store.get_bars(symbol=symbol, interval=interval, limit=1)[-1]

        await websocket.send_json(StatusEvent(symbol=symbol, data=status).model_dump())
        await websocket.send_json(QuoteEvent(symbol=symbol, data=quote).model_dump())
        await websocket.send_json(TradeEvent(symbol=symbol, data=trade).model_dump())
        await websocket.send_json(BarEvent(symbol=symbol, interval=interval, data=bar).model_dump())

        while True:
            message = await websocket.receive_text()
            if message.lower() == 'ping':
                await websocket.send_json(StatusEvent(symbol=symbol, data=_connected_status(store, symbol, interval)).model_dump())
    except WebSocketDisconnect:
        pass
    finally:
        broadcaster.disconnect(websocket)
