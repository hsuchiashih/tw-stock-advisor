<script setup lang="ts">
import { computed, ref } from 'vue'
import type { Candle, TradeMarker } from '../api'

const props = defineProps<{ candles: Candle[]; markers?: TradeMarker[]; refPrice?: number }>()

const W = 560
const H = 220
const PAD_T = 12
const PAD_B = 26
const PAD_R = 44
const PAD_L = 6

const svgEl = ref<SVGSVGElement | null>(null)
const hoverIdx = ref<number | null>(null)

const view = computed(() => {
  const cs = props.candles
  if (cs.length === 0) return null

  let min = Math.min(...cs.map((c) => c.low))
  let max = Math.max(...cs.map((c) => c.high))
  if (props.refPrice != null) {
    min = Math.min(min, props.refPrice)
    max = Math.max(max, props.refPrice)
  }
  const span = max - min || 1
  const plotW = W - PAD_L - PAD_R
  const plotH = H - PAD_T - PAD_B
  const slot = plotW / cs.length
  const bodyW = Math.max(2, slot * 0.6)

  const xAt = (i: number) => PAD_L + slot * (i + 0.5)
  const y = (v: number) => PAD_T + (1 - (v - min) / span) * plotH

  const candles = cs.map((c, i) => {
    const cx = xAt(i)
    const up = c.close >= c.open
    const yo = y(c.open)
    const yc = y(c.close)
    return {
      cx,
      up,
      wickTop: y(c.high),
      wickBottom: y(c.low),
      bodyY: Math.min(yo, yc),
      bodyH: Math.max(1, Math.abs(yc - yo)),
      bodyW,
    }
  })

  const smaLine = (key: 'sma10' | 'sma20') =>
    cs
      .map((c, i) => (c[key] != null ? `${xAt(i).toFixed(1)},${y(c[key]!).toFixed(1)}` : null))
      .filter((p): p is string => p !== null)
      .join(' ')

  const gridY = [0, 0.25, 0.5, 0.75, 1].map((t) => ({
    y: PAD_T + t * plotH,
    label: (max - t * span).toFixed(1),
  }))

  // 日期刻度：頭、尾與中間平均取點
  const tickCount = Math.min(5, cs.length)
  const dateTicks = Array.from({ length: tickCount }, (_, k) => {
    const i = Math.round((k / (tickCount - 1 || 1)) * (cs.length - 1))
    return { x: xAt(i), label: cs[i].date.slice(5) }
  })

  // 買賣標記：買進在 K 棒下方（紅三角朝上）、賣出在上方（綠三角朝下）
  const dateIndex = new Map(cs.map((c, i) => [c.date, i]))
  const markers = (props.markers ?? [])
    .filter((m) => dateIndex.has(m.date))
    .map((m) => {
      const i = dateIndex.get(m.date)!
      const cx = xAt(i)
      const size = Math.min(5, Math.max(3, slot * 0.45))
      if (m.action === 'buy') {
        const top = y(cs[i].low) + 6
        return { action: m.action, points: `${cx},${top} ${cx - size},${top + size * 1.6} ${cx + size},${top + size * 1.6}` }
      }
      const bottom = y(cs[i].high) - 6
      return { action: m.action, points: `${cx},${bottom} ${cx - size},${bottom - size * 1.6} ${cx + size},${bottom - size * 1.6}` }
    })

  return {
    candles,
    sma10: smaLine('sma10'),
    sma20: smaLine('sma20'),
    gridY,
    dateTicks,
    markers,
    refY: props.refPrice != null ? y(props.refPrice) : null,
    slot,
    plotH,
  }
})

const hovered = computed(() => {
  const i = hoverIdx.value
  if (i === null || !view.value) return null
  const c = props.candles[i]
  if (!c) return null
  return { ...c, cx: view.value.candles[i].cx }
})

function onMove(e: MouseEvent) {
  if (!svgEl.value || !view.value) return
  const rect = svgEl.value.getBoundingClientRect()
  const fx = ((e.clientX - rect.left) / rect.width) * W
  const i = Math.floor((fx - PAD_L) / view.value.slot)
  hoverIdx.value = i >= 0 && i < props.candles.length ? i : null
}
</script>

