import type { InstrumentItem, MarketBar, MarketStatus, TimeframeOption } from '../types/market'

const DEFAULT_API_BASE_URL = 'http://127.0.0.1:8000'

function getApiBaseUrl() {
  return import.meta.env.VITE_API_BASE_URL || DEFAULT_API_BASE_URL
}

function buildUrl(path: string, query?: Record<string, string | number | undefined>) {
  const url = new URL(path, getApiBaseUrl())

  if (query) {
    for (const [key, value] of Object.entries(query)) {
      if (value !== undefined) {
        url.searchParams.set(key, String(value))
      }
    }
  }

  return url
}

async function requestJson<T>(path: string, query?: Record<string, string | number | undefined>): Promise<T> {
  const response = await fetch(buildUrl(path, query), {
    headers: {
      Accept: 'application/json',
    },
  })

  if (!response.ok) {
    const detail = await response.text().catch(() => '')
    throw new Error(detail ? `${response.status} ${response.statusText}: ${detail}` : `${response.status} ${response.statusText}`)
  }

  return (await response.json()) as T
}

export async function fetchInstruments(): Promise<InstrumentItem[]> {
  return requestJson<InstrumentItem[]>('/api/instruments')
}

export async function fetchBars(symbol: string, interval: TimeframeOption, limit = 200): Promise<MarketBar[]> {
  return requestJson<MarketBar[]>('/api/bars', { symbol, interval, limit })
}

export async function fetchStatus(symbol: string, interval: TimeframeOption): Promise<MarketStatus> {
  return requestJson<MarketStatus>('/api/status', { symbol, interval })
}
