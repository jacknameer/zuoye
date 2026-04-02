<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import {
  CandlestickSeries,
  ColorType,
  createChart,
  type CandlestickData,
  type IChartApi,
  type ISeriesApi,
  type LogicalRange,
  type UTCTimestamp,
} from 'lightweight-charts'
import type { MarketBar } from '../types/market'

const props = defineProps<{
  bars: readonly MarketBar[]
  resetToken: string
  visibleRange: LogicalRange | null
}>()

const emit = defineEmits<{
  'visible-range-change': [range: LogicalRange | null]
}>()

const container = ref<HTMLDivElement | null>(null)
let chart: IChartApi | null = null
let series: ISeriesApi<'Candlestick'> | null = null
let currentBars: readonly MarketBar[] = []
let ignoreRangeEvents = false
let fitOnNextSync = true

function toCandles(bars: readonly MarketBar[]): CandlestickData[] {
  return bars.map((bar) => ({
    time: bar.time as UTCTimestamp,
    open: bar.open,
    high: bar.high,
    low: bar.low,
    close: bar.close,
  }))
}

function rangesEqual(left: LogicalRange | null, right: LogicalRange | null) {
  if (left === right) {
    return true
  }

  if (!left || !right) {
    return false
  }

  return left.from === right.from && left.to === right.to
}

function toCandle(bar: MarketBar): CandlestickData {
  return {
    time: bar.time as UTCTimestamp,
    open: bar.open,
    high: bar.high,
    low: bar.low,
    close: bar.close,
  }
}

function barsEqual(left: MarketBar, right: MarketBar) {
  return (
    left.time === right.time &&
    left.open === right.open &&
    left.high === right.high &&
    left.low === right.low &&
    left.close === right.close &&
    left.volume === right.volume
  )
}

function shouldIncrementallyReplaceLast(
  previousBars: readonly MarketBar[],
  nextBars: readonly MarketBar[],
) {
  if (previousBars.length !== nextBars.length || previousBars.length === 0) {
    return false
  }

  for (let index = 0; index < previousBars.length - 1; index += 1) {
    if (!barsEqual(previousBars[index]!, nextBars[index]!)) {
      return false
    }
  }

  const previousLast = previousBars[previousBars.length - 1]
  const nextLast = nextBars[nextBars.length - 1]

  if (!previousLast || !nextLast) {
    return false
  }

  return previousLast.time === nextLast.time
}

function shouldIncrementallyAppend(previousBars: readonly MarketBar[], nextBars: readonly MarketBar[]) {
  if (nextBars.length !== previousBars.length + 1 || previousBars.length === 0) {
    return false
  }

  for (let index = 0; index < previousBars.length; index += 1) {
    if (!barsEqual(previousBars[index]!, nextBars[index]!)) {
      return false
    }
  }

  return true
}

function syncVisibleRange() {
  if (!chart || !props.visibleRange) {
    return
  }

  const nextRange = props.visibleRange
  const currentRange = chart.timeScale().getVisibleLogicalRange()

  if (rangesEqual(currentRange, nextRange)) {
    return
  }

  ignoreRangeEvents = true
  chart.timeScale().setVisibleLogicalRange(nextRange)
}

function syncBars(nextBars: readonly MarketBar[]) {
  if (!series || !chart) {
    return
  }

  if (nextBars.length === 0) {
    currentBars = []
    series.setData([])
    return
  }

  if (currentBars.length === 0) {
    series.setData(toCandles(nextBars))
    currentBars = nextBars.slice()
    if (fitOnNextSync) {
      chart.timeScale().fitContent()
      fitOnNextSync = false
    }

    return
  }

  if (shouldIncrementallyReplaceLast(currentBars, nextBars)) {
    const nextLast = nextBars[nextBars.length - 1]

    if (!nextLast) {
      return
    }

    series.update(toCandle(nextLast))
    currentBars = nextBars.slice()
    return
  }

  if (shouldIncrementallyAppend(currentBars, nextBars)) {
    series.update(toCandle(nextBars[nextBars.length - 1]!))
    currentBars = nextBars.slice()
    return
  }

  if (currentBars.length === nextBars.length && currentBars.every((bar, index) => barsEqual(bar, nextBars[index]!))) {
    return
  }

  if (nextBars.length > 0) {
    series.setData(toCandles(nextBars))
    currentBars = nextBars.slice()
    if (fitOnNextSync) {
      chart.timeScale().fitContent()
      fitOnNextSync = false
    }
  }
}

onMounted(() => {
  if (!container.value) {
    return
  }

  chart = createChart(container.value, {
    autoSize: true,
    layout: {
      background: { type: ColorType.Solid, color: 'transparent' },
      textColor: '#d7dfeb',
    },
    grid: {
      vertLines: { color: 'rgba(148, 163, 184, 0.08)' },
      horzLines: { color: 'rgba(148, 163, 184, 0.08)' },
    },
    crosshair: {
      vertLine: { color: 'rgba(96, 165, 250, 0.45)' },
      horzLine: { color: 'rgba(96, 165, 250, 0.18)' },
    },
    rightPriceScale: {
      borderVisible: false,
    },
    timeScale: {
      visible: false,
      borderVisible: false,
      ticksVisible: false,
    },
    handleScroll: {
      vertTouchDrag: false,
    },
  })

  series = chart.addSeries(CandlestickSeries, {
    upColor: '#4ade80',
    downColor: '#f05252',
    borderVisible: false,
    wickUpColor: '#6ee7a7',
    wickDownColor: '#fb7185',
  })

  chart.timeScale().subscribeVisibleLogicalRangeChange((range) => {
    if (ignoreRangeEvents) {
      ignoreRangeEvents = false
      return
    }

    emit('visible-range-change', range)
  })

  syncBars(props.bars)
  syncVisibleRange()
})

watch(
  () => props.bars,
  (nextBars) => {
    syncBars(nextBars)
  },
)

watch(
  () => props.visibleRange,
  () => {
    syncVisibleRange()
  },
)

watch(
  () => props.resetToken,
  () => {
    currentBars = []
    fitOnNextSync = true
    syncBars(props.bars)
  },
)

onBeforeUnmount(() => {
  chart?.remove()
  chart = null
  series = null
})
</script>

<template>
  <div ref="container" class="chart-canvas chart-canvas--candles" />
</template>
