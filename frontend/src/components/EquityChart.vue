<script setup lang="ts">
import { computed, ref } from 'vue'
import type { EquityPoint } from '../api'

const props = defineProps<{ points: EquityPoint[]; baseline: number; buyHold?: EquityPoint[] }>()

const W = 560
const H = 220
const PAD_T = 12
const PAD_B = 26
const PAD_R = 56
const PAD_L = 6

const svgEl = ref<SVGSVGElement | null>(null)
const hoverIdx = ref<number | null>(null)

const view = computed(() => {
  const pts = props.points
  if (pts.length < 2) return null
  const bh = props.buyHold ?? []
  const vals = pts.map((p) => p.equity).concat(bh.map((p) => p.equity)).concat(props.baseline)
  const min = Math.min(...vals)
  const max = Math.max(...vals)
  const span = max - min || 1
  const plotW = W - PAD_L - PAD_R
  const plotH = H - PAD_T - PAD_B

  const x = (i: number) => PAD_L + (i / (pts.length - 1)) * plotW
  const y = (v: number) => PAD_T + (1 - (v - min) / span) * plotH

  const coords = pts.map((p, i) => `${x(i).toFixed(1)},${y(p.equity).toFixed(1)}`)
  const line = coords.join(' ')
  const area = `${PAD_L},${(PAD_T + plotH).toFixed(1)} ${line} ${(PAD_L + plotW).toFixed(1)},${(PAD_T + plotH).toFixed(1)}`
  const bhLine = bh.map((p, i) => `${x(i).toFixed(1)},${y(p.equity).toFixed(1)}`).join(' ')

  const gridY = [0, 0.5, 1].map((t) => ({
    y: PAD_T + t * plotH,
    label: Math.round(max - t * span).toLocaleString(),
  }))

  const tickCount = Math.min(5, pts.length)
  const dateTicks = Array.from({ length: tickCount }, (_, k) => {
    const i = Math.round((k / (tickCount - 1 || 1)) * (pts.length - 1))
    return { x: x(i), label: pts[i].date.slice(5) }
  })

  return { line, area, bhLine, base: y(props.baseline), gridY, dateTicks, x, plotH, plotW }
})

const rising = computed(() => {
  const pts = props.points
  return pts.length >= 2 && pts[pts.length - 1].equity >= props.baseline
})

const hovered = computed(() => {
  const i = hoverIdx.value
  if (i === null || !view.value) return null
  const p = props.points[i]
  if (!p) return null
  return { ...p, bh: props.buyHold?.[i]?.equity ?? null, cx: view.value.x(i) }
})

function onMove(e: MouseEvent) {
  if (!svgEl.value || !view.value) return
  const rect = svgEl.value.getBoundingClientRect()
  const fx = ((e.clientX - rect.left) / rect.width) * W
  const i = Math.round(((fx - PAD_L) / view.value.plotW) * (props.points.length - 1))
  hoverIdx.value = i >= 0 && i < props.points.length ? i : null
}

const money = (n: number) => Math.round(n).toLocaleString()
</script>

<template>
  <div class="wrap">
    <div class="meta">
      <span class="legend"><i :class="rising ? 'strat-up' : 'strat-down'" />策略</span>
      <span v-if="buyHold?.length" class="legend"><i class="bh" />買進持有</span>
      <span class="legend"><i class="base" />本金</span>
      <span v-if="hovered" class="readout">
        {{ hovered.date }}　策略 {{ money(hovered.equity) }}<template v-if="hovered.bh != null">　買進持有 {{ money(hovered.bh) }}</template>
      </span>
    </div>

    <svg v-if="view" ref="svgEl" :viewBox="`0 0 ${W} ${H}`" class="chart" @mousemove="onMove" @mouseleave="hoverIdx = null">
      <g class="grid">
        <line v-for="g in view.gridY" :key="g.y" :x1="PAD_L" :x2="W - PAD_R" :y1="g.y" :y2="g.y" />
        <text v-for="g in view.gridY" :key="'t' + g.y" :x="W - PAD_R + 4" :y="g.y + 3">{{ g.label }}</text>
      </g>
      <g class="grid">
        <text v-for="t in view.dateTicks" :key="t.x" :x="t.x" :y="H - 8" text-anchor="middle">{{ t.label }}</text>
      </g>
      <!-- 起始本金基準線 -->
      <line :x1="PAD_L" :x2="W - PAD_R" :y1="view.base" :y2="view.base" class="baseline" />
      <polygon :points="view.area" :class="rising ? 'area-up' : 'area-down'" />
      <!-- 買進持有基準 -->
      <polyline v-if="view.bhLine" :points="view.bhLine" class="bh-line" />
      <polyline :points="view.line" fill="none" :stroke="rising ? 'var(--up)' : 'var(--down)'" stroke-width="2" />
      <line v-if="hovered" :x1="hovered.cx" :x2="hovered.cx" :y1="PAD_T" :y2="PAD_T + view.plotH" class="crosshair" />
    </svg>
  </div>
</template>

<style scoped>
.wrap { position: relative; }
.meta { display: flex; align-items: center; gap: 0.8rem; flex-wrap: wrap; margin-bottom: 0.3rem; min-height: 1.2rem; }
.legend { display: inline-flex; align-items: center; gap: 0.25rem; font-size: 0.72rem; color: var(--muted); }
.legend i { width: 14px; height: 0; border-top: 2px solid; display: inline-block; }
.legend i.strat-up { border-color: var(--up); }
.legend i.strat-down { border-color: var(--down); }
.legend i.bh { border-top-style: dashed; border-color: var(--sand); }
.legend i.base { border-top-style: dashed; border-color: var(--muted); }
.readout { margin-left: auto; font-size: 0.72rem; color: var(--muted); font-variant-numeric: tabular-nums; }

.chart { width: 100%; height: 220px; background: linear-gradient(180deg, #fbfaf8, #f3efe9); border-radius: 10px; }
.grid line { stroke: var(--line); }
.grid text { fill: var(--muted); font-size: 9px; }
.baseline { stroke: var(--muted); stroke-width: 1; stroke-dasharray: 4 4; opacity: 0.6; }
.bh-line { fill: none; stroke: var(--sand); stroke-width: 1.5; stroke-dasharray: 5 4; }
.crosshair { stroke: var(--muted); stroke-width: 1; stroke-dasharray: 3 3; opacity: 0.7; }
.area-up { fill: rgba(181, 107, 107, 0.1); }
.area-down { fill: rgba(90, 138, 114, 0.1); }
</style>
