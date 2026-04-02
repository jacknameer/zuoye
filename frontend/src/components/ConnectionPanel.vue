<script setup lang="ts">
import type { ConnectionRow } from '../types/market-ui'

defineProps<{
  rows: ConnectionRow[]
  connected: boolean
}>()
</script>

<template>
  <section class="panel-surface connection-panel">
    <div class="panel-heading">
      <h2 class="panel-title">Connection Status</h2>
      <span class="panel-heading__icon">#</span>
    </div>

    <div class="connection-status">
      <div class="connection-status__badge">
        {{ connected ? 'WS Connected' : 'WS Disconnected' }}
      </div>
      <div class="connection-status__hint">
        {{ connected ? 'Listening to /ws/market' : 'Reconnecting to /ws/market' }}
      </div>
    </div>

    <dl class="connection-grid">
      <div v-for="event in rows" :key="event.label" class="connection-item">
        <dt>{{ event.label }}</dt>
        <dd :class="`tone-${event.tone}`">{{ event.value }}</dd>
      </div>
    </dl>
  </section>
</template>
