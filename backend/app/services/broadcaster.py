from __future__ import annotations

from dataclasses import dataclass

from fastapi import WebSocket


@dataclass(slots=True)
class Connection:
    websocket: WebSocket
    symbol: str
    interval: str


class Broadcaster:
    def __init__(self) -> None:
        self._connections: list[Connection] = []

    async def connect(self, websocket: WebSocket, *, symbol: str, interval: str) -> None:
        await websocket.accept()
        if all(connection.websocket is not websocket for connection in self._connections):
            self._connections.append(Connection(websocket=websocket, symbol=symbol, interval=interval))

    def disconnect(self, websocket: WebSocket) -> None:
        self._connections = [
            connection for connection in self._connections if connection.websocket is not websocket
        ]

    async def broadcast(self, payload: dict) -> None:
        payload_symbol = payload.get('symbol')
        payload_interval = payload.get('interval')
        payload_type = payload.get('type')

        for connection in list(self._connections):
            if payload_symbol and connection.symbol != payload_symbol:
                continue

            if payload_type == 'bar' and payload_interval and connection.interval != payload_interval:
                continue

            try:
                await connection.websocket.send_json(payload)
            except Exception:
                self.disconnect(connection.websocket)
