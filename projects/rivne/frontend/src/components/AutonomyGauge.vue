<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { computed } from "vue";
import { fmt, ui } from "../store.ts";
import type { RangeTriple } from "../types.ts";
import { fill } from "../ui-copy.ts";

const props = defineProps<{ range: RangeTriple; outageHours: number | null }>();

const max = computed(() => {
  const top = Math.max(props.range.high * 1.2, props.outageHours ?? 0, 4);
  return Math.ceil(top / 2) * 2;
});

const pct = (v: number) => Math.max(0, Math.min(100, (v / max.value) * 100));

const coverage = computed(() =>
  props.outageHours ? Math.min(100, Math.round((props.range.mid / props.outageHours) * 100)) : null,
);
</script>

<template>
  <div class="ag">
    <div class="ag-head">
      <span class="ag-val">{{ fmt(range.mid, 1) }}<small> {{ ui.hoursShort }}</small></span>
      <span class="ag-range g-num">{{ fmt(range.low, 1) }} – {{ fmt(range.high, 1) }} {{ ui.hoursShort }}</span>
    </div>
    <div class="ag-bullet" role="img" :aria-label="`${fmt(range.mid, 1)} ${ui.hoursShort} (${fmt(range.low, 1)}–${fmt(range.high, 1)})`">
      <span class="ag-band" :style="{ left: `${pct(range.low)}%`, width: `${Math.max(2, pct(range.high) - pct(range.low))}%` }" />
      <span class="ag-fill" :style="{ width: `${pct(range.mid)}%` }" />
      <span v-if="outageHours" class="ag-target" :style="{ left: `${pct(outageHours)}%` }" :title="`${fmt(outageHours, 1)} ${ui.hoursShort}`" />
    </div>
    <div class="ag-note">
      <template v-if="coverage !== null && outageHours">{{ fill(ui.autonomyCover, { pct: coverage, hours: fmt(outageHours, 1) }) }}</template>
      <template v-else>{{ ui.autonomyNoOutage }}</template>
    </div>
  </div>
</template>

<style scoped>
.ag {
  display: flex;
  flex-direction: column;
  gap: 7px;
}

.ag-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 10px;
}

.ag-val {
  font-family: var(--g-font-display);
  font-size: 22px;
  font-weight: 660;
  line-height: 1;
  letter-spacing: -0.03em;
  font-variant-numeric: tabular-nums;
  color: var(--g-ink);
}

.ag-val small {
  font-size: 13px;
  color: var(--g-ink-3);
}

.ag-range {
  font-size: 11.5px;
  color: var(--g-ink-3);
}

.ag-bullet {
  position: relative;
  height: 14px;
  border-radius: 999px;
  background: var(--g-inset-2);
  box-shadow: inset 0 0 0 1px var(--g-line);
}

.ag-band {
  position: absolute;
  top: 0;
  bottom: 0;
  border-radius: 999px;
  background: color-mix(in srgb, var(--g-accent-2) 24%, transparent);
}

.ag-fill {
  position: absolute;
  top: 4px;
  bottom: 4px;
  left: 0;
  border-radius: 999px;
  background: var(--g-accent-2);
  transition: width 0.35s var(--g-ease);
}

.ag-target {
  position: absolute;
  top: -3px;
  bottom: -3px;
  width: 2px;
  margin-left: -1px;
  border-radius: 2px;
  background: var(--g-ink);
}

.ag-note {
  font-size: 12px;
  line-height: 1.35;
  color: var(--g-ink-2);
  font-weight: 540;
}
</style>
