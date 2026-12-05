<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { GIcon } from "@genai-cities/genie-ui";
import { computed, ref, watch } from "vue";
import { fmt, scenarioTitle, state, t, ui } from "../store.ts";
import type { HeatBalance, ScenarioItem } from "../types.ts";

type Part = { key: string; label: string; perM2: number; kwh: number; color: string };

const METHOD_UK: Record<string, string> = {
  "DBN V.2.6-31:2021 Zone I transmission heat balance (HDD=3650 K*days)":
    "ДБН В.2.6-31:2021, зона I: баланс тепловтрат через огородження (ГСОП = 3650 К·діб)",
  "DBN V.2.6-31:2021 Zone I window heat balance + 16% ITP weather-compensation share":
    "ДБН В.2.6-31:2021, зона I: баланс тепла через вікна + 16% частки погодозалежного регулювання ІТП",
  "DBN V.2.6-31:2021 Zone I roof + window heat balance (ITP omitted)":
    "ДБН В.2.6-31:2021, зона I: баланс тепла через покрівлю та вікна (без ІТП)",
  "DBN V.2.6-31:2021 Zone I simplified degree-day envelope transmission delta (HDD=3650 K*days)":
    "ДБН В.2.6-31:2021, зона I: спрощена різниця тепловтрат огородження за градусо-добами (ГСОП = 3650 К·діб)",
  "DBN V.2.6-31:2021 Zone I roof heat balance + optional ITP control":
    "ДБН В.2.6-31:2021, зона I: баланс тепла через покрівлю + необов'язкове регулювання ІТП",
};

function methodText(hb: HeatBalance): string {
  const uk = state.locale === "uk";
  const text = uk ? (METHOD_UK[hb.method] ?? hb.method) : hb.method;
  if (!hb.hdd_k_days || hb.method.includes("HDD")) return text;
  return `${text} · ${uk ? "ГСОП" : "HDD"} ${fmt(hb.hdd_k_days)} ${uk ? "К·діб" : "K·d"}`;
}

function geometryText(basis: string): string {
  return basis.startsWith("BUILT_SYNTHETIC") ? ui.value.geometrySynthetic : basis;
}

const candidates = computed(() =>
  (state.run?.scenarios ?? []).filter((s): s is ScenarioItem & { heat_balance_breakdown: HeatBalance } => Boolean(s.heat_balance_breakdown)),
);

const selectedId = ref<string | null>(null);
const hoveredKey = ref<string | null>(null);

function deepest(list: typeof candidates.value): string | null {
  let best: string | null = null;
  let bestDrop = -Infinity;
  for (const s of list) {
    const hb = s.heat_balance_breakdown;
    const drop = hb.specific_heat_before_kwh_m2 - hb.specific_heat_after_kwh_m2;
    if (drop > bestDrop) {
      bestDrop = drop;
      best = s.scenario_id;
    }
  }
  return best;
}

watch(
  () => state.run?.run_id,
  () => {
    if (!candidates.value.some((s) => s.scenario_id === selectedId.value)) selectedId.value = deepest(candidates.value);
  },
  { immediate: true },
);

const scenario = computed(() => candidates.value.find((s) => s.scenario_id === selectedId.value) ?? null);
const hb = computed(() => scenario.value?.heat_balance_breakdown ?? null);

const reductionPct = computed(() => {
  if (!hb.value || hb.value.specific_heat_before_kwh_m2 <= 0) return 0;
  return ((hb.value.specific_heat_after_kwh_m2 - hb.value.specific_heat_before_kwh_m2) / hb.value.specific_heat_before_kwh_m2) * 100;
});

