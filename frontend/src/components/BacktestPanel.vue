<script setup lang="ts">
import { computed, ref } from 'vue'
import { backtest, type BacktestResult, type Strategy, type SymbolInfo, type TradeMarker } from '../api'
import CandleChart from './CandleChart.vue'
import EquityChart from './EquityChart.vue'

defineProps<{ strategies: Strategy[]; symbols: SymbolInfo[] }>()

const DAYS_MIN = 5
const DAYS_MAX = 120

const symbol = ref('2330')
const strategy = ref('MOMENTUM')
const days = ref(20)
const useClaude = ref(false)

const result = ref<BacktestResult | null>(null)
const loading = ref(false)
const error = ref('')

const daysError = computed(() => {
  const n = Number(days.value)
  if (!Number.isInteger(n) || n < DAYS_MIN || n > DAYS_MAX) return `回測天數需為 ${DAYS_MIN}–${DAYS_MAX} 的整數`
  return ''
})

async function run() {
  if (daysError.value) {
    error.value = daysError.value
    return
  }
  loading.value = true
  error.value = ''
  try {
    result.value = await backtest({
      symbol: symbol.value.trim(),
      strategy: strategy.value,
      days: Number(days.value),
      use_claude: useClaude.value,
    })
  } catch (e) {
    error.value = (e as Error).message
  } finally {
    loading.value = false
  }
}

const markers = computed<TradeMarker[]>(() => (result.value?.fills ?? []).map((f) => ({ date: f.date, action: f.action })))

const pct = (n: number) => (n * 100).toFixed(2) + '%'
const signedPct = (n: number) => `${n > 0 ? '+' : ''}${(n * 100).toFixed(2)}%`
const money = (n: number) => Math.round(n).toLocaleString()
const signClass = (n: number) => (n > 0 ? 'pos' : n < 0 ? 'neg' : '')
</script>

<template>
  <section class="card controls">
    <div class="field">
      <label>股票代號</label>
      <input v-model="symbol" placeholder="例如 2330" @keyup.enter="run" />
    </div>
    <div class="field">
      <label>策略</label>
      <select v-model="strategy">
        <option v-for="s in strategies" :key="s.key" :value="s.key">{{ s.label }}</option>
      </select>
    </div>
    <div class="field">
      <label>回測天數（{{ DAYS_MIN }}–{{ DAYS_MAX }}）</label>
      <input v-model="days" type="number" :min="DAYS_MIN" :max="DAYS_MAX" :class="{ invalid: daysError }" />
    </div>
    <label class="toggle">
      <input type="checkbox" v-model="useClaude" />
      用 Claude 決策<span class="hint">（每個交易日呼叫一次 AI，較慢且燒 token；{{ days }} 天約 {{ days }} 次呼叫）</span>
    </label>
    <button class="primary" :disabled="loading || !!daysError" @click="run">
      {{ loading ? (useClaude ? '回測中，AI 逐日決策需數分鐘…' : '回測中…') : '跑回測' }}
    </button>
    <div class="chips">
      <button v-for="s in symbols" :key="s.symbol" class="chip" :class="{ on: s.symbol === symbol }" @click="symbol = s.symbol">
        {{ s.symbol }} {{ s.name }}
      </button>
    </div>
  </section>

  <p v-if="daysError" class="banner err">{{ daysError }}</p>
  <p v-else-if="error" class="banner err">{{ error }}</p>

  <template v-if="result">
    <section class="metrics">
      <div class="card metric">
        <label>總報酬</label>
        <b :class="signClass(result.total_return)">{{ signedPct(result.total_return) }}</b>
      </div>
      <div class="card metric">
        <label>買進持有</label>
        <b :class="signClass(result.buy_hold_return)">{{ signedPct(result.buy_hold_return) }}</b>
      </div>
      <div class="card metric">
        <label>最大回撤</label>
        <b :class="result.max_drawdown > 0 ? 'neg' : ''">−{{ pct(result.max_drawdown) }}</b>
      </div>
      <div class="card metric">
        <label>勝率</label>
        <b>{{ (result.win_rate * 100).toFixed(0) }}%</b>
      </div>
      <div class="card metric">
        <label>期望值 / 筆</label>
        <b :class="signClass(result.expectancy)">{{ money(result.expectancy) }}</b>
      </div>
      <div class="card metric">
        <label>平倉次數</label>
        <b>{{ result.trades }}</b>
      </div>
    </section>

    <section class="card">
      <div class="chart-head">
        <h3>權益曲線</h3>
        <span class="sub">
          {{ result.symbol }} {{ result.name }} · {{ result.strategy }} ·
          本金 {{ money(result.initial_equity) }} → {{ money(result.final_equity) }}
        </span>
      </div>
      <EquityChart :points="result.equity_curve" :baseline="result.initial_equity" :buy-hold="result.buy_hold_curve" />
      <p class="note">
        以第 d 天資料決策、隔日開盤成交，含手續費與證交稅，走與實盤相同的風控引擎。
        {{ result.expectancy < 0 ? '此打法在這段期間為負期望值，先別急著投入。' : '此打法在這段期間為正期望值。' }}
        {{ result.total_return < result.buy_hold_return ? '同期買進持有表現更好，策略未勝過基準。' : '策略勝過同期買進持有基準。' }}
      </p>
    </section>

    <section v-if="result.candles.length" class="card">
      <h3>價格與進出場點</h3>
      <CandleChart :candles="result.candles" :markers="markers" />
      <p class="note">▲ 紅三角＝買進、▼ 綠三角＝賣出，疊上 SMA10／SMA20 可對照決策依據。</p>
    </section>

    <section v-if="result.fills.length" class="card">
      <h3>成交明細（{{ result.fills.length }} 筆）</h3>
      <table>
        <thead><tr><th>日期</th><th>動作</th><th>成交價</th><th>股數</th></tr></thead>
        <tbody>
          <tr v-for="(f, i) in result.fills" :key="i">
            <td>{{ f.date }}</td>
            <td :class="f.action === 'buy' ? 'pos' : 'neg'">{{ f.action === 'buy' ? '買進' : '賣出' }}</td>
            <td>{{ f.price.toFixed(2) }}</td>
            <td>{{ f.shares.toLocaleString() }}</td>
          </tr>
        </tbody>
      </table>
    </section>
  </template>
