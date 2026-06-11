<script setup lang="ts">
import { computed } from 'vue'
import type { PortfolioRow } from '../api'

const props = defineProps<{ rows: PortfolioRow[] }>()

const fmt = (n: number) => n.toLocaleString(undefined, { maximumFractionDigits: 0 })
const pct = (n: number) => `${n > 0 ? '+' : ''}${(n * 100).toFixed(2)}%`
const pnlClass = (n: number) => (n > 0 ? 'pos' : n < 0 ? 'neg' : '')

const total = computed(() => {
  const realized = props.rows.reduce((s, r) => s + r.realized_pnl, 0)
  const unrealized = props.rows.reduce((s, r) => s + r.unrealized_pnl, 0)
  const cost = props.rows.reduce((s, r) => s + r.avg_cost * r.open_shares, 0)
  return { realized, unrealized, returnPct: cost > 0 ? unrealized / cost : 0 }
})
</script>

<template>
  <div class="card">
    <h3>持倉與損益</h3>
    <p v-if="rows.length === 0" class="empty">尚無持倉。批准一筆買進後會出現在這裡。</p>
    <table v-else>
      <thead>
        <tr>
          <th>標的</th><th>股數</th><th>均成本</th><th>現價</th>
          <th>報酬率</th><th>已實現</th><th>未實現</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="r in rows" :key="r.symbol">
          <td>{{ r.symbol }} <span class="name">{{ r.name }}</span></td>
          <td>{{ fmt(r.open_shares) }}</td>
          <td>{{ r.avg_cost.toFixed(2) }}</td>
          <td>
            {{ r.current_price.toFixed(2) }}
            <span class="chg" :class="pnlClass(r.change_pct)">{{ pct(r.change_pct) }}</span>
          </td>
          <td :class="pnlClass(r.return_pct)">{{ pct(r.return_pct) }}</td>
          <td :class="pnlClass(r.realized_pnl)">{{ fmt(r.realized_pnl) }}</td>
          <td :class="pnlClass(r.unrealized_pnl)">{{ fmt(r.unrealized_pnl) }}</td>
        </tr>
      </tbody>
      <tfoot>
        <tr>
          <td>合計</td>
          <td colspan="3"></td>
          <td :class="pnlClass(total.returnPct)">{{ pct(total.returnPct) }}</td>
          <td :class="pnlClass(total.realized)">{{ fmt(total.realized) }}</td>
          <td :class="pnlClass(total.unrealized)">{{ fmt(total.unrealized) }}</td>
        </tr>
      </tfoot>
    </table>
  </div>
</template>

<style scoped>
h3 { margin: 0 0 0.8rem; }
.empty { color: var(--muted); margin: 0; }
table { width: 100%; border-collapse: collapse; }
th, td { text-align: right; padding: 0.5rem 0.4rem; border-bottom: 1px solid var(--line); }
th:first-child, td:first-child { text-align: left; }
th { font-size: 0.78rem; color: var(--muted); font-weight: 600; }
tfoot td { border-bottom: none; font-weight: 700; border-top: 2px solid var(--line); }
.name { color: var(--muted); font-size: 0.85rem; }
.chg { font-size: 0.75rem; display: block; }
.pos { color: var(--up); }
.neg { color: var(--down); }
</style>
