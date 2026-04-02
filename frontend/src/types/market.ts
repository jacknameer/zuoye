export type TimeframeOption = '1m' | '5m' | '15m' | '30m' | '1h'

export type InstrumentItem = {
  symbol: string
  label: string
  venue: string
  interval: TimeframeOption
}

export type MarketBar = {
  time: number
  open: number
  high: number
  low: number
  close: number
  volume: number
}

export type MarketQuote = {
  time: number
  bid: number
  ask: number
  spread: number
  mid: number
}

export type MarketTrade = {
  time: number
  price: number
  size: number
  side: 'buy' | 'sell' | 'unknown'
}

export type MarketStatus = {
  frameworkStatus: 'starting' | 'running' | 'stopped' | 'error'
  venueStatus: 'connected' | 'reconnecting' | 'disconnected'
  wsStatus: 'connected' | 'connecting' | 'disconnected'
  replayMode: 'on' | 'off'
  lastBarTime: string
  lastQuoteTime: string
  lastTradeTime: string
}

export type WebSocketPayload =
  | {
      type: 'bar'
      symbol: string
      interval: TimeframeOption
      data: MarketBar
    }
  | {
      type: 'quote'
      symbol: string
      data: MarketQuote
    }
  | {
      type: 'trade'
      symbol: string
      data: MarketTrade
    }
  | {
      type: 'status'
      symbol: string
      data: MarketStatus
    }
