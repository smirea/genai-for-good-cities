<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { SegmentedControl } from "@genai-cities/genie-ui";
import { computed, ref } from "vue";
import { actualHeatTariff, fmt, GRANT_STEPS, isHeatTariffRun, localized, scenarioTitle, setGrant, state, t, ui } from "../store.ts";
import type { PaybackRange, ScenarioItem } from "../types.ts";

type SeriesKey = "owner_payback_years" | "owner_payback_after_grant_years" | "municipal_fiscal_payback_years";

const SERIES: Array<{ key: SeriesKey; color: string }> = [
  { key: "owner_payback_years", color: "var(--g-series-a)" },
  { key: "owner_payback_after_grant_years", color: "var(--g-series-b)" },
  { key: "municipal_fiscal_payback_years", color: "var(--g-series-c)" },
];

const activeTip = ref<{ id: string; label: string; range: string; basis: string } | null>(null);

function formatBand(r: PaybackRange): string {
  if (r.mid_years === null) return ui.value.notRecovered;
  const lo = r.low_years !== null ? fmt(r.low_years, 1) : "—";
  const hi = r.high_years !== null ? fmt(r.high_years, 1) : `${fmt(r.mid_years, 1)}+`;
  return `${fmt(r.mid_years, 1)} ${ui.value.yr} (${lo}–${hi})`;
}

function showTip(sc: ScenarioItem, key: SeriesKey) {
  const r = sc[key];
  activeTip.value = {
    id: `${sc.scenario_id}:${key}`,
    label: `${title(sc)} · ${seriesLabels.value[key]}`,
    range: formatBand(r),
    basis: localized(r.basis, r.basis_uk),
  };
}

const seriesLabels = computed<Record<SeriesKey, string>>(() => ({
  owner_payback_years: t.value.scenarios.barOwnerGross,
  owner_payback_after_grant_years: t.value.scenarios.barOwnerGrant,
  municipal_fiscal_payback_years: t.value.scenarios.barMunicipalFiscal,
}));

const domain = computed(() => {
  const values: number[] = [];
  for (const s of state.run?.scenarios ?? []) {
    values.push(s.measure_lifetime_years);
    for (const { key } of SERIES) {
      const r = s[key];
      for (const v of [r.low_years, r.mid_years, r.high_years]) if (v !== null) values.push(v);
    }
  }
  const max = Math.max(10, ...values);
  return Math.ceil((max + 1) / 5) * 5;
});

const ticks = computed(() => Array.from({ length: domain.value / 5 + 1 }, (_, i) => i * 5));

function pct(v: number): number {
  return Math.max(0, Math.min(100, (v / domain.value) * 100));
}

function bar(r: PaybackRange, lifetime: number) {
  const low = r.low_years ?? lifetime;
  const high = r.high_years ?? lifetime;
  const open = r.high_years === null;
  return {
    left: pct(low),
    width: Math.max(0.8, pct(high) - pct(low)),
    open,
    unrecovered: r.mid_years === null,
    mid: r.mid_years === null ? null : pct(r.mid_years),
  };
}

const caption = computed(() =>
  isHeatTariffRun.value
    ? `${t.value.scenarios.chartLegendHeatPrefix} ${fmt(actualHeatTariff.value)} ${t.value.scenarios.chartLegendHeatSuffix}`
    : t.value.scenarios.chartLegendSme,
);

function title(s: ScenarioItem): string {
  return scenarioTitle(s);
}

const grantOptions = computed(() =>
  GRANT_STEPS.map((v) => ({ value: v, label: v === null ? t.value.scenarios.grantAuto : `${Math.round(v * 100)}%` })),
);

function onGrant(v: unknown) {
  void setGrant(v as number | null);
}
</script>

