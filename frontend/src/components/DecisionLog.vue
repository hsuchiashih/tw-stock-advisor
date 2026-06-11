<script setup lang="ts">
import type { DecisionRecord } from '../api'

defineProps<{ records: DecisionRecord[] }>()

const actionLabel = (a: string) => (a === 'buy' ? '買進' : a === 'sell' ? '賣出' : '觀望')
</script>

<template>
  <div v-if="records.length" class="card">
    <h3>決策紀錄</h3>
    <table>
      <thead>
        <tr>
          <th>時間</th><th>標的</th><th>動作</th><th>價格</th><th>股數</th><th>結果</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="(r, i) in records" :key="i" :class="{ rejected: !r.approved }">
          <td class="ts">{{ r.ts }}</td>
          <td>{{ r.symbol }} <span class="name">{{ r.name }}</span></td>
          <td :class="r.action === 'buy' ? 'pos' : r.action === 'sell' ? 'neg' : ''">{{ actionLabel(r.action) }}</td>
          <td>{{ r.price.toFixed(2) }}</td>
          <td>{{ r.quantity.toLocaleString() }}</td>
          <td>
            <span class="status" :class="r.approved ? 'ok' : 'no'">{{ r.approved ? '已批准' : '已婉拒' }}</span>
          </td>
        </tr>
      </tbody>
    </table>
  </div>
</template>

<style scoped>
.card { margin-top: 1rem; }
h3 { margin: 0 0 0.8rem; }
table { width: 100%; border-collapse: collapse; }
th, td { text-align: right; padding: 0.5rem 0.4rem; border-bottom: 1px solid var(--line); }
th:first-child, td:first-child, th:nth-child(2), td:nth-child(2) { text-align: left; }
th { font-size: 0.78rem; color: var(--muted); font-weight: 600; }
.ts { color: var(--muted); font-size: 0.85rem; white-space: nowrap; }
.name { color: var(--muted); font-size: 0.85rem; }
.pos { color: var(--up); }
.neg { color: var(--down); }
.rejected td { opacity: 0.65; }
.status { font-size: 0.78rem; padding: 0.15rem 0.5rem; border-radius: 6px; }
.status.ok { background: #eaf2ee; color: var(--ok); }
.status.no { background: #efece8; color: var(--muted); }
</style>