<template>
  <div class="wrap">
    <div class="meta">
      <span class="legend"><i class="sma10" />SMA10</span>
      <span class="legend"><i class="sma20" />SMA20</span>
      <span v-if="refPrice != null" class="legend"><i class="refline" />建議價</span>
      <span v-if="hovered" class="readout">
        {{ hovered.date }}　開 {{ hovered.open.toFixed(2) }}　高 {{ hovered.high.toFixed(2) }}　低
        {{ hovered.low.toFixed(2) }}　收
        <b :class="hovered.close >= hovered.open ? 'pos' : 'neg'">{{ hovered.close.toFixed(2) }}</b>
      </span>
    </div>

    <svg v-if="view" ref="svgEl" :viewBox="`0 0 ${W} ${H}`" class="chart" @mousemove="onMove" @mouseleave="hoverIdx = null">
      <!-- 水平格線與右側價格刻度 -->
      <g class="grid">
        <line v-for="g in view.gridY" :key="g.y" :x1="PAD_L" :x2="W - PAD_R" :y1="g.y" :y2="g.y" />
        <text v-for="g in view.gridY" :key="'t' + g.y" :x="W - PAD_R + 4" :y="g.y + 3">{{ g.label }}</text>
      </g>
      <!-- 日期刻度 -->
      <g class="grid">
        <text v-for="t in view.dateTicks" :key="t.x" :x="t.x" :y="H - 8" text-anchor="middle">{{ t.label }}</text>
      </g>
      <!-- 十字游標 -->
      <line
        v-if="hovered"
        :x1="hovered.cx"
        :x2="hovered.cx"
        :y1="PAD_T"
        :y2="PAD_T + view.plotH"
        class="crosshair"
      />
      <!-- 蠟燭 -->
      <g v-for="(c, i) in view.candles" :key="i" :class="c.up ? 'up' : 'down'">
        <line :x1="c.cx" :x2="c.cx" :y1="c.wickTop" :y2="c.wickBottom" class="wick" />
        <rect :x="c.cx - c.bodyW / 2" :y="c.bodyY" :width="c.bodyW" :height="c.bodyH" class="body" />
      </g>
      <!-- 均線 -->
      <polyline v-if="view.sma10" :points="view.sma10" class="sma sma10" />
      <polyline v-if="view.sma20" :points="view.sma20" class="sma sma20" />
      <!-- 建議價 -->
      <line v-if="view.refY != null" :x1="PAD_L" :x2="W - PAD_R" :y1="view.refY" :y2="view.refY" class="refline" />
      <!-- 買賣點 -->
      <polygon v-for="(m, i) in view.markers" :key="'m' + i" :points="m.points" :class="m.action" />
    </svg>
  </div>
</template>

<style scoped>
.wrap { position: relative; }
.meta { display: flex; align-items: center; gap: 0.8rem; flex-wrap: wrap; margin-bottom: 0.3rem; min-height: 1.2rem; }
.legend { display: inline-flex; align-items: center; gap: 0.25rem; font-size: 0.72rem; color: var(--muted); }
.legend i { width: 14px; height: 0; border-top: 2px solid; display: inline-block; }
.legend i.sma10 { border-color: var(--slate); }
.legend i.sma20 { border-color: var(--sand); }
.legend i.refline { border-top-style: dashed; border-color: var(--lavender); }
.readout { margin-left: auto; font-size: 0.72rem; color: var(--muted); font-variant-numeric: tabular-nums; }
.readout .pos { color: var(--up); }
.readout .neg { color: var(--down); }

.chart {
  width: 100%;
  height: 220px;
  background: linear-gradient(180deg, #fbfaf8, #f3efe9);
  border-radius: 10px;
}
.grid line { stroke: var(--line); stroke-width: 1; }
.grid text { fill: var(--muted); font-size: 9px; }
.crosshair { stroke: var(--muted); stroke-width: 1; stroke-dasharray: 3 3; opacity: 0.7; }
.up .wick, .up .body { stroke: var(--up); }
.up .body { fill: var(--up); }
.down .wick, .down .body { stroke: var(--down); }
.down .body { fill: var(--down); }
.wick { stroke-width: 1; }
.body { stroke-width: 1; }
.sma { fill: none; stroke-width: 1.5; opacity: 0.9; }
.sma10 { stroke: var(--slate); }
.sma20 { stroke: var(--sand); }
.refline { stroke: var(--lavender); stroke-width: 1.2; stroke-dasharray: 5 4; }
polygon.buy { fill: var(--up); }
polygon.sell { fill: var(--down); }
</style>
