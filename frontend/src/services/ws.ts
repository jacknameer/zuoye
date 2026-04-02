import type { TimeframeOption, WebSocketPayload } from '../types/market'

const DEFAULT_WS_URL = 'ws://127.0.0.1:8000/ws/market'

function getWebSocketBaseUrl() {
  const explicitWsBase = import.meta.env.VITE_WS_BASE_URL
  if (explicitWsBase) {
    return explicitWsBase
  }

  const apiBase = import.meta.env.VITE_API_BASE_URL
  if (apiBase) {
    const url = new URL(apiBase)
    url.protocol = url.protocol === 'https:' ? 'wss:' : 'ws:'
    url.pathname = '/ws/market'
    url.search = ''
    return url.toString()
  }

  return DEFAULT_WS_URL
}

function buildSocketUrl(symbol: string, interval: TimeframeOption) {
  const url = new URL(getWebSocketBaseUrl())
  url.searchParams.set('symbol', symbol)
  url.searchParams.set('interval', interval)
  return url.toString()
}

export type MarketSocketHandlers = {
  onOpen?: () => void
  onClose?: (event: CloseEvent) => void
  onError?: (event: Event) => void
  onMessage?: (payload: WebSocketPayload) => void
}

export type MarketSocketHandle = {
  close: () => void
}

export function createMarketSocket(symbol: string, interval: TimeframeOption, handlers: MarketSocketHandlers = {}): MarketSocketHandle {
  const socket = new WebSocket(buildSocketUrl(symbol, interval))

  socket.addEventListener('open', () => {
    handlers.onOpen?.()
  })

  socket.addEventListener('close', (event) => {
    handlers.onClose?.(event)
  })

  socket.addEventListener('error', (event) => {
    handlers.onError?.(event)
  })

  socket.addEventListener('message', (event) => {
    if (typeof event.data !== 'string') {
      return
    }

    try {
      handlers.onMessage?.(JSON.parse(event.data) as WebSocketPayload)
    } catch {
      // Ignore malformed payloads from the mock socket.
    }
  })

  return {
    close() {
      socket.close()
    },
  }
}