</template>

<style scoped>
.controls { display: flex; flex-wrap: wrap; align-items: flex-end; gap: 1rem; }
.field { display: flex; flex-direction: column; gap: 0.3rem; }
.field label { font-size: 0.78rem; color: var(--muted); }
.field input { width: 110px; }
.field input.invalid { border-color: var(--err); }
.toggle { display: flex; align-items: center; gap: 0.4rem; font-size: 0.9rem; }
.toggle .hint { color: var(--muted); font-size: 0.78rem; }
.primary { background: var(--lavender); color: #fff; margin-left: auto; }

.chips { display: flex; flex-wrap: wrap; gap: 0.4rem; width: 100%; }
.chip { background: var(--bg); color: var(--muted); border: 1px solid var(--line); border-radius: 999px; padding: 0.25rem 0.7rem; font-size: 0.8rem; }
.chip.on { background: var(--ink); color: #fff; border-color: var(--ink); }

.banner { padding: 0.7rem 1rem; border-radius: 8px; margin: 1rem 0 0; }
.banner.err { background: #f6ebeb; color: var(--err); }

.metrics { display: grid; grid-template-columns: repeat(auto-fit, minmax(105px, 1fr)); gap: 0.8rem; margin-top: 1rem; }
.metric { text-align: center; padding: 0.9rem 0.5rem; }
.metric label { display: block; font-size: 0.75rem; color: var(--muted); margin-bottom: 0.3rem; }
.metric b { font-size: 1.15rem; white-space: nowrap; }

.card { margin-top: 1rem; }
.chart-head { display: flex; justify-content: space-between; align-items: baseline; flex-wrap: wrap; gap: 0.4rem; }
h3 { margin: 0 0 0.6rem; }
.sub { color: var(--muted); font-size: 0.82rem; }
.note { color: var(--muted); font-size: 0.82rem; margin: 0.7rem 0 0; }

table { width: 100%; border-collapse: collapse; }
th, td { text-align: right; padding: 0.45rem 0.4rem; border-bottom: 1px solid var(--line); }
th:first-child, td:first-child { text-align: left; }
th { font-size: 0.78rem; color: var(--muted); }
.pos { color: var(--up); }
.neg { color: var(--down); }
</style>
