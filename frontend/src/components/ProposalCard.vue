<script setup lang="ts">
import { computed } from 'vue'
import type { Proposal, RiskResult } from '../api'

const props = defineProps<{ proposal: Proposal; risk: RiskResult }>()

const actionMeta = computed(() => {
  switch (props.proposal.action) {
    case 'buy':
      return { label: '買進', color: 'var(--up)' }
    case 'sell':
      return { label: '賣出', color: 'var(--down)' }
    default:
      return { label: '觀望', color: 'var(--muted)' }
  }
})

const confidencePct = computed(() => Math.round(props.proposal.confidence * 100))
</script>

<template>
  <div class="card proposal">
    <div class="head">
      <span class="badge" :style="{ background: actionMeta.color }">{{ actionMeta.label }}</span>
      <span class="strategy">{{ proposal.strategy }}</span>
      <span class="risk-badge" :class="risk.approved ? 'ok' : 'no'">
        {{ risk.approved ? '✓ 通過風控' : '✕ 風控擋下' }}
      </span>
    </div>

    <div class="grid">
      <div><label>建議價</label><b>{{ proposal.price }}</b></div>
      <div><label>數量</label><b>{{ proposal.quantity.toLocaleString() }} 股</b></div>
      <div>
        <label>信心</label>
        <div class="conf">
          <div class="conf-bar"><span :style="{ width: confidencePct + '%' }" /></div>
          <b>{{ confidencePct }}%</b>
        </div>
      </div>
    </div>

    <div class="text"><label>理由</label><p>{{ proposal.reason }}</p></div>
    <div class="text"><label>風險</label><p>{{ proposal.risk }}</p></div>

    <p v-if="!risk.approved" class="risk-msg">⚠ {{ risk.message }}</p>
  </div>
</template>

<style scoped>
.proposal { margin-top: 1rem; }
.head { display: flex; align-items: center; gap: 0.6rem; margin-bottom: 1rem; }
.badge { color: #fff; padding: 0.2rem 0.7rem; border-radius: 999px; font-size: 0.9rem; font-weight: 600; }
.strategy { color: var(--muted); }
.risk-badge { margin-left: auto; font-size: 0.85rem; padding: 0.2rem 0.6rem; border-radius: 6px; }
.risk-badge.ok { background: #eaf2ee; color: var(--ok); }
.risk-badge.no { background: #f6ebeb; color: var(--err); }
.grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 1rem; margin-bottom: 1rem; }
label { display: block; font-size: 0.78rem; color: var(--muted); margin-bottom: 0.2rem; }
.grid b { font-size: 1.15rem; }
.conf { display: flex; align-items: center; gap: 0.5rem; }
.conf-bar { flex: 1; height: 8px; background: var(--line); border-radius: 999px; overflow: hidden; }
.conf-bar span { display: block; height: 100%; background: var(--sage); }
.text { margin-top: 0.6rem; }
.text p { margin: 0.1rem 0 0; }
.risk-msg { color: var(--err); margin-top: 0.8rem; font-size: 0.9rem; }
</style>
