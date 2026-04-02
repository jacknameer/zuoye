import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import { fetchBars, fetchInstruments, fetchStatus } from '../services/api'
import { createMarketSocket, type MarketSocketHandle } from '../services/ws'
import type {
  InstrumentItem,
  MarketBar,
  MarketQuote,
  MarketStatus,
  MarketTrade,
  TimeframeOption,
  WebSocketPayload,
} from '../types/market'
import type { ConnectionRow, RuntimeStatus, StatusMetric, SummaryRow } from '../types/market-ui'

const defaultInstrument: InstrumentItem = {
  symbol: 'BTCUSDT',
  label: 'BTC / USDT',
  venue: 'BINANCE',
  interval: '1m',
}

const emptyQuote: MarketQuote = {
  time: 0,
  bid: 0,
  ask: 0,
  spread: 0,
  mid: 0,
}

const emptyTrade: MarketTrade = {
  time: 0,
  price: 0,
  size: 0,
  side: 'unknown',
}

const emptyStatus: MarketStatus = {
  frameworkStatus: 'starting',
  venueStatus: 'reconnecting',
  wsStatus: 'connecting',
  replayMode: 'off',
  lastBarTime: '-',
  lastQuoteTime: '-',
  lastTradeTime: '-',
}

type BarsBySymbolInterval = Record<string, Partial<Record<TimeframeOption, MarketBar[]>>>
type QuotesBySymbol = Record<string, MarketQuote>
type TradesBySymbol = Record<string, MarketTrade>
type StatusBySymbolInterval = Record<string, Partial<Record<TimeframeOption, MarketStatus>>>

function cloneStatus(status: MarketStatus): MarketStatus {
  return { ...status }
}

function formatError(error: unknown) {
  return error instanceof Error ? error.message : String(error)
}

