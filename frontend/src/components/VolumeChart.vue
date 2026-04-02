<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import {
  ColorType,
  HistogramSeries,
  createChart,
  type HistogramData,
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
let series: ISeriesApi<'Histogram'> | null = null
let currentBars: readonly MarketBar[] = []
let ignoreRangeEvents = false
let fitOnNextSync = true

function toVolumeSeries(bars: readonly MarketBar[]): HistogramData[] {
  return bars.map((bar) => ({
    time: bar.time as UTCTimestamp,
    value: bar.volume,
    color: bar.close >= bar.open ? 'rgba(74, 222, 128, 0.78)' : 'rgba(240, 82, 82, 0.78)',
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

function toVolumePoint(bar: MarketBar): HistogramData {
  return {
    time: bar.time as UTCTimestamp,
    value: bar.volume,
    color: bar.close >= bar.open ? 'rgba(74, 222, 128, 0.78)' : 'rgba(240, 82, 82, 0.78)',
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
    series.setData(toVolumeSeries(nextBars))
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

    series.update(toVolumePoint(nextLast))
    currentBars = nextBars.slice()
    return
  }

  if (shouldIncrementallyAppend(currentBars, nextBars)) {
    series.update(toVolumePoint(nextBars[nextBars.length - 1]!))
    currentBars = nextBars.slice()
    return
  }

  if (currentBars.length === nextBars.length && currentBars.every((bar, index) => barsEqual(bar, nextBars[index]!))) {
    return
  }

  if (nextBars.length > 0) {
    series.setData(toVolumeSeries(nextBars))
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
      textColor: '#aab4c6',
    },
    grid: {
      vertLines: { color: 'rgba(148, 163, 184, 0.06)' },
      horzLines: { color: 'rgba(148, 163, 184, 0.06)' },
    },
    crosshair: {
      vertLine: { color: 'rgba(96, 165, 250, 0.35)' },
      horzLine: { color: 'rgba(96, 165, 250, 0.12)' },
    },
    rightPriceScale: {
      visible: false,
      borderVisible: false,
    },
    timeScale: {
      visible: true,
      borderVisible: false,
      timeVisible: true,
      secondsVisible: false,
      ticksVisible: false,
      minimumHeight: 30,
    },
    handleScroll: {
      vertTouchDrag: false,
    },
  })

  series = chart.addSeries(HistogramSeries, {
    priceFormat: {
      type: 'volume',
    },
    color: 'rgba(96, 165, 250, 0.72)',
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
  <div ref="container" class="chart-canvas chart-canvas--volume" />
</template>
