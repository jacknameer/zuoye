<script setup lang="ts">
import type { InstrumentItem } from '../types/market'

defineProps<{
  instruments: InstrumentItem[]
  selectedSymbol: string
}>()

const emit = defineEmits<{
  select: [symbol: string]
}>()

function selectInstrument(symbol: string) {
  emit('select', symbol)
}
</script>

<template>
  <section class="panel-surface sidebar-panel">
    <div class="panel-heading">
      <h2 class="panel-title">Subscribed Instruments</h2>
      <span class="panel-heading__icon">~</span>
    </div>

    <ul class="instrument-list">
      <li
        v-for="instrument in instruments"
        :key="instrument.symbol"
        class="instrument-item"
        :class="{ 'instrument-item--active': instrument.symbol === selectedSymbol }"
      >
        <button
          class="instrument-item__button"
          type="button"
          @click="selectInstrument(instrument.symbol)"
        >
          <div class="instrument-item__main">
            <div class="instrument-item__symbol">{{ instrument.symbol }}</div>
            <div class="instrument-item__meta">{{ instrument.venue }} @ {{ instrument.interval }}</div>
          </div>
          <span class="instrument-item__dot"></span>
        </button>
      </li>
    </ul>
  </section>
</template>
