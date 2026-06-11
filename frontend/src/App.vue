<script setup lang="ts">
import { onMounted, ref } from 'vue'
import {
  decide,
  getDecisions,
  getPortfolio,
  getStrategies,
  getSymbols,
  propose,
  type DecisionRecord,
  type PortfolioRow,
  type ProposeResult,
  type Strategy,
  type SymbolInfo,
} from './api'
import CandleChart from './components/CandleChart.vue'
import ProposalCard from './components/ProposalCard.vue'
import PortfolioTable from './components/PortfolioTable.vue'
import BacktestPanel from './components/BacktestPanel.vue'
import DecisionLog from './components/DecisionLog.vue'

const tab = ref<'decide' | 'backtest'>('decide')
const strategies = ref<Strategy[]>([])
const symbols = ref<SymbolInfo[]>([])
const symbol = ref('2330')
const strategy = ref('MOMENTUM')
const useClaude = ref(false)

const result = ref<ProposeResult | null>(null)
const decided = ref(false) // 提案已批准/婉拒：保留行情卡，僅收起提案
const portfolio = ref<PortfolioRow[]>([])
const decisions = ref<DecisionRecord[]>([])
const loading = ref(false)
const error = ref('')
const flash = ref('')

onMounted(async () => {
  try {
    const [s, sym, p, d] = await Promise.all([getStrategies(), getSymbols(), getPortfolio(), getDecisions()])
    strategies.value = s
    symbols.value = sym
    portfolio.value = p.portfolio
    decisions.value = d.decisions
  } catch (e) {
    error.value = (e as Error).message
  }
})

async function onPropose() {
  loading.value = true
  error.value = ''
  flash.value = ''
  decided.value = false
  try {
    result.value = await propose({
      symbol: symbol.value.trim(),
      strategy: strategy.value,
      use_claude: useClaude.value,
    })
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    loading.value = false
  }
}

function pickSymbol(s: string) {
  symbol.value = s
  onPropose()
}

async function onDecision(approved: boolean) {
  if (!result.value) return
  const p = result.value.proposal
  try {
    const res = await decide({
      symbol: p.symbol,
      action: p.action,
      price: p.price,
      quantity: p.quantity,
      is_etf: result.value.market.is_etf,
      approved,
    })
    portfolio.value = res.portfolio
    decisions.value = res.decisions
    flash.value = res.message
    decided.value = true // 保留行情圖與上下文，只收起提案卡
  } catch (e) {
    error.value = (e as Error).message
  }
}

const pct = (n: number) => `${n > 0 ? '+' : ''}${(n * 100).toFixed(2)}%`
</script>

<template>
  <div class="app">
    <header>
      <h1>台股 AI 決策輔助系統</h1>
      <p class="tagline">AI 研究員 + 交易助理 · 提案由你批准，AI 不會自動下單</p>
    </header>

    <nav class="tabs">
      <button :class="{ active: tab === 'decide' }" @click="tab = 'decide'">決策</button>
      <button :class="{ active: tab === 'backtest' }" @click="tab = 'backtest'">回測</button>
    </nav>

    <BacktestPanel v-if="tab === 'backtest'" :strategies="strategies" :symbols="symbols" />

    <template v-if="tab === 'decide'">
    <section class="card controls">
      <div class="field">
        <label>股票代號</label>
        <input v-model="symbol" placeholder="例如 2330" @keyup.enter="onPropose" />
      </div>
      <div class="field">
        <label>策略</label>
        <select v-model="strategy">
          <option v-for="s in strategies" :key="s.key" :value="s.key">{{ s.label }}</option>
        </select>
      </div>
      <label class="toggle">
        <input type="checkbox" v-model="useClaude" />
        用 Claude 決策<span class="hint">（未設金鑰時自動回退到規則決策）</span>
      </label>
      <button class="primary" :disabled="loading" @click="onPropose">
        {{ loading ? '產生中…' : '產生提案' }}
      </button>
      <div class="chips">
        <button v-for="s in symbols" :key="s.symbol" class="chip" :class="{ on: s.symbol === symbol }" @click="pickSymbol(s.symbol)">
          {{ s.symbol }} {{ s.name }}
        </button>
      </div>
    </section>

    <p v-if="error" class="banner err">{{ error }}</p>
    <p v-if="flash" class="banner ok">{{ flash }}</p>

    <section v-if="result" class="card market">
      <div class="market-head">
        <div>
          <span class="sym">{{ result.market.symbol }}</span>
          <span class="name">{{ result.market.name }}</span>
          <span v-if="result.market.is_etf" class="etf">ETF</span>
        </div>
        <div class="quote">
          <span class="price" :class="result.market.change_pct > 0 ? 'pos' : result.market.change_pct < 0 ? 'neg' : ''">
            {{ result.market.current_price }}
          </span>
          <span class="chg" :class="result.market.change_pct > 0 ? 'pos' : result.market.change_pct < 0 ? 'neg' : ''">
            {{ pct(result.market.change_pct) }}
          </span>
        </div>
      </div>
      <CandleChart :candles="result.market.candles" :ref-price="decided ? undefined : result.proposal.price" />
      <p class="src">
        {{ result.used_claude ? 'Claude 決策' : '規則決策（示範）' }} ·
        {{ result.source === 'shioaji' ? '行情來源：永豐 Shioaji（真實）' : '行情為合成資料，填入 Shioaji 金鑰後即為真實' }}
      </p>
    </section>

    <ProposalCard v-if="result && !decided" :proposal="result.proposal" :risk="result.risk" />

    <div v-if="result && !decided" class="actions">
      <button
        class="approve"
        :disabled="!result.risk.approved || result.proposal.action === 'hold'"
        @click="onDecision(true)"
      >
        批准送單
      </button>
      <button class="reject" @click="onDecision(false)">婉拒</button>
    </div>

    <PortfolioTable :rows="portfolio" />
    <DecisionLog :records="decisions" />
    </template>

    <footer>金鑰與真實下單尚未啟用；目前為人工批准、合成資料的展示模式。</footer>
  </div>
