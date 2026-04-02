import type { MarketStatus, TimeframeOption } from './market'

export const TIMEFRAME_OPTIONS = ['1m', '5m', '15m', '30m', '1h'] as const satisfies readonly TimeframeOption[]

export type RuntimeStatus = {
  framework: MarketStatus['frameworkStatus']
  venue: string
  ws: 'live' | 'offline'
  liveWindow: string
}

export type StatusMetric = {
  label: string
  value: string
  accent: 'blue' | 'green' | 'slate'
}

export type SummaryRow = {
  label: string
  value: string
  tone: 'green' | 'red' | 'slate' | 'blue'
}

export type ConnectionRow = {
  label: string
  value: string
  tone: 'green' | 'blue' | 'slate'
}
