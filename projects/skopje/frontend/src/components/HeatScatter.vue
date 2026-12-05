<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { computed, ref } from "vue";
import { fmt, municipalities, munName, selectedMunicipality, state, ui } from "../store.ts";

const W = 560;
const H = 300;
const PAD = { l: 44, r: 18, t: 16, b: 38 };
const X_MAX = 40;
const Y_MIN = 1;
const Y_MAX = 4.6;
const BARE_X = 20;
const HOT_Y = 3;

const HIGHLIGHT = new Set(["SKP-MUN-CAIR", "SKP-MUN-CENTAR"]);
const hoveredId = ref<string | null>(null);

const sx = (v: number) => PAD.l + (v / X_MAX) * (W - PAD.l - PAD.r);
const sy = (v: number) => PAD.t + (1 - (v - Y_MIN) / (Y_MAX - Y_MIN)) * (H - PAD.t - PAD.b);

const xTicks = [0, 10, 20, 30, 40];
const yTicks = [1, 2, 3, 4];

const points = computed(() =>
  municipalities.value.map((m) => ({
    m,
    id: m.municipality_id,
    x: sx(m.biotope_canopy_pct),
    y: sy(m.uhi_delta_c),
    tier: m.priority_tier === "critical" ? "critical" : m.priority_tier === "high" ? "high" : "moderate",
    key: HIGHLIGHT.has(m.municipality_id),
    selected: selectedMunicipality.value?.municipality_id === m.municipality_id,
  })),
);

const hovered = computed(() => points.value.find((p) => p.id === hoveredId.value) ?? null);

function pick(id: string) {
  state.impactSelected = id;
}
</script>

<template>
  <div class="scatter-wrap" @pointerleave="hoveredId = null">
    <div v-if="hovered" class="g-tip scatter-tip" role="status" aria-live="polite">
      <div class="g-tip-val">+{{ fmt(hovered.m.uhi_delta_c, 1) }}°C · {{ fmt(hovered.m.biotope_canopy_pct, 1) }}%</div>
      <div class="g-tip-sub">{{ munName(hovered.m) }} · {{ ui.overdueTrees }}: {{ hovered.m.overdue_obligation_trees }}</div>
    </div>
    <svg class="scatter" :viewBox="`0 0 ${W} ${H}`" role="img" :aria-label="`${ui.scatterTitle}: ${ui.yAxis} / ${ui.xAxis}`">
      <rect :x="sx(0)" :y="sy(Y_MAX)" :width="sx(BARE_X) - sx(0)" :height="sy(HOT_Y) - sy(Y_MAX)" class="zone-hot" rx="6" />
      <text :x="sx(0) + 8" :y="sy(Y_MAX) + 16" class="zone-label">{{ ui.hotBare }}</text>

      <g class="axes">
        <g v-for="v in yTicks" :key="`y${v}`">
          <line :x1="PAD.l" :x2="W - PAD.r" :y1="sy(v)" :y2="sy(v)" class="gridline" />
          <text :x="PAD.l - 8" :y="sy(v) + 3.5" class="tick" text-anchor="end">+{{ v }}°</text>
        </g>
        <g v-for="v in xTicks" :key="`x${v}`">
          <line :x1="sx(v)" :x2="sx(v)" :y1="PAD.t" :y2="H - PAD.b" class="gridline is-v" />
          <text :x="sx(v)" :y="H - PAD.b + 16" class="tick" text-anchor="middle">{{ v }}%</text>
        </g>
        <text :x="W - PAD.r" :y="H - 6" class="axis-label" text-anchor="end">{{ ui.xAxis }} →</text>
        <text :x="12" :y="PAD.t + 2" class="axis-label" transform-origin="12 18" :transform="`rotate(-90 12 ${PAD.t + 2})`" text-anchor="end">
          {{ ui.yAxis }} →
        </text>
      </g>

      <g
        v-for="p in points"
        :key="p.id"
        class="pt"
        :class="[`is-${p.tier}`, { 'is-key': p.key, 'is-sel': p.selected, 'is-dim': hoveredId !== null && hoveredId !== p.id }]"
        role="button"
        tabindex="0"
        :aria-label="`${munName(p.m)} · +${fmt(p.m.uhi_delta_c, 1)} °C · ${fmt(p.m.biotope_canopy_pct, 1)}%`"
        :aria-pressed="p.selected"
        @pointerenter="hoveredId = p.id"
        @focus="hoveredId = p.id"
        @blur="hoveredId = null"
        @click="pick(p.id)"
        @keydown.enter.prevent="pick(p.id)"
        @keydown.space.prevent="pick(p.id)"
      >
        <circle v-if="p.selected" :cx="p.x" :cy="p.y" r="13" class="pt-halo" />
        <circle v-else-if="hoveredId === p.id" :cx="p.x" :cy="p.y" r="12" class="pt-hover-ring" />
        <circle :cx="p.x" :cy="p.y" :r="p.key ? 7 : 5.5" class="pt-dot" />
        <text
          v-if="p.key || p.selected"
          :x="p.x > W * 0.62 ? p.x - 11 : p.x + 11"
          :y="p.y - 9"
          :text-anchor="p.x > W * 0.62 ? 'end' : 'start'"
          class="pt-label"
        >
          {{ munName(p.m) }}
          <tspan class="pt-val">+{{ fmt(p.m.uhi_delta_c, 1) }}° · {{ fmt(p.m.biotope_canopy_pct, 1) }}%</tspan>
        </text>
      </g>
    </svg>
  </div>
