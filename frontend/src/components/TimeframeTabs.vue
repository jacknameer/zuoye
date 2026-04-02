<script setup lang="ts">
import type { TimeframeOption } from '../types/market'

defineProps<{
  options: readonly TimeframeOption[]
  active: TimeframeOption
}>()

const emit = defineEmits<{
  select: [value: TimeframeOption]
}>()

function selectTimeframe(interval: TimeframeOption) {
  emit('select', interval)
}
</script>

<template>
  <div class="timeframe-tabs" aria-label="Timeframe selector">
    <button
      v-for="interval in options"
      :key="interval"
      class="timeframe-tab"
      :class="{ 'timeframe-tab--active': interval === active }"
      type="button"
      :aria-pressed="interval === active"
      @click="selectTimeframe(interval)"
    >
      {{ interval }}
    </button>
  </div>
</template>
