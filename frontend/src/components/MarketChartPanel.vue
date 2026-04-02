<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import CandlesChart from './CandlesChart.vue'
import VolumeChart from './VolumeChart.vue'
import type { MarketBar, MarketQuote, TimeframeOption } from '../types/market'
import type { LogicalRange } from 'lightweight-charts'

const props = defineProps<{
  bars: readonly MarketBar[]
  selectedSymbol: string
  selectedInterval: TimeframeOption
  quoteSnapshot: MarketQuote
}>()

const visibleRange = ref<LogicalRange | null>(null)
const chartResetToken = computed(() => `${props.selectedSymbol}:${props.selectedInterval}`)

function rangesEqual(left: LogicalRange | null, right: LogicalRange | null) {
  if (left === right) {
    return true
  }

  if (!left || !right) {
    return false
  }

  return left.from === right.from && left.to === right.to
}

function handleVisibleRangeChange(nextRange: LogicalRange | null) {
  if (rangesEqual(visibleRange.value, nextRange)) {
    return
  }

  visibleRange.value = nextRange
}

watch(
  () => [props.selectedSymbol, props.selectedInterval],
  () => {
    visibleRange.value = null
  },
)
</script>

<template>
  <section class="panel-surface chart-panel">
    <div class="chart-toolbar">
      <div class="chart-toolbar__left">
        <slot name="timeframes" />
      </div>

      <div class="chart-toolbar__actions" aria-label="Chart controls">
        <button class="toolbar-icon" type="button" aria-label="Grid view">[]</button>
        <button class="toolbar-icon" type="button" aria-label="Options">=</button>
      </div>
    </div>

    <div class="chart-quote-strip">
      <span>Symbol: {{ selectedSymbol }}</span>
      <span>Interval: {{ selectedInterval }}</span>
      <span>Bars: {{ bars.length }}</span>
      <span>Bid: {{ quoteSnapshot.bid.toFixed(2) }}</span>
      <span>Ask: {{ quoteSnapshot.ask.toFixed(2) }}</span>
      <span>Spread: {{ quoteSnapshot.spread.toFixed(2) }}</span>
      <span>Mid: {{ quoteSnapshot.mid.toFixed(2) }}</span>
    </div>

    <div class="chart-stage" aria-label="Chart mount area">
      <div class="chart-grid"></div>

      <div class="chart-stage__content">
        <section class="chart-pane chart-pane--candles" aria-label="Price chart">
          <CandlesChart
            :bars="props.bars"
            :reset-token="chartResetToken"
            :visible-range="visibleRange"
            @visible-range-change="handleVisibleRangeChange"
          />
        </section>

        <section class="chart-pane chart-pane--volume" aria-label="Volume chart">
          <VolumeChart
            :bars="props.bars"
            :reset-token="chartResetToken"
            :visible-range="visibleRange"
            @visible-range-change="handleVisibleRangeChange"
          />
        </section>
      </div>
    </div>
  </section>
</template>