</template>

<style scoped>
.scatter-wrap {
  position: relative;
}

.scatter-tip {
  position: absolute;
  top: 6px;
  right: 8px;
  z-index: 2;
}

.scatter {
  display: block;
  width: 100%;
  height: auto;
  touch-action: pan-y;
}

.zone-hot {
  fill: var(--g-heat-soft);
  stroke: var(--g-heat-line);
  stroke-dasharray: 4 3;
}

.zone-label {
  fill: var(--g-heat-strong);
  font-size: 10.5px;
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase;
}

.gridline {
  stroke: var(--g-line);
}

.gridline.is-v {
  stroke-dasharray: 2 4;
}

.tick {
  fill: var(--g-ink-3);
  font-family: var(--g-mono);
  font-size: 10px;
}

.axis-label {
  fill: var(--g-ink-3);
  font-size: 10.5px;
  font-weight: 600;
}

.pt {
  cursor: pointer;
  outline: none;
  transition: opacity 0.14s var(--g-ease);
}

.pt.is-dim {
  opacity: 0.4;
}

.pt-dot {
  fill: var(--g-ink-3);
  stroke: var(--g-sheet);
  stroke-width: 2;
  transition: r 0.15s;
}

.pt.is-high .pt-dot {
  fill: var(--g-warn-bar);
}

.pt.is-critical .pt-dot {
  fill: var(--g-heat);
}

.pt.is-key .pt-dot {
  fill: var(--g-heat-strong);
}

.pt:hover .pt-dot,
.pt:focus-visible .pt-dot {
  stroke: var(--g-ink);
}

.pt-halo {
  fill: var(--g-accent-soft);
  stroke: var(--g-accent);
  stroke-width: 1.5;
}

.pt-hover-ring {
  fill: none;
  stroke: var(--g-ink-2);
  stroke-width: 1.4;
  stroke-dasharray: 3 2;
}

.pt-label {
  fill: var(--g-ink);
  font-size: 11.5px;
  font-weight: 680;
  paint-order: stroke;
  stroke: var(--g-sheet);
  stroke-width: 3.5px;
}

.pt-val {
  fill: var(--g-ink-3);
  font-family: var(--g-mono);
  font-size: 10px;
  font-weight: 500;
}
</style>
