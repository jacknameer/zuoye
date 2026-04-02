<script setup lang="ts">
import type { SummaryRow } from '../types/market-ui'

defineProps<{
  quoteRows: SummaryRow[]
  tradeRows: SummaryRow[]
}>()
</script>

<template>
  <section class="panel-surface quote-trade-panel">
    <div class="panel-heading">
      <h2 class="panel-title">Market Summary</h2>
      <span class="panel-heading__icon">#</span>
    </div>

    <div class="quote-trade-stack">
      <div class="mini-card">
        <h3>Latest Quote</h3>
        <dl class="mini-card__grid">
          <div v-for="row in quoteRows" :key="row.label">
            <dt>{{ row.label }}</dt>
            <dd :class="`tone-${row.tone}`">{{ row.value }}</dd>
          </div>
        </dl>
      </div>

      <div class="mini-card">
        <h3>Latest Trade</h3>
        <dl class="mini-card__grid">
          <div v-for="row in tradeRows" :key="row.label">
            <dt>{{ row.label }}</dt>
            <dd :class="`tone-${row.tone}`">{{ row.value }}</dd>
          </div>
        </dl>
      </div>
    </div>
  </section>
</template>
