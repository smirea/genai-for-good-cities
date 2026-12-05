<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { GIcon } from "@genai-cities/genie-ui";
import { computed } from "vue";
import { currency, fmt, fmtCompact, localized, measureName, programmeName, scenarioTitle, state, t, ui } from "../store.ts";
import type { PaybackRange, RangeTriple, ScenarioItem } from "../types.ts";
import AutonomyGauge from "./AutonomyGauge.vue";

const props = defineProps<{ scenario: ScenarioItem; index: number; focal?: string | null }>();

const s = computed(() => props.scenario);

const outageHours = computed(() => {
  const v = state.profile?.fields.outage_hours_per_day?.value;
  return typeof v === "number" && v > 0 ? v : null;
});

const capexMax = computed(() => Math.max(1, s.value.capex_uah.high));

function span(r: RangeTriple, max: number) {
  return {
    left: `${(r.low / max) * 100}%`,
    width: `${Math.max(1, ((r.high - r.low) / max) * 100)}%`,
    mid: `${(r.mid / max) * 100}%`,
  };
}

const bands = computed(() => {
  const sc = s.value;
  const rows: Array<{ key: string; label: string; range: RangeTriple; unit: string; digits: number; extra?: string }> = [
    {
      key: "kwh",
      label: t.value.scenarios.annualSavings,
      range: sc.annual_energy_savings_kwh,
      unit: ui.value.units.kwh,
      digits: 0,
      extra: sc.annual_heating_savings_gcal.mid > 0 ? `${fmt(sc.annual_heating_savings_gcal.mid, 1)} ${ui.value.units.gcal}` : undefined,
    },
    { key: "co2", label: t.value.scenarios.co2Cut, range: sc.annual_co2_reduction_tonnes, unit: ui.value.units.t, digits: 1 },
  ];
  if (sc.annual_owner_savings_uah) rows.push({ key: "own", label: ui.value.ownerSavings, range: sc.annual_owner_savings_uah, unit: currency(), digits: 0 });
  if (sc.annual_municipal_savings_uah && sc.annual_municipal_savings_uah.mid > 0) {
    rows.push({ key: "muni", label: ui.value.muniSavings, range: sc.annual_municipal_savings_uah, unit: currency(), digits: 0 });
  }
  return rows;
});

function bandValue(v: number, digits: number, unit: string): string {
  return unit === currency() || v >= 1e4 ? fmtCompact(v) : fmt(v, digits);
}

const paybacks = computed<Array<{ label: string; r: PaybackRange }>>(() => [
  { label: t.value.scenarios.ownerPaybackGross, r: s.value.owner_payback_years },
  { label: t.value.scenarios.ownerPaybackGrant, r: s.value.owner_payback_after_grant_years },
  { label: t.value.scenarios.municipalPayback, r: s.value.municipal_fiscal_payback_years },
]);

function years(v: number | null): string {
  return v === null ? "∞" : `${fmt(v, 1)} ${ui.value.yr}`;
}

function paybackMid(r: PaybackRange): string {
  return r.mid_years === null ? `> ${s.value.measure_lifetime_years} ${ui.value.yr}` : years(r.mid_years);
}

const note = computed(() =>
  state.locale === "uk" && s.value.legal_form_eligibility_note_uk ? s.value.legal_form_eligibility_note_uk : s.value.legal_form_eligibility_note,
);

const letter = computed(() => String.fromCharCode(65 + props.index));
</script>

