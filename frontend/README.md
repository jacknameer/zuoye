# Nautilus Market Dashboard Frontend

Vue 3 + Vite single-page dashboard for the Binance live market window milestone.

## What It Shows

- one active chart at a time
- supported symbols: `BTCUSDT`, `ETHUSDT`, `SOLUSDT`
- supported intervals: `1m`, `5m`, `15m`, `30m`, `1h`
- latest quote and trade snapshot
- framework, venue, and WebSocket connection state
- live window label: `Latest 4h`

## Development

Install dependencies:

```sh
npm install
```

Start the frontend:

```sh
npm run dev
```

By default the frontend expects the backend at:

- REST: `http://127.0.0.1:8000`
- WebSocket: `ws://127.0.0.1:8000/ws/market`

Optional overrides:

- `VITE_API_BASE_URL`
- `VITE_WS_BASE_URL`

## Verification

Type-check and build:

```sh
npm run build
```

## Expected Runtime Flow

1. The page fetches instruments on load.
2. The page requests historical bars for the selected symbol and interval.
3. The page requests current status for the same selection.
4. The page opens `/ws/market` and keeps the chart and side panels updated from live events.
