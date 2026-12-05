<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { computed } from "vue";

const props = withDefaults(
  defineProps<{
    label: string;
    value: number | null;
    threshold?: number | null;
    unit?: string;
    direction?: "max" | "min";
    max?: number;
    digits?: number;
    thresholdLabel?: string;
    footLabel?: string;
    valueText?: string;
    trigger?: boolean;
    nullLabel?: string;
  }>(),
  {
    threshold: null,
    unit: "",
    direction: "max",
    max: undefined,
    digits: 1,
    thresholdLabel: "Threshold",
    footLabel: undefined,
    valueText: undefined,
    trigger: false,
    nullLabel: "No data",
  },
);

function niceCeil(v: number): number {
  if (v <= 0) return 1;
  const pow = 10 ** Math.floor(Math.log10(v));
  const n = v / pow;
  const step = n <= 1 ? 1 : n <= 2 ? 2 : n <= 2.5 ? 2.5 : n <= 5 ? 5 : 10;
  return step * pow;
}

const scaleMax = computed(() => props.max ?? niceCeil(Math.max(props.value ?? 0, props.threshold ?? 0) * 1.3));
const pct = (v: number) => Math.max(0, Math.min(100, (v / scaleMax.value) * 100));
const fmt = (v: number) => v.toFixed(props.digits).replace(/\.0+$/, "");

const tone = computed(() => {
  const { value, threshold, direction } = props;
  if (value === null) return "none";
  if (threshold === null || threshold === undefined) return "accent";
  if (props.trigger) return value >= threshold ? "danger" : value >= threshold * 0.85 ? "warn" : "ok";
  const breach = direction === "max" ? value > threshold : value < threshold;
  if (breach) return "danger";
  const near = direction === "max" ? value > threshold * 0.85 : value < threshold * 1.15;
  return near ? "warn" : "ok";
});

const operator = computed(() => (props.trigger || props.direction === "min" ? "≥" : "≤"));
const footText = computed(() =>
  props.footLabel ?? `${props.thresholdLabel} ${operator.value} ${fmt(props.threshold ?? 0)}${props.unit}`,
);

const tickPct = computed(() => (props.threshold === null || props.threshold === undefined ? null : pct(props.threshold)));
const tickAlign = computed(() => {
  const p = tickPct.value ?? 50;
  return p < 18 ? "start" : p > 82 ? "end" : "center";
});

// Qualitative bullet-graph bands (Stephen Few): darker band marks the risk/breach side of the threshold.
const bulletBands = computed(() => {
  if (tickPct.value === null) return null;
  const t = tickPct.value;
  const highIsBad = props.trigger || props.direction === "max";
  if (highIsBad) {
    const warnStart = Math.max(0, t * 0.82);
    return {
      cautionLeft: warnStart,
      cautionWidth: Math.max(0, t - warnStart),
      riskLeft: t,
      riskWidth: Math.max(0, 100 - t),
      riskSide: "end" as const,
    };
  }
  const warnEnd = Math.min(100, t * 1.18);
  return {
    cautionLeft: t,
    cautionWidth: Math.max(0, warnEnd - t),
    riskLeft: 0,
    riskWidth: t,
    riskSide: "start" as const,
  };
});

const statusGlyph = computed(() => {
  if (tone.value === "danger") return props.direction === "min" && !props.trigger ? "▼" : "▲";
  if (tone.value === "warn") return "◆";
  if (tone.value === "ok") return "✓";
  return "";
});
</script>

<template>
  <div class="g-meter" :data-tone="tone">
    <div class="g-meter-head">
      <span class="g-meter-label">{{ label }}</span>
      <span class="g-meter-value">
        <span v-if="statusGlyph" class="g-meter-glyph" aria-hidden="true">{{ statusGlyph }}</span>
        <template v-if="value !== null && valueText">{{ valueText }}</template>
        <template v-else-if="value !== null">{{ fmt(value) }}<small v-if="unit">{{ unit }}</small></template>
        <template v-else>{{ nullLabel }}</template>
      </span>
    </div>
    <div class="g-meter-track" role="img" :aria-label="`${label}: ${value === null ? nullLabel : fmt(value) + unit}`">
      <template v-if="bulletBands && value !== null">
        <div
          class="g-meter-band g-meter-band--caution"
          :style="{ left: `${bulletBands.cautionLeft}%`, width: `${bulletBands.cautionWidth}%` }"
        />
        <div
          class="g-meter-band g-meter-band--risk"
          :data-side="bulletBands.riskSide"
          :style="{ left: `${bulletBands.riskLeft}%`, width: `${bulletBands.riskWidth}%` }"
        />
      </template>
      <div class="g-meter-fill" :style="{ width: `${value === null ? 100 : pct(value)}%` }" />
      <div v-if="tickPct !== null" class="g-meter-tick" :style="{ left: `${tickPct}%` }" />
    </div>
    <div v-if="tickPct !== null" class="g-meter-foot">
      <span class="g-meter-tick-label" :data-align="tickAlign" :style="{ left: `${tickPct}%` }">
        {{ footText }}
      </span>
    </div>
  </div>
</template>