</template>

<style scoped>
.app { max-width: 720px; margin: 0 auto; padding: 2rem 1.2rem 4rem; }
header { margin-bottom: 1.5rem; }
h1 { margin: 0; font-size: 1.6rem; }
.tagline { color: var(--muted); margin: 0.3rem 0 0; }

.tabs { display: flex; gap: 0.5rem; margin-bottom: 1rem; }
.tabs button { background: transparent; color: var(--muted); border: 1px solid var(--line); border-radius: 999px; padding: 0.4rem 1.1rem; }
.tabs button.active { background: var(--ink); color: #fff; border-color: var(--ink); }

.controls { display: flex; flex-wrap: wrap; align-items: flex-end; gap: 1rem; }
.field { display: flex; flex-direction: column; gap: 0.3rem; }
.field label { font-size: 0.78rem; color: var(--muted); }
.field input { width: 130px; }
.toggle { display: flex; align-items: center; gap: 0.4rem; font-size: 0.9rem; color: var(--ink); }
.toggle .hint { color: var(--muted); font-size: 0.78rem; }
.primary { background: var(--slate); color: #fff; margin-left: auto; }

.chips { display: flex; flex-wrap: wrap; gap: 0.4rem; width: 100%; }
.chip { background: var(--bg); color: var(--muted); border: 1px solid var(--line); border-radius: 999px; padding: 0.25rem 0.7rem; font-size: 0.8rem; }
.chip.on { background: var(--ink); color: #fff; border-color: var(--ink); }

.banner { padding: 0.7rem 1rem; border-radius: 8px; margin: 1rem 0 0; }
.banner.err { background: #f6ebeb; color: var(--err); }
.banner.ok { background: #eaf2ee; color: var(--ok); }

.market { margin-top: 1rem; }
.market-head { display: flex; justify-content: space-between; align-items: baseline; margin-bottom: 0.8rem; }
.sym { font-size: 1.2rem; font-weight: 700; }
.name { color: var(--muted); margin-left: 0.5rem; }
.etf { background: var(--sand); color: #fff; font-size: 0.7rem; padding: 0.1rem 0.4rem; border-radius: 5px; margin-left: 0.5rem; }
.quote { display: flex; align-items: baseline; gap: 0.5rem; }
.price { font-size: 1.6rem; font-weight: 700; color: var(--ink); }
.chg { font-size: 0.95rem; font-weight: 600; }
.pos { color: var(--up); }
.neg { color: var(--down); }
.src { color: var(--muted); font-size: 0.78rem; margin: 0.6rem 0 0; }

.actions { display: flex; gap: 0.8rem; margin: 1rem 0; }
.approve { background: var(--up); color: #fff; flex: 1; }
.reject { background: #efeae4; color: var(--ink); flex: 1; }

footer { margin-top: 2rem; color: var(--muted); font-size: 0.8rem; text-align: center; }
</style>
