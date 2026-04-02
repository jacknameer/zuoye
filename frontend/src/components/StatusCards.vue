<script setup lang="ts">
import type { StatusMetric } from '../types/market-ui'

defineProps<{
  metrics: StatusMetric[]
}>()
</script>

<template>
  <section class="panel-surface status-panel">
    <div class="panel-heading">
      <h2 class="panel-title">Runtime Status</h2>
      <span class="panel-heading__icon">+</span>
    </div>

    <dl class="status-grid">
      <div v-for="metric in metrics" :key="metric.label" class="status-card">
        <dt>{{ metric.label }}</dt>
        <dd :class="`status-card__value status-card__value--${metric.accent}`">
          {{ metric.value }}
        </dd>
      </div>
    </dl>
  </section>
</template>