<template>
  <section v-if="state.run" class="g-sheet pb">
    <header class="g-sheet-head">
      <div>
        <h2 class="g-sheet-title">{{ t.scenarios.chartHeading }}</h2>
        <p class="g-sheet-sub">{{ ui.paybackDesc }}</p>
      </div>
      <div class="pb-grant">
        <span class="g-label">{{ ui.grantTitle }}</span>
        <SegmentedControl
          :model-value="state.grantOverride"
          :options="grantOptions"
          size="sm"
          :disabled="state.running || !state.profile"
          :aria-label="ui.grantTitle"
          @update:model-value="onGrant"
        />
      </div>
    </header>

    <div class="g-sheet-body pb-body" :style="{ '--ticks': domain / 5 }" @pointerleave="activeTip = null">
      <div class="pb-top">
        <ul class="pb-legend">
          <li v-for="s in SERIES" :key="s.key" :style="{ '--c': s.color }"><span class="pb-sw" />{{ seriesLabels[s.key] }}</li>
          <li class="pb-legend-life"><span class="pb-sw pb-sw--life" />{{ ui.lifetime }}</li>
        </ul>
        <div v-if="activeTip" class="g-tip pb-tip" role="status" aria-live="polite">
          <div class="g-tip-val">{{ activeTip.range }}</div>
          <div class="g-tip-sub">{{ activeTip.label }}</div>
        </div>
      </div>
      <div v-for="sc in state.run.scenarios" :key="sc.scenario_id" class="pb-group">
        <div class="pb-group-head">
          <span class="pb-group-title">{{ title(sc) }}</span>
          <span class="g-tag g-tag--outline">{{ ui.lifetime }} {{ sc.measure_lifetime_years }} {{ ui.yr }}</span>
        </div>
        <div
          v-for="s in SERIES"
          :key="s.key"
          class="pb-row"
          :class="{ 'is-active': activeTip?.id === `${sc.scenario_id}:${s.key}` }"
          :style="{ '--c': s.color }"
          tabindex="0"
          @pointerenter="showTip(sc, s.key)"
          @focus="showTip(sc, s.key)"
          @blur="activeTip = null"
        >
          <span class="pb-label">{{ seriesLabels[s.key] }}</span>
          <div class="pb-track">
            <span class="pb-life" :style="{ left: `${pct(sc.measure_lifetime_years)}%` }" />
            <span
              class="pb-range"
              :class="{ 'is-open': bar(sc[s.key], sc.measure_lifetime_years).open, 'is-unrecovered': bar(sc[s.key], sc.measure_lifetime_years).unrecovered }"
              :style="{
                left: `${bar(sc[s.key], sc.measure_lifetime_years).left}%`,
                width: `${bar(sc[s.key], sc.measure_lifetime_years).width}%`,
              }"
              :title="localized(sc[s.key].basis, sc[s.key].basis_uk)"
            />
            <span
              v-if="bar(sc[s.key], sc.measure_lifetime_years).mid !== null"
              class="pb-mid"
              :style="{ left: `${bar(sc[s.key], sc.measure_lifetime_years).mid}%` }"
            />
          </div>
          <span class="pb-val" :class="{ 'is-warn': sc[s.key].exceeds_lifetime }">
            <template v-if="sc[s.key].mid_years !== null">{{ fmt(sc[s.key].mid_years, 1) }} {{ ui.yr }}</template>
            <template v-else>{{ ui.notRecovered }}</template>
          </span>
        </div>
      </div>

      <div class="pb-axis">
        <span class="pb-label" />
        <div class="pb-axis-track">
          <span v-for="tick in ticks" :key="tick" :style="{ left: `${pct(tick)}%` }">{{ tick }}</span>
        </div>
        <span class="pb-val" />
      </div>
    </div>

    <footer class="g-sheet-foot pb-foot">{{ caption }}</footer>
  </section>
</template>

<style scoped>
.pb > .g-sheet-head > div:first-child {
  flex: 1 1 380px;
  min-width: 0;
}

.pb-grant {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 5px;
  margin-left: auto;
}

.pb-top {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 8px 14px;
  min-height: 28px;
}

.pb-tip {
  display: flex;
  align-items: baseline;
  gap: 10px;
  padding: 5px 10px;
}

.pb-row {
  border-radius: 7px;
  padding: 2px 4px;
  margin: 0 -4px;
  transition: background 0.14s var(--g-ease);
}

.pb-row.is-active,
.pb-row:hover {
  background: var(--g-hover);
}