const parts = computed<Part[]>(() => {
  const h = hb.value;
  if (!h) return [];
  const s = t.value.scenarios;
  const raw = [
    { key: "wall", label: s.heatBalanceWall, kwh: h.wall_delta_kwh ?? 0, color: "var(--g-accent)" },
    {
      key: "roof",
      label: s.heatBalanceRoof,
      kwh: h.roof_delta_kwh ?? 0,
      color: "color-mix(in srgb, var(--g-accent) 66%, var(--g-sheet))",
    },
    {
      key: "windows",
      label: s.heatBalanceWindows,
      kwh: h.windows_delta_kwh ?? 0,
      color: "color-mix(in srgb, var(--g-accent) 38%, var(--g-sheet))",
    },
    { key: "itp", label: s.heatBalanceItp, kwh: h.itp_delta_kwh ?? 0, color: "var(--g-accent-2)" },
  ].filter((p) => p.kwh > 0);
  const sum = raw.reduce((acc, p) => acc + p.kwh, 0);
  const drop = h.specific_heat_before_kwh_m2 - h.specific_heat_after_kwh_m2;
  return raw.map((p) => ({ ...p, perM2: sum > 0 ? (p.kwh / sum) * drop : 0 }));
});

const hoveredPart = computed(() => parts.value.find((p) => p.key === hoveredKey.value) ?? null);

const scale = computed(() => hb.value?.specific_heat_before_kwh_m2 || 1);

const rRows = computed(() => {
  const h = hb.value;
  if (!h?.r_before || !h.r_target) return [];
  const s = t.value.scenarios;
  const labels: Record<string, string> = { wall: s.heatBalanceWall, roof: s.heatBalanceRoof, window: ui.value.window };
  const max = Math.max(...Object.values(h.r_target), ...Object.values(h.r_before));
  return Object.keys(h.r_target).map((key) => ({
    key,
    label: labels[key] ?? key,
    before: h.r_before?.[key] ?? 0,
    target: h.r_target?.[key] ?? 0,
    max,
  }));
});

function shortTitle(s: ScenarioItem): string {
  return scenarioTitle(s).split(" (")[0] ?? scenarioTitle(s);
}
</script>