export const useMarketStore = defineStore('market', () => {
  const selectedSymbol = ref(defaultInstrument.symbol)
  const selectedInterval = ref<TimeframeOption>('1m')
  const instrumentList = ref<InstrumentItem[]>([])
  const barsBySymbolInterval = ref<BarsBySymbolInterval>({})
  const quotesBySymbol = ref<QuotesBySymbol>({})
  const tradesBySymbol = ref<TradesBySymbol>({})
  const statusBySymbolInterval = ref<StatusBySymbolInterval>({})
  const wsConnected = ref(false)
  const loading = ref(false)
  const error = ref<string | null>(null)

  let selectionRequestId = 0
  let socketSessionId = 0
  let activeSocket: MarketSocketHandle | null = null
  let reconnectTimer: ReturnType<typeof setTimeout> | null = null

  const selectedInstrument = computed<InstrumentItem>(() => {
    return instrumentList.value.find((item) => item.symbol === selectedSymbol.value) ?? defaultInstrument
  })

  const activeStatus = computed<MarketStatus>(() => {
    return statusBySymbolInterval.value[selectedSymbol.value]?.[selectedInterval.value] ?? emptyStatus
  })

  const activeBars = computed<MarketBar[]>(() => {
    return barsBySymbolInterval.value[selectedSymbol.value]?.[selectedInterval.value] ?? []
  })

  const activeQuote = computed<MarketQuote>(() => {
    return quotesBySymbol.value[selectedSymbol.value] ?? emptyQuote
  })

  const activeTrade = computed<MarketTrade>(() => {
    return tradesBySymbol.value[selectedSymbol.value] ?? emptyTrade
  })

  const runtimeStatus = computed<RuntimeStatus>(() => ({
    framework: activeStatus.value.frameworkStatus,
    venue: `${selectedInstrument.value.symbol} @ ${selectedInstrument.value.venue}`,
    ws: wsConnected.value ? 'live' : 'offline',
    liveWindow: 'Latest 4h',
  }))

  const statusMetrics = computed<StatusMetric[]>(() => [
    { label: 'Framework Status', value: activeStatus.value.frameworkStatus, accent: 'blue' },
    { label: 'Venue Status', value: activeStatus.value.venueStatus, accent: 'green' },
    { label: 'WebSocket', value: activeStatus.value.wsStatus, accent: 'green' },
    { label: 'Selected Symbol', value: selectedSymbol.value, accent: 'slate' },
    { label: 'Last Bar', value: activeStatus.value.lastBarTime, accent: 'blue' },
    { label: 'Last Quote', value: activeStatus.value.lastQuoteTime, accent: 'blue' },
    { label: 'Last Trade', value: activeStatus.value.lastTradeTime, accent: 'blue' },
    { label: 'Interval', value: selectedInterval.value, accent: 'slate' },
  ])

  const quoteRows = computed<SummaryRow[]>(() => [
    { label: 'Best Bid', value: activeQuote.value.bid.toFixed(2), tone: 'green' },
    { label: 'Best Ask', value: activeQuote.value.ask.toFixed(2), tone: 'red' },
    { label: 'Spread', value: activeQuote.value.spread.toFixed(2), tone: 'slate' },
    { label: 'Mid', value: activeQuote.value.mid.toFixed(2), tone: 'blue' },
  ])

  const tradeRows = computed<SummaryRow[]>(() => [
    { label: 'Last Trade', value: activeTrade.value.price.toFixed(2), tone: 'green' },
    { label: 'Size', value: `${activeTrade.value.size.toFixed(2)} BTC`, tone: 'slate' },
    { label: 'Side', value: activeTrade.value.side, tone: activeTrade.value.side === 'buy' ? 'green' : 'red' },
    { label: 'Notional', value: '$22,792.00', tone: 'blue' },
  ])

  const connectionInfo = computed<ConnectionRow[]>(() => [
    {
      label: 'Nautilus bridge',
      value: activeStatus.value.venueStatus === 'connected' ? 'connected' : 'reconnecting',
      tone: activeStatus.value.venueStatus === 'connected' ? 'green' : 'blue',
    },
    {
      label: 'FastAPI socket',
      value: wsConnected.value ? 'connected' : 'disconnected',
      tone: wsConnected.value ? 'green' : 'blue',
    },
    { label: 'Live window', value: 'Latest 4h', tone: 'slate' },
    { label: 'Errors', value: error.value ? '1' : '0', tone: 'blue' },
  ])

  function setBars(symbol: string, interval: TimeframeOption, nextBars: MarketBar[]) {
    barsBySymbolInterval.value = {
      ...barsBySymbolInterval.value,
      [symbol]: {
        ...barsBySymbolInterval.value[symbol],
        [interval]: nextBars,
      },
    }
  }

  function setLatestQuote(symbol: string, nextQuote: MarketQuote) {
    quotesBySymbol.value = {
      ...quotesBySymbol.value,
      [symbol]: nextQuote,
    }
  }

  function setLatestTrade(symbol: string, nextTrade: MarketTrade) {
    tradesBySymbol.value = {
      ...tradesBySymbol.value,
      [symbol]: nextTrade,
    }
  }

  function setStatus(symbol: string, interval: TimeframeOption, nextStatus: MarketStatus) {
    const currentStatus = statusBySymbolInterval.value[symbol]?.[interval] ?? emptyStatus

    statusBySymbolInterval.value = {
      ...statusBySymbolInterval.value,
      [symbol]: {
        ...statusBySymbolInterval.value[symbol],
        [interval]: {
          ...currentStatus,
          ...nextStatus,
        },
      },
    }
  }

  function updateSocketState(
    symbol: string,
    interval: TimeframeOption,
    nextState: MarketStatus['wsStatus'],
    nextError: string | null = error.value,
  ) {
    wsConnected.value = nextState === 'connected'
    error.value = nextError
    setStatus(symbol, interval, {
      ...(statusBySymbolInterval.value[symbol]?.[interval] ?? emptyStatus),
      wsStatus: nextState,
    })
  }

  function handleSocketMessage(message: WebSocketPayload) {
    if (message.type === 'bar') {
      const currentSeries = barsBySymbolInterval.value[message.symbol]?.[message.interval] ?? []
      const nextSeries =
        currentSeries.length > 0 && currentSeries[currentSeries.length - 1]!.time === message.data.time
          ? [...currentSeries.slice(0, -1), message.data]
          : [...currentSeries, message.data]

      setBars(message.symbol, message.interval, nextSeries.slice(-240))
      return
    }

    if (message.type === 'quote') {
      setLatestQuote(message.symbol, message.data)
      return
    }

    if (message.type === 'trade') {
      setLatestTrade(message.symbol, message.data)
      return
    }

    setStatus(message.symbol, selectedInterval.value, message.data)
  }

  function clearReconnectTimer() {
    if (reconnectTimer) {
      clearTimeout(reconnectTimer)
      reconnectTimer = null
    }
  }

  function closeSocket() {
    clearReconnectTimer()
    socketSessionId += 1
    activeSocket?.close()
    activeSocket = null
    wsConnected.value = false
  }

  function scheduleReconnect(symbol: string, interval: TimeframeOption, sessionId: number) {
    if (sessionId !== socketSessionId || reconnectTimer) {
      return
    }

    updateSocketState(symbol, interval, 'connecting', 'WebSocket disconnected. Retrying...')
    reconnectTimer = setTimeout(() => {
      reconnectTimer = null

      if (sessionId !== socketSessionId) {
        return
      }

      connectLiveSocket(symbol, interval)
    }, 1500)
  }

  function connectLiveSocket(symbol: string, interval: TimeframeOption) {
    clearReconnectTimer()
    const previousSocket = activeSocket
    const sessionId = ++socketSessionId
    activeSocket = null
    previousSocket?.close()
    updateSocketState(symbol, interval, 'connecting', null)

    activeSocket = createMarketSocket(symbol, interval, {
      onOpen() {
        if (sessionId !== socketSessionId) {
          return
        }

        updateSocketState(symbol, interval, 'connected', null)
      },
      onClose() {
        if (sessionId !== socketSessionId) {
          return
        }

        scheduleReconnect(symbol, interval, sessionId)
      },
      onError() {
        if (sessionId !== socketSessionId) {
          return
        }

        scheduleReconnect(symbol, interval, sessionId)
      },
      onMessage(payload) {
        if (sessionId !== socketSessionId) {
          return
        }

        handleSocketMessage(payload)
      },
    })
  }

  async function loadSelectionData() {
    const requestId = ++selectionRequestId
    const symbol = selectedSymbol.value
    const interval = selectedInterval.value

    loading.value = true
    error.value = null
    closeSocket()

    try {
      const [bars, status] = await Promise.all([fetchBars(symbol, interval), fetchStatus(symbol, interval)])

      if (requestId !== selectionRequestId) {
        return
      }

      setBars(symbol, interval, bars)
      setStatus(symbol, interval, cloneStatus(status))
      connectLiveSocket(symbol, interval)
    } catch (cause) {
      if (requestId === selectionRequestId) {
        error.value = formatError(cause)
        updateSocketState(symbol, interval, 'disconnected', error.value)
      }
    } finally {
      if (requestId === selectionRequestId) {
        loading.value = false
      }
    }
  }

  async function bootstrap() {
    const requestId = ++selectionRequestId
    loading.value = true
    error.value = null

    try {
      const instruments = await fetchInstruments()

      if (requestId !== selectionRequestId) {
        return
      }

      instrumentList.value = instruments

      if (instruments.length > 0 && !instruments.some((item) => item.symbol === selectedSymbol.value)) {
        selectedSymbol.value = instruments[0]!.symbol
      }

      await loadSelectionData()
    } catch (cause) {
      if (requestId === selectionRequestId) {
        error.value = formatError(cause)
      }
    } finally {
      if (requestId === selectionRequestId) {
        loading.value = false
      }
    }
  }

  function selectSymbol(symbol: string) {
    if (symbol === selectedSymbol.value) {
      return
    }

    selectedSymbol.value = symbol

    if (instrumentList.value.length > 0) {
      void loadSelectionData()
    }
  }

  function selectInterval(interval: TimeframeOption) {
    if (interval === selectedInterval.value) {
      return
    }

    selectedInterval.value = interval

    if (instrumentList.value.length > 0) {
      void loadSelectionData()
    }
  }

  function teardown() {
    closeSocket()
  }

  return {
    selectedSymbol,
    selectedInterval,
    instruments: instrumentList,
    barsBySymbolInterval,
    quotesBySymbol,
    tradesBySymbol,
    statusBySymbolInterval,
    activeBars,
    activeQuote,
    activeTrade,
    activeStatus,
    wsConnected,
    loading,
    error,
    selectedInstrument,
    runtimeStatus,
    statusMetrics,
    quoteRows,
    tradeRows,
    connectionInfo,
    selectSymbol,
    selectInterval,
    bootstrap,
    teardown,
  }
})
