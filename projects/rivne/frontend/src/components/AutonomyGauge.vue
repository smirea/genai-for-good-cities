<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { computed } from "vue";
import { fmt, ui } from "../store.ts";
import type { RangeTriple } from "../types.ts";
import { fill } from "../ui-copy.ts";

const props = defineProps<{ range: RangeTriple; outageHours: number | null }>();

const R = 52;
const CX = 64;
const CY = 64;

const max = computed(() => {
  const top = Math.max(props.range.high * 1.2, props.outageHours ?? 0, 4);
  return Math.ceil(top / 2) * 2;
});

function angle(v: number): number {
  return Math.PI * (1 - Math.max(0, Math.min(1, v / max.value)));
}

function point(v: number, r = R): [number, number] {
  const a = angle(v);
  return [CX + r * Math.cos(a), CY - r * Math.sin(a)];
}

function arc(from: number, to: number, r = R): string {
  const [x1, y1] = point(from, r);
  const [x2, y2] = point(to, r);
  return `M ${x1.toFixed(2)} ${y1.toFixed(2)} A ${r} ${r} 0 0 1 ${x2.toFixed(2)} ${y2.toFixed(2)}`;
}

const needle = computed(() => point(props.range.mid, R - 14));
const outageTick = computed(() => (props.outageHours ? [point(props.outageHours, R + 8), point(props.outageHours, R - 8)] : null));
const coverage = computed(() =>
  props.outageHours ? Math.min(100, Math.round((props.range.mid / props.outageHours) * 100)) : null,
);
</script>

<template>
  <div class="ag">
    <svg viewBox="0 0 128 76" class="ag-svg" role="img" :aria-label="`${fmt(range.mid, 1)} ${ui.hoursShort}`">
      <path :d="arc(0, max)" class="ag-track" />
      <path :d="arc(range.low, range.high)" class="ag-band" />
      <path :d="arc(0, range.mid)" class="ag-fill" />
      <line v-if="outageTick" :x1="outageTick[0][0]" :y1="outageTick[0][1]" :x2="outageTick[1][0]" :y2="outageTick[1][1]" class="ag-outage" />
      <line :x1="CX" :y1="CY" :x2="needle[0]" :y2="needle[1]" class="ag-needle" />
      <circle :cx="CX" :cy="CY" r="4" class="ag-hub" />
    </svg>
    <div class="ag-read">
      <div class="ag-val">{{ fmt(range.mid, 1) }}<small> {{ ui.hoursShort }}</small></div>
      <div class="ag-range g-num">{{ fmt(range.low, 1) }} – {{ fmt(range.high, 1) }} {{ ui.hoursShort }}</div>
      <div class="ag-note">
        <template v-if="coverage !== null && outageHours">{{ fill(ui.autonomyCover, { pct: coverage, hours: fmt(outageHours, 1) }) }}</template>
        <template v-else>{{ ui.autonomyNoOutage }}</template>
      </div>
    </div>
  </div>
</template>

<style scoped>
.ag {
  display: flex;
  align-items: center;
  gap: 12px;
}

.ag-svg {
  flex: none;
  width: 118px;
  height: 70px;
  overflow: visible;
}

.ag-track,
.ag-band,
.ag-fill {
  fill: none;
  stroke-linecap: round;
}

.ag-track {
  stroke: var(--g-inset-2);
  stroke-width: 10;
}

.ag-band {
  stroke: color-mix(in srgb, var(--g-accent-2) 30%, transparent);
  stroke-width: 10;
}

.ag-fill {
  stroke: var(--g-accent-2);
  stroke-width: 4;
}

.ag-outage {
  stroke: var(--g-danger);
  stroke-width: 2.5;
  stroke-linecap: round;
}

.ag-needle {
  stroke: var(--g-ink);
  stroke-width: 2.5;
  stroke-linecap: round;
  transition: all 0.5s var(--g-ease);
}

.ag-hub {
  fill: var(--g-ink);
}

.ag-val {
  font-family: var(--g-font-display);
  font-size: 24px;
  font-weight: 680;
  line-height: 1;
  letter-spacing: -0.03em;
  color: var(--g-ink);
}

.ag-val small {
  font-size: 13px;
  color: var(--g-ink-3);
}

.ag-range {
  margin-top: 3px;
  font-size: 11.5px;
  color: var(--g-ink-3);
}

.ag-note {
  margin-top: 4px;
  font-size: 12px;
  line-height: 1.35;
  color: var(--g-accent-2);
  font-weight: 560;
}
</style>