<template>
  <section v-if="hb && scenario" class="g-sheet hr">
    <header class="g-sheet-head">
      <div>
        <h2 class="g-sheet-title">{{ ui.heatTitle }}</h2>
        <p class="g-sheet-sub">{{ ui.heatDesc }}</p>
      </div>
      <div v-if="candidates.length > 1" class="hr-pick" role="tablist">
        <button
          v-for="s in candidates"
          :key="s.scenario_id"
          type="button"
          role="tab"
          class="g-chip"
          :aria-pressed="s.scenario_id === selectedId"
          :aria-selected="s.scenario_id === selectedId"
          @click="selectedId = s.scenario_id"
        >
          <span>{{ shortTitle(s) }}</span>
        </button>
      </div>
    </header>

    <div class="g-sheet-body hr-body" @pointerleave="hoveredKey = null">
      <div class="hr-hero" aria-live="polite">
        <template v-if="hoveredPart">
          <div class="hr-num hr-num--after">
            <span class="hr-num-label">{{ hoveredPart.label }}</span>
            <span class="hr-num-val">−{{ fmt(hoveredPart.perM2, 1) }}</span>
          </div>
          <span class="hr-unit">kWh/m²·{{ ui.yr }}</span>
          <span class="hr-delta">▼ {{ fmt(hoveredPart.kwh) }} kWh/{{ ui.yr }}</span>
        </template>
        <template v-else>
          <div class="hr-num">
            <span class="hr-num-label">{{ ui.before }}</span>
            <span class="hr-num-val">{{ fmt(hb.specific_heat_before_kwh_m2, 1) }}</span>
          </div>
          <GIcon name="arrow-right" :size="20" class="hr-arrow" />
          <div class="hr-num hr-num--after">
            <span class="hr-num-label">{{ ui.after }}</span>
            <span class="hr-num-val">{{ fmt(hb.specific_heat_after_kwh_m2, 1) }}</span>
          </div>
          <span class="hr-unit">kWh/m²·{{ ui.yr }}</span>
          <span class="hr-delta">{{ reductionPct < 0 ? "▼" : "▲" }} {{ fmt(Math.abs(reductionPct), 1) }}%</span>
        </template>
      </div>

      <div class="hr-bar" role="img" :aria-label="`${fmt(hb.specific_heat_before_kwh_m2, 1)} → ${fmt(hb.specific_heat_after_kwh_m2, 1)} kWh/m²`">
        <span
          class="hr-seg hr-seg--remain"
          :class="{ 'is-dim': hoveredKey !== null }"
          :style="{ width: `${(hb.specific_heat_after_kwh_m2 / scale) * 100}%` }"
        >
          <span class="hr-seg-label">{{ ui.remaining }}</span>
        </span>
        <span
          v-for="p in parts"
          :key="p.key"
          class="hr-seg"
          :class="{ 'is-lit': hoveredKey === p.key, 'is-dim': hoveredKey !== null && hoveredKey !== p.key }"
          :style="{ width: `${(p.perM2 / scale) * 100}%`, '--seg': p.color }"
          :title="`${p.label}: −${fmt(p.perM2, 1)} kWh/m² · ${fmt(p.kwh)} kWh`"
          @pointerenter="hoveredKey = p.key"
        />
      </div>
      <div class="hr-axis">
        <span>0</span>
        <span>{{ fmt(hb.specific_heat_after_kwh_m2, 1) }}</span>
        <span>{{ fmt(hb.specific_heat_before_kwh_m2, 1) }}</span>
      </div>

      <ul class="hr-legend">
        <li
          v-for="p in parts"
          :key="p.key"
          :class="{ 'is-lit': hoveredKey === p.key, 'is-dim': hoveredKey !== null && hoveredKey !== p.key }"
          :style="{ '--seg': p.color }"
          tabindex="0"
          @pointerenter="hoveredKey = p.key"
          @focus="hoveredKey = p.key"
          @blur="hoveredKey = null"
        >
          <span class="hr-sw" />
          <span class="hr-leg-label">{{ p.label }}</span>
          <span class="hr-leg-val">−{{ fmt(p.perM2, 1) }}<small> kWh/m²</small></span>
          <span class="hr-leg-sub">{{ fmt(p.kwh) }} kWh/{{ ui.yr }}</span>
        </li>
      </ul>

      <div v-if="rRows.length" class="hr-r">
        <div class="g-eyebrow">{{ ui.rValues }}</div>
        <div v-for="r in rRows" :key="r.key" class="hr-r-row">
          <span class="hr-r-label">{{ r.label }}</span>
          <span class="hr-r-track">
            <span class="hr-r-target" :style="{ width: `${(r.target / r.max) * 100}%` }" />
            <span class="hr-r-before" :style="{ width: `${(r.before / r.max) * 100}%` }" />
          </span>
          <span class="hr-r-val g-num">{{ fmt(r.before, 2) }} → <strong>{{ fmt(r.target, 1) }}</strong></span>
        </div>
      </div>

      <p class="hr-meta g-mono">
        {{ methodText(hb) }}
        <template v-if="hb.geometry_basis"><br />{{ geometryText(hb.geometry_basis) }}</template>
      </p>
    </div>
  </section>
</template>

<style scoped>
.hr-pick {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}

.hr-pick .g-chip {
  height: 26px;
  font-size: 12px;
}