<template>
  <article class="g-sheet sc" :class="{ 'is-focal': focal }">
    <div v-if="focal" class="sc-focal"><GIcon name="target" :size="12" />{{ focal }}</div>
    <header class="sc-head">
      <span class="sc-letter">{{ letter }}</span>
      <div class="sc-title-wrap">
        <h3 class="sc-title">{{ scenarioTitle(s) }}</h3>
        <div class="sc-tags">
          <span class="g-tag g-tag--outline"><GIcon name="clock" :size="11" />{{ ui.lifetime }} {{ s.measure_lifetime_years }} {{ ui.yr }}</span>
          <span class="g-tag g-tag--info"><GIcon name="percent" :size="11" />{{ Math.round(s.indicative_grant_share * 100) }}% {{ ui.grantApplied }}</span>
        </div>
      </div>
    </header>

    <div class="sc-measures">
      <span v-for="m in s.measures" :key="m" class="g-tag g-tag--wrap">{{ measureName(m) }}</span>
    </div>

    <section class="sc-sec">
      <div class="sc-capex-head">
        <span class="sc-label">{{ ui.capexTitle }}</span>
        <span class="sc-legend">{{ ui.bandLegend }}</span>
      </div>
      <div class="sc-capex">
        <div class="sc-capex-row">
          <span class="sc-capex-k">{{ ui.capexGross }}</span>
          <span class="sc-bar">
            <span class="sc-bar-range sc-bar-range--muted" :style="{ left: span(s.capex_uah, capexMax).left, width: span(s.capex_uah, capexMax).width }" />
            <span class="sc-bar-mid sc-bar-mid--muted" :style="{ left: span(s.capex_uah, capexMax).mid }" />
          </span>
          <span class="sc-capex-v">{{ fmtCompact(s.capex_uah.mid) }}</span>
        </div>
        <div class="sc-capex-row">
          <span class="sc-capex-k">{{ ui.capexNet }}</span>
          <span class="sc-bar">
            <span class="sc-bar-range" :style="{ left: span(s.net_capex_after_grant_uah, capexMax).left, width: span(s.net_capex_after_grant_uah, capexMax).width }" />
            <span class="sc-bar-mid" :style="{ left: span(s.net_capex_after_grant_uah, capexMax).mid }" />
          </span>
          <span class="sc-capex-v sc-capex-v--strong">{{ fmtCompact(s.net_capex_after_grant_uah.mid) }}</span>
        </div>
        <div class="sc-capex-foot g-num">
          {{ fmtCompact(s.net_capex_after_grant_uah.low) }} – {{ fmtCompact(s.net_capex_after_grant_uah.high) }} {{ currency() }}
        </div>
      </div>
    </section>

    <section class="sc-sec sc-bands">
      <div v-for="b in bands" :key="b.key" class="sc-band">
        <span class="sc-label">{{ b.label }}</span>
        <span class="sc-band-mid">{{ bandValue(b.range.mid, b.digits, b.unit) }}<small> {{ b.unit }}</small></span>
        <span class="sc-band-range g-num">{{ bandValue(b.range.low, b.digits, b.unit) }} – {{ bandValue(b.range.high, b.digits, b.unit) }}</span>
        <span v-if="b.extra" class="sc-band-extra">≈ {{ b.extra }}</span>
      </div>
    </section>

    <section v-if="s.outage_autonomy_hours" class="sc-sec">
      <div class="sc-label sc-label--block"><GIcon name="battery" :size="13" />{{ ui.autonomyTitle }}</div>
      <AutonomyGauge :range="s.outage_autonomy_hours" :outage-hours="outageHours" />
    </section>

    <section class="sc-sec">
      <dl class="sc-pay">
        <div v-for="p in paybacks" :key="p.label" class="sc-pay-row">
          <dt>{{ p.label }}</dt>
          <dd :class="{ 'is-warn': p.r.exceeds_lifetime }">
            <span class="sc-pay-mid">{{ paybackMid(p.r) }}</span>
            <span class="sc-pay-rng">{{ years(p.r.low_years) }} – {{ years(p.r.high_years) }}</span>
            <span v-if="p.r.exceeds_lifetime" class="sc-pay-warn"><GIcon name="alert" :size="10" />{{ ui.notRecovered }}</span>
          </dd>
        </div>
      </dl>
      <p class="sc-basis">{{ localized(s.municipal_fiscal_payback_years.basis, s.municipal_fiscal_payback_years.basis_uk) }}</p>
    </section>

    <section class="sc-sec">
      <div class="sc-label sc-label--block">{{ ui.financing }}</div>
      <div class="sc-fin">
        <span v-for="f in s.eligible_financing" :key="f" class="g-tag g-tag--ok g-tag--wrap"><GIcon name="coins" :size="11" />{{ programmeName(f) }}</span>
      </div>
      <p class="sc-note">{{ note }}</p>
      <details v-if="s.source_refs?.length" class="sc-refs">
        <summary>{{ ui.sources }} · {{ s.source_refs.length }}</summary>
        <ul>
          <li v-for="r in s.source_refs" :key="r">{{ r }}</li>
        </ul>
      </details>
    </section>
  </article>
</template>

