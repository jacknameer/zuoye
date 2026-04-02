<script setup lang="ts">
import type { RuntimeStatus } from '../types/market-ui'

defineProps<{
  appName: string
  appSubtitle: string
  runtimeStatus: RuntimeStatus
}>()
</script>

<template>
  <header class="panel-surface top-header">
    <div class="brand-block">
      <div class="brand-mark">N</div>
      <div>
        <div class="brand-title">{{ appName }}</div>
        <div class="brand-subtitle">{{ appSubtitle }}</div>
      </div>
    </div>

    <div class="header-flags">
      <span class="flag-chip">
        <span class="flag-dot flag-dot--green"></span>
        data feed
      </span>
      <span class="flag-chip">
        <span class="flag-dot flag-dot--green"></span>
        market
      </span>
      <span class="flag-chip">
        <span class="flag-dot flag-dot--green"></span>
        trades
      </span>
    </div>

    <div class="header-status">
      <span class="status-pill">
        <span class="status-pill__label">Framework</span>
        <strong class="status-pill__value">{{ runtimeStatus.framework }}</strong>
      </span>
      <span class="status-pill">
        <span class="status-pill__label">Venue</span>
        <strong class="status-pill__value">{{ runtimeStatus.venue }}</strong>
      </span>
      <span class="status-pill">
        <span class="status-pill__label">WS</span>
        <strong class="status-pill__value">{{ runtimeStatus.ws }}</strong>
      </span>
      <span class="status-pill status-pill--time">
        Live window: {{ runtimeStatus.liveWindow }}
      </span>
    </div>
  </header>
</template>
