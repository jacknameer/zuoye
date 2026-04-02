<script setup lang="ts">
import { onBeforeUnmount, onMounted } from 'vue'
import { storeToRefs } from 'pinia'
import ConnectionPanel from './components/ConnectionPanel.vue'
import InstrumentSidebar from './components/InstrumentSidebar.vue'
import MarketChartPanel from './components/MarketChartPanel.vue'
import QuoteTradePanel from './components/QuoteTradePanel.vue'
import StatusCards from './components/StatusCards.vue'
import TopHeader from './components/TopHeader.vue'
import TimeframeTabs from './components/TimeframeTabs.vue'
import { useMarketStore } from './stores/market'
import { TIMEFRAME_OPTIONS } from './types/market-ui'

const marketStore = useMarketStore()
const {
  instruments,
  selectedSymbol,
  selectedInterval,
  activeBars,
  runtimeStatus,
  statusMetrics,
  quoteRows,
  tradeRows,
  connectionInfo,
  activeQuote,
  wsConnected,
} = storeToRefs(marketStore)

onMounted(() => {
  void marketStore.bootstrap()
})

onBeforeUnmount(() => {
  marketStore.teardown()
})
</script>

<template>
  <div class="dashboard-shell">
      <TopHeader
        app-name="Nautilus Market Desk"
        app-subtitle="Live market dashboard | Vue + FastAPI"
        :runtime-status="runtimeStatus"
      />

    <main class="dashboard-grid">
      <section class="primary-column">
        <MarketChartPanel
          :bars="activeBars"
          :selected-symbol="selectedSymbol"
          :selected-interval="selectedInterval"
          :quote-snapshot="activeQuote"
        >
          <template #timeframes>
            <TimeframeTabs
              :options="TIMEFRAME_OPTIONS"
              :active="selectedInterval"
              @select="marketStore.selectInterval"
            />
          </template>
        </MarketChartPanel>

        <section class="lower-grid">
          <StatusCards :metrics="statusMetrics" />
          <QuoteTradePanel :quote-rows="quoteRows" :trade-rows="tradeRows" />
        </section>
      </section>

      <aside class="side-column">
        <InstrumentSidebar
          :instruments="instruments"
          :selected-symbol="selectedSymbol"
          @select="marketStore.selectSymbol"
        />
        <ConnectionPanel :rows="connectionInfo" :connected="wsConnected" />
      </aside>
    </main>
  </div>
</template>