.pb-legend {
  display: flex;
  flex-wrap: wrap;
  gap: 4px 14px;
  margin: 0;
  padding: 0;
  list-style: none;
  font-size: 12px;
  color: var(--g-ink-2);
}

.pb-legend li {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.pb-sw {
  width: 14px;
  height: 8px;
  border-radius: 3px;
  background: var(--c);
}

.pb-sw--life {
  width: 0;
  height: 12px;
  border-left: 2px dashed var(--g-ink-3);
  border-radius: 0;
  background: none;
}

.pb-body {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.pb-group {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.pb-group-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 6px 10px;
  margin-bottom: 2px;
}

.pb-group-title {
  min-width: 0;
  font-size: 13px;
  font-weight: 640;
  color: var(--g-ink);
}

.pb-row,
.pb-axis {
  display: grid;
  grid-template-columns: 150px minmax(0, 1fr) 120px;
  align-items: center;
  gap: 12px;
}

.pb-label {
  font-size: 12px;
  color: var(--g-ink-3);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.pb-track {
  position: relative;
  height: 18px;
  border-radius: 5px;
  background-color: var(--g-inset);
  background-image: linear-gradient(to right, var(--g-line) 1px, transparent 1px);
  background-size: calc(100% / var(--ticks)) 100%;
}

.pb-range {
  position: absolute;
  top: 4px;
  bottom: 4px;
  border-radius: 99px;
  background: color-mix(in srgb, var(--c) 30%, transparent);
  box-shadow: inset 0 0 0 1.5px var(--c);
  transition:
    left 0.5s var(--g-ease),
    width 0.5s var(--g-ease);
}

.pb-range.is-open {
  border-radius: 99px 0 0 99px;
  background: repeating-linear-gradient(-45deg, color-mix(in srgb, var(--c) 30%, transparent) 0 4px, transparent 4px 7px);
}

.pb-range.is-open::after {
  content: "";
  position: absolute;
  top: 50%;
  right: -7px;
  border: 5px solid transparent;
  border-left: 6px solid var(--c);
  transform: translateY(-50%);
}

.pb-range.is-unrecovered {
  --c: var(--g-danger);
}

.pb-mid {
  position: absolute;
  top: 50%;
  width: 12px;
  height: 12px;
  margin-left: -6px;
  border-radius: 50%;
  background: var(--c);
  box-shadow:
    0 0 0 2.5px var(--g-sheet),
    0 2px 6px rgba(0, 0, 0, 0.25);
  transform: translateY(-50%);
  transition: left 0.5s var(--g-ease);
}

.pb-life {
  position: absolute;
  top: -4px;
  bottom: -4px;
  border-left: 2px dashed var(--g-ink-3);
  z-index: 1;
}

.pb-val {
  font-size: 12.5px;
  font-weight: 650;
  color: var(--g-ink);
  font-variant-numeric: tabular-nums;
  text-align: right;
}

.pb-val.is-warn {
  color: var(--g-danger);
}

.pb-axis {
  margin-top: -6px;
}

.pb-axis-track {
  position: relative;
  height: 14px;
  font-size: 10.5px;
  color: var(--g-ink-3);
  font-variant-numeric: tabular-nums;
}

.pb-axis-track span {
  position: absolute;
  transform: translateX(-50%);
}

.pb-foot {
  font-size: 12px;
  line-height: 1.5;
  color: var(--g-ink-3);
}

@media (max-width: 760px) {
  .pb-grant {
    align-items: flex-start;
    margin-left: 0;
  }

  .pb-row,
  .pb-axis {
    grid-template-columns: minmax(0, 1fr) auto;
    gap: 4px 10px;
  }

  .pb-row .pb-label {
    grid-column: 1;
  }

  .pb-row .pb-val {
    grid-column: 2;
    grid-row: 1;
  }

  .pb-row .pb-track {
    grid-column: 1 / -1;
  }

  .pb-axis .pb-label,
  .pb-axis .pb-val {
    display: none;
  }

  .pb-axis-track {
    grid-column: 1 / -1;
  }
}
</style>