<style scoped>
.sc {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.sc.is-focal {
  box-shadow:
    inset 0 0 0 1.5px var(--g-accent),
    var(--g-shadow-sm);
}

.sc-focal {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 7px 18px;
  border-radius: var(--g-r) var(--g-r) 0 0;
  background: var(--g-accent);
  color: var(--g-on-accent, #fff);
  font-size: 11.5px;
  font-weight: 680;
  letter-spacing: 0.04em;
  text-transform: uppercase;
}

.sc-head {
  display: flex;
  gap: 12px;
  padding: 16px 18px 10px;
}

.sc-letter {
  display: grid;
  place-items: center;
  flex: none;
  width: 30px;
  height: 30px;
  border-radius: 9px;
  background: var(--g-night);
  color: #f8fafc;
  font-family: var(--g-font-display);
  font-size: 14px;
  font-weight: 700;
  box-shadow:
    inset 0 0 0 1px var(--g-line-2),
    inset 0 -2px 0 var(--g-accent);
}

.sc-title-wrap {
  display: flex;
  flex-direction: column;
  gap: 7px;
  min-width: 0;
}

.sc-title {
  font-size: 14px;
  font-weight: 650;
  line-height: 1.35;
  letter-spacing: -0.01em;
  color: var(--g-ink);
}

.sc-tags,
.sc-measures,
.sc-fin {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}

.sc-measures {
  padding: 0 18px 14px;
}

.sc-sec {
  padding: 13px 18px;
  border-top: 1px solid var(--g-line);
}

.sc-label {
  font-size: 11px;
  font-weight: 650;
  letter-spacing: 0.05em;
  text-transform: uppercase;
  color: var(--g-ink-3);
}

.sc-label--block {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-bottom: 8px;
}

.sc-capex-head {
  display: flex;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 8px;
}

.sc-legend {
  font-size: 10.5px;
  color: var(--g-ink-4);
}

.sc-capex {
  display: flex;
  flex-direction: column;
  gap: 7px;
}

.sc-capex-row {
  display: grid;
  grid-template-columns: 74px minmax(0, 1fr) 62px;
  align-items: center;
  gap: 10px;
}

.sc-capex-k {
  font-size: 12px;
  color: var(--g-ink-3);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.sc-bar {
  position: relative;
  height: 10px;
  border-radius: 99px;
  background: var(--g-inset-2);
}

.sc-bar-range {
  position: absolute;
  top: 0;
  bottom: 0;
  border-radius: inherit;
  background: color-mix(in srgb, var(--g-accent) 38%, transparent);
  box-shadow: inset 0 0 0 1px var(--g-accent);
  transition: all 0.5s var(--g-ease);
}

.sc-bar-range--muted {
  background: color-mix(in srgb, var(--g-ink-3) 18%, transparent);
  box-shadow: inset 0 0 0 1px var(--g-line-3);
}

.sc-bar-mid {
  position: absolute;
  top: -3px;
  bottom: -3px;
  width: 3px;
  margin-left: -1.5px;
  border-radius: 2px;
  background: var(--g-accent);
  transition: left 0.5s var(--g-ease);
}

.sc-bar-mid--muted {
  background: var(--g-ink-3);
}

.sc-capex-v {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--g-ink-3);
  text-align: right;
  font-variant-numeric: tabular-nums;
}

.sc-capex-v--strong {
  font-size: 14px;
  font-weight: 700;
  color: var(--g-ink);
}

.sc-capex-foot {
  font-size: 11px;
  text-align: right;
  color: var(--g-ink-3);
}

.sc-bands {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px 16px;
}

.sc-bands .sc-label {
  font-size: 12px;
  font-weight: 560;
  letter-spacing: 0;
  text-transform: none;
}

.sc-band {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.sc-band-mid {
  font-family: var(--g-font-display);
  font-size: 19px;
  font-weight: 660;
  letter-spacing: -0.02em;
  color: var(--g-ink);
  font-variant-numeric: tabular-nums;
}

.sc-band-mid small {
  margin-left: 3px;
  font-family: var(--g-font);
  font-size: 11.5px;
  font-weight: 560;
  color: var(--g-ink-3);
}

.sc-band-range,
.sc-band-extra {
  font-size: 11.5px;
  color: var(--g-ink-3);
}

.sc-pay {
  display: flex;
  flex-direction: column;
  gap: 7px;
  margin: 0;
}

.sc-pay-row {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 10px;
}

.sc-pay-row dt {
  font-size: 12.5px;
  color: var(--g-ink-2);
}

.sc-pay-row dd {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  margin: 0;
  text-align: right;
}

.sc-pay-mid {
  font-size: 14px;
  font-weight: 700;
  color: var(--g-ink);
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}

.sc-pay-rng {
  font-size: 11px;
  color: var(--g-ink-3);
}

.sc-pay-row dd {
  max-width: 52%;
}

.sc-pay-row dd.is-warn .sc-pay-mid {
  color: var(--g-danger);
}

.sc-pay-warn {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  font-size: 10.5px;
  font-weight: 600;
  line-height: 1.3;
  color: var(--g-danger);
}

.sc-basis,
.sc-note {
  margin-top: 9px;
  font-size: 12px;
  line-height: 1.5;
  color: var(--g-ink-3);
}

.sc-note {
  color: var(--g-ink-2);
}

.sc-refs {
  margin-top: 8px;
  font-size: 12px;
  color: var(--g-ink-3);
}

.sc-refs summary {
  cursor: pointer;
  font-weight: 600;
  color: var(--g-accent-ink);
}

.sc-refs ul {
  margin: 6px 0 0;
  padding-left: 16px;
  line-height: 1.5;
}
</style>