.hr-body {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.hr-hero {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  gap: 8px 14px;
}

.hr-num {
  display: flex;
  flex-direction: column;
}

.hr-num-label {
  font-size: 11px;
  font-weight: 650;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  color: var(--g-ink-3);
}

.hr-num-val {
  font-family: var(--g-font-display);
  font-size: 34px;
  font-weight: 640;
  line-height: 1.05;
  letter-spacing: -0.035em;
  color: var(--g-ink-3);
  font-variant-numeric: tabular-nums;
}

.hr-num--after .hr-num-val {
  color: var(--g-ink);
}

.hr-arrow {
  margin-bottom: 9px;
  color: var(--g-ink-4);
}

.hr-unit {
  margin-bottom: 7px;
  font-size: 13px;
  color: var(--g-ink-3);
}

.hr-delta {
  margin: 0 0 4px auto;
  padding: 5px 11px;
  border-radius: 999px;
  background: var(--g-ok-soft);
  color: var(--g-ok);
  box-shadow: inset 0 0 0 1px var(--g-ok-line);
  font-size: 16px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
}

.hr-bar {
  display: flex;
  height: 34px;
  border-radius: 9px;
  overflow: hidden;
  background: var(--g-inset-2);
  box-shadow: inset 0 0 0 1px var(--g-line);
}

.hr-seg {
  position: relative;
  min-width: 2px;
  height: 100%;
  background: repeating-linear-gradient(-45deg, var(--seg) 0 5px, color-mix(in srgb, var(--seg) 68%, var(--g-sheet)) 5px 8px);
  transition: width 0.35s var(--g-ease), opacity 0.14s var(--g-ease);
}

.hr-seg.is-dim {
  opacity: 0.36;
}

.hr-seg + .hr-seg {
  box-shadow: inset 1.5px 0 0 var(--g-sheet);
}

.hr-seg--remain {
  display: flex;
  align-items: center;
  background: var(--g-bar-remain);
}

.hr-seg-label {
  padding: 0 11px;
  font-size: 11.5px;
  font-weight: 620;
  color: var(--g-bar-remain-ink);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.hr-axis {
  display: flex;
  justify-content: space-between;
  margin-top: -8px;
  font-size: 11px;
  color: var(--g-ink-3);
  font-variant-numeric: tabular-nums;
}

.hr-axis span:nth-child(2) {
  display: none;
}

.hr-legend {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 8px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.hr-legend li {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr);
  gap: 1px 8px;
  padding: 9px 10px;
  border-radius: 10px;
  background: var(--g-inset);
  box-shadow: inset 0 0 0 1px var(--g-line);
  cursor: pointer;
  transition: opacity 0.14s var(--g-ease), box-shadow 0.14s var(--g-ease), background 0.14s var(--g-ease);
}

.hr-legend li.is-lit {
  background: color-mix(in srgb, var(--seg) 10%, var(--g-sheet));
  box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--seg) 35%, transparent);
}

.hr-legend li.is-dim {
  opacity: 0.48;
}

.hr-sw {
  grid-row: span 3;
  width: 4px;
  border-radius: 3px;
  background: var(--seg);
}

.hr-leg-label {
  font-size: 12px;
  font-weight: 600;
  color: var(--g-ink-2);
}

.hr-leg-val {
  font-size: 16px;
  font-weight: 680;
  color: var(--g-ink);
  font-variant-numeric: tabular-nums;
}

.hr-leg-val small {
  font-size: 11px;
  font-weight: 560;
  color: var(--g-ink-3);
}

.hr-leg-sub {
  font-size: 11px;
  color: var(--g-ink-3);
  font-variant-numeric: tabular-nums;
}

.hr-r {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding-top: 12px;
  border-top: 1px dashed var(--g-line-2);
}

.hr-r-row {
  display: grid;
  grid-template-columns: 92px minmax(0, 1fr) auto;
  align-items: center;
  gap: 12px;
  font-size: 12.5px;
}

.hr-r-label {
  color: var(--g-ink-2);
}

.hr-r-track {
  position: relative;
  height: 8px;
  border-radius: 99px;
  background: var(--g-inset-2);
}

.hr-r-target,
.hr-r-before {
  position: absolute;
  inset: 0 auto 0 0;
  border-radius: inherit;
}

.hr-r-target {
  background: color-mix(in srgb, var(--g-accent-2) 28%, transparent);
  box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--g-accent-2) 50%, transparent);
}

.hr-r-before {
  background: var(--g-ink-4);
}

.hr-r-val {
  color: var(--g-ink-3);
  white-space: nowrap;
}

.hr-r-val strong {
  color: var(--g-accent-2);
}

.hr-meta {
  font-size: 11px;
  line-height: 1.55;
  color: var(--g-ink-3);
}

@media (max-width: 640px) {
  .hr-legend {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .hr-num-val {
    font-size: 28px;
  }

  .hr-delta {
    margin-left: 0;
  }

  .hr-r-row {
    grid-template-columns: 70px minmax(0, 1fr) auto;
  }
}
</style>
