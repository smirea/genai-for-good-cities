<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { EmptyState, GIcon } from "@genai-cities/genie-ui";
import { computed } from "vue";
import HeatReduction from "../components/HeatReduction.vue";
import PaybackChart from "../components/PaybackChart.vue";
import PersonaStrip from "../components/PersonaStrip.vue";
import ScenarioCard from "../components/ScenarioCard.vue";
import StaleBanner from "../components/StaleBanner.vue";
import { downloadReport, fmt, localized, localizedList, runScenarios, scenarioTitle, state, t, ui } from "../store.ts";
import type { ReportFormat, ScenarioItem } from "../types.ts";
import { fill } from "../ui-copy.ts";

type PaybackKey = "owner_payback_after_grant_years" | "municipal_fiscal_payback_years";

const run = computed(() => state.run);
const track = computed(() => run.value?.track ?? state.profile?.track ?? "residential_hoa");
const isSme = computed(() => track.value === "sme_premises");

const outageHours = computed(() => {
  const v = state.profile?.fields.outage_hours_per_day?.value;
  return typeof v === "number" && v > 0 ? v : null;
});

function fastest(scenarios: ScenarioItem[], key: PaybackKey): ScenarioItem | null {
  let best: ScenarioItem | null = null;
  for (const s of scenarios) {
    const v = s[key].mid_years;
    if (v === null) continue;
    if (!best || v < (best[key].mid_years ?? Infinity)) best = s;
  }
  return best;
}

const hero = computed(() => {
  const r = run.value;
  if (!r?.scenarios.length) return null;
  if (isSme.value) {
    const withAutonomy = r.scenarios.filter((s) => s.outage_autonomy_hours);
    const best = withAutonomy.reduce<ScenarioItem | null>(
      (acc, s) => (!acc || s.outage_autonomy_hours!.mid > acc.outage_autonomy_hours!.mid ? s : acc),
      null,
    );
    if (best) {
      const mid = best.outage_autonomy_hours!.mid;
      const hours = outageHours.value;
      return {
        id: best.scenario_id,
        label: ui.value.heroAutonomy,
        value: fmt(mid, 1),
        unit: ui.value.hoursShort,
        scenario: scenarioTitle(best),
        sub: hours ? fill(ui.value.heroAutonomySub, { pct: Math.min(100, Math.round((mid / hours) * 100)), hours: fmt(hours, 1) }) : ui.value.autonomyNoOutage,
      };
    }
  }
  const key: PaybackKey = track.value === "municipal_building" ? "municipal_fiscal_payback_years" : "owner_payback_after_grant_years";
  const best = fastest(r.scenarios, key);
  const label = key === "municipal_fiscal_payback_years" ? ui.value.heroMuni : ui.value.heroOwner;
  if (!best) return { id: null, label, value: "—", unit: "", scenario: "", sub: ui.value.heroNone };
  return {
    id: best.scenario_id,
    label,
    value: fmt(best[key].mid_years, 1),
    unit: ui.value.yr,
    scenario: scenarioTitle(best),
    sub:
      key === "municipal_fiscal_payback_years"
        ? ui.value.heroMuniSub
        : fill(ui.value.heroOwnerSub, { grant: Math.round(best.indicative_grant_share * 100) }),
  };
});

const stats = computed(() => {
  const r = run.value;
  if (!r?.scenarios.length) return [];
  const b = r.baseline_summary;
  const area = Math.max(1, b.floor_area_m2 || 1);
  const intensity = b.specific_heat_intensity_kwh_m2_yr ?? (b.annual_heating_kwh > 0 ? b.annual_heating_kwh / area : null);
  const owner = fastest(r.scenarios, "owner_payback_after_grant_years");
  const muni = fastest(r.scenarios, "municipal_fiscal_payback_years");
  const copy = ui.value;
  const out: Array<{ key: string; label: string; value: string; unit: string; sub: string; tone?: string }> = [];
  if (intensity && intensity > 0) {
    out.push({ key: "base", label: copy.kpiBaseline, value: fmt(intensity, 1), unit: copy.kwhPerM2, sub: `${copy.kpiBaselineSub} · ${fmt(b.floor_area_m2)} ${copy.units.m2}` });
  } else {
    out.push({ key: "base", label: copy.kpiDiesel, value: fmt(b.diesel_generator_litres_per_year), unit: copy.litresPerYear, sub: `${fmt(b.diesel_generator_kwh_per_year)} ${copy.kwhPerYear}` });
  }
  if (track.value !== "residential_hoa") {
    out.push({ key: "owner", label: copy.kpiOwner, value: owner ? fmt(owner.owner_payback_after_grant_years.mid_years, 1) : copy.resilienceOnly, unit: owner ? copy.yr : "", sub: isSme.value ? copy.kpiOwnerSubSme : copy.kpiOwnerSub, tone: "blue" });
  }
  if (track.value !== "municipal_building") {
    out.push({
      key: "muni",
      label: isSme.value ? copy.kpiSystem : copy.kpiMuni,
      value: muni ? fmt(muni.municipal_fiscal_payback_years.mid_years, 1) : "—",
      unit: muni ? copy.yr : "",
      sub: isSme.value ? copy.kpiSystemSub : copy.kpiMuniSub,
      tone: "green",
    });
  }
  out.push({ key: "co2", label: copy.kpiCo2, value: fmt(Math.max(...r.scenarios.map((s) => s.annual_co2_reduction_tonnes.mid)), 1), unit: copy.tPerYear, sub: copy.kpiCo2Sub });
  return out;
});

const exportFormats: Array<{ fmt: ReportFormat; icon: string }> = [
  { fmt: "pdf", icon: "download" },
  { fmt: "md", icon: "copy" },
  { fmt: "json", icon: "stack" },
];

function exportTitle(format: ReportFormat): string {
  const s = t.value.scenarios;
  return format === "pdf" ? s.downloadPdf : format === "md" ? s.downloadMd : s.downloadJson;
}
</script>

<template>
  <div class="g-stack">
    <div class="g-page-head">
      <div>
        <h1 class="g-page-title">{{ ui.scenariosTitle }}</h1>
        <p class="g-page-desc">{{ ui.scenariosDesc }}</p>
      </div>
      <span v-if="run" class="g-tag g-tag--mono g-tag--lg g-tag--wrap run-meta">
        {{ fill(ui.runMeta, { run: run.run_id, version: run.profile_version, catalogue: run.catalogue_version }) }}
      </span>
    </div>

    <template v-if="!run && !state.running">
      <section class="g-sheet">
        <EmptyState icon="chart" :title="ui.emptyTitle" :body="ui.emptyBody">
          <button type="button" class="g-btn g-btn--primary" @click="state.view = 'profile'">
            <GIcon name="building" :size="15" />{{ ui.goProfile }}
          </button>
          <button v-if="state.profile" type="button" class="g-btn g-btn--ghost" @click="runScenarios(true)">
            <GIcon name="bolt" :size="15" />{{ t.scenarios.runBtn }}
          </button>
        </EmptyState>
      </section>
      <PersonaStrip />
    </template>

    <template v-else-if="!run">
      <div class="g-sheet skel">
        <span class="g-skel" />
        <span class="g-skel g-skel--short" />
        <span class="g-skel" style="height: 120px" />
      </div>
    </template>

    <template v-else>
      <StaleBanner />

      <section class="g-sheet ctl">
        <label class="ctl-field">
          <span class="g-label">{{ ui.asOfShort }}</span>
          <input v-model="state.asOf" type="date" class="g-input g-input--sm" :aria-label="t.scenarios.asOfLabel" />
        </label>
        <button type="button" class="g-btn g-btn--dark ctl-run" :disabled="state.running || !state.profile" @click="runScenarios(true)">
          <span v-if="state.running" class="g-spin" /><GIcon v-else name="refresh" :size="15" />
          {{ state.running ? ui.running : ui.rerun }}
        </button>
        <div class="ctl-spacer" />
        <div class="ctl-export" role="group" :aria-label="ui.exportLabel">
          <span class="g-label ctl-export-label">{{ ui.exportLabel }}</span>
          <div class="ctl-export-btns">
            <button
              v-for="f in exportFormats"
              :key="f.fmt"
              type="button"
              class="g-btn g-btn--sm"
              :class="f.fmt === 'pdf' ? 'g-btn--primary' : 'g-btn--ghost'"
              :disabled="state.exporting !== null"
              :title="exportTitle(f.fmt)"
              @click="downloadReport(f.fmt)"
            >
              <span v-if="state.exporting === f.fmt" class="g-spin" /><GIcon v-else :name="f.icon" :size="14" />
              {{ f.fmt.toUpperCase() }}
            </button>
          </div>
        </div>
      </section>

      <div v-if="run.catalogue_staleness_notice || run.data_quality_warnings?.length" class="g-stack g-stack--sm">
        <div v-if="run.catalogue_staleness_notice" class="g-callout g-callout--warn">
          <span class="g-callout-icon"><GIcon name="calendar" :size="16" /></span>
          <div class="g-callout-body">
            <div class="g-callout-title">{{ ui.catalogueStale }}</div>
            {{ localized(run.catalogue_staleness_notice, run.catalogue_staleness_notice_uk) }}
          </div>
        </div>
        <div v-if="run.data_quality_warnings?.length" class="g-callout g-callout--warn" role="alert">
          <span class="g-callout-icon"><GIcon name="alert" :size="16" /></span>
          <div class="g-callout-body">
            <div class="g-callout-title">{{ t.scenarios.dataQualityHeading }}</div>
            <ul class="warn-list">
              <li v-for="w in localizedList(run.data_quality_warnings, run.data_quality_warnings_uk)" :key="w">{{ w }}</li>
            </ul>
          </div>
        </div>
      </div>

      <section v-if="hero" class="g-sheet kpi" :class="{ 'is-dim': state.running }">
        <div class="kpi-hero" :data-track="track">
          <span class="kpi-hero-label">{{ hero.label }}</span>
          <span class="kpi-hero-value">{{ hero.value }}<small v-if="hero.unit"> {{ hero.unit }}</small></span>
          <span v-if="hero.scenario" class="kpi-hero-scn">{{ hero.scenario }}</span>
          <span class="kpi-hero-sub">{{ hero.sub }}</span>
        </div>
        <div class="g-stat-grid kpi-stats">
          <div v-for="k in stats" :key="k.key" class="g-stat">
            <span class="g-stat-label">{{ k.label }}</span>
            <span class="g-stat-value" :class="k.tone ? `kpi-${k.tone}` : ''">{{ k.value }}<small v-if="k.unit" class="kpi-unit"> {{ k.unit }}</small></span>
            <span class="g-stat-sub">{{ k.sub }}</span>
          </div>
        </div>
      </section>

      <div class="viz" :class="{ 'is-dim': state.running }">
        <HeatReduction />
        <section class="g-sheet base">
          <header class="g-sheet-head">
            <div>
              <h2 class="g-sheet-title">{{ t.scenarios.baselineHeading }}</h2>
              <p class="g-sheet-sub g-mono">{{ run.catalogue_version }} · {{ run.as_of_date }}</p>
            </div>
          </header>
          <div class="g-sheet-body">
            <p class="base-basis">{{ localized(run.baseline_summary.baseline_basis, run.baseline_summary.baseline_basis_uk) }}</p>
            <dl class="g-kv">
              <dt>{{ t.profile.areaLabel }}</dt>
              <dd>{{ fmt(run.baseline_summary.floor_area_m2) }} {{ ui.units.m2 }}</dd>
              <template v-if="run.baseline_summary.annual_heating_mwh > 0">
                <dt>{{ ui.annualHeat }}</dt>
                <dd>{{ fmt(run.baseline_summary.annual_heating_gcal, 1) }} / {{ fmt(run.baseline_summary.annual_heating_mwh, 1) }}</dd>
              </template>
              <dt>{{ ui.normFactor }}</dt>
              <dd>{{ fmt(run.baseline_summary.heating_season_normalization_factor, 2) }}</dd>
              <template v-if="run.baseline_summary.diesel_generator_litres_per_year > 0">
                <dt>{{ ui.dieselAnnual }}</dt>
                <dd>
                  {{ fmt(run.baseline_summary.diesel_generator_litres_per_year) }} {{ ui.litresPerYear }} ·
                  {{ fmt(run.baseline_summary.diesel_generator_kwh_per_year) }} {{ ui.kwhPerYear }}
                </dd>
              </template>
            </dl>
            <div v-for="n in localizedList(run.scope_notices, run.scope_notices_uk)" :key="n" class="g-callout g-callout--warn base-scope">
              <span class="g-callout-icon"><GIcon name="shield-alert" :size="15" /></span>
              <div class="g-callout-body">{{ n }}</div>
            </div>
          </div>
        </section>
      </div>

      <PaybackChart :class="{ 'is-dim': state.running }" />

      <div class="cards" :class="{ 'is-dim': state.running }">
        <ScenarioCard
          v-for="(sc, i) in run.scenarios"
          :key="sc.scenario_id"
          :scenario="sc"
          :index="i"
          :focal="hero?.id === sc.scenario_id ? hero.label : null"
        />
      </div>

      <p class="disclaimer">
        <GIcon name="info" :size="13" />
        {{ state.locale === "uk" ? run.disclaimer_uk : run.disclaimer_en }}
      </p>
    </template>
  </div>
</template>

<style scoped>
.run-meta {
  max-width: 100%;
}

.skel {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: 18px;
}

.ctl {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  gap: 12px 18px;
  padding: 12px 16px;
}

.ctl-field {
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.ctl-field .g-input {
  width: 150px;
}

.ctl-spacer {
  flex: 1;
}

.ctl-export {
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.ctl-export-btns {
  display: flex;
  gap: 6px;
}

.g-stack--sm {
  gap: 8px;
}

.warn-list {
  margin: 4px 0 0;
  padding-left: 18px;
}

.kpi {
  display: grid;
  grid-template-columns: minmax(240px, 0.9fr) minmax(0, 2fr);
  overflow: hidden;
}

.kpi-hero {
  --hero: var(--g-accent);
  display: flex;
  flex-direction: column;
  justify-content: center;
  gap: 4px;
  padding: 18px 22px;
  background:
    radial-gradient(130% 120% at 0% 0%, color-mix(in srgb, var(--hero) 16%, transparent), transparent 70%),
    var(--g-inset);
  box-shadow: inset -1px 0 0 var(--g-line);
}

.kpi-hero[data-track="sme_premises"] {
  --hero: var(--g-series-teal);
}

.kpi-hero[data-track="municipal_building"] {
  --hero: var(--g-ok);
}

.kpi-hero-label {
  font-size: 11px;
  font-weight: 680;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: var(--hero);
}

.kpi-hero-value {
  font-family: var(--g-font-display);
  font-size: 44px;
  font-weight: 680;
  line-height: 1.05;
  letter-spacing: -0.04em;
  font-variant-numeric: tabular-nums;
  color: var(--g-ink);
}

.kpi-hero-value small {
  margin-left: 4px;
  font-size: 18px;
  font-weight: 600;
  letter-spacing: 0;
  color: var(--g-ink-3);
}

.kpi-hero-scn {
  font-size: 13px;
  font-weight: 620;
  line-height: 1.35;
  color: var(--g-ink);
}

.kpi-hero-sub {
  font-size: 12px;
  line-height: 1.4;
  color: var(--g-ink-3);
}

.kpi-stats {
  --stat-min: 150px;
  border-radius: 0;
}

.kpi-unit {
  margin-left: 3px;
  font-size: 12px;
  font-weight: 560;
  letter-spacing: 0;
  color: var(--g-ink-3);
}

.kpi-blue {
  color: var(--g-series-b);
}

.kpi-green {
  color: var(--g-ok);
}

.viz {
  display: grid;
  grid-template-columns: minmax(0, 1.55fr) minmax(0, 1fr);
  gap: 16px;
  align-items: start;
}

.base-basis {
  margin-bottom: 12px;
  font-size: 13px;
  line-height: 1.55;
  color: var(--g-ink-2);
}

.base-scope {
  margin-top: 12px;
  font-size: 12px;
}

.cards {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(296px, 1fr));
  gap: 16px;
  align-items: start;
}

.is-dim {
  opacity: 0.55;
  transition: opacity 0.2s;
  pointer-events: none;
}

.disclaimer {
  display: flex;
  gap: 8px;
  font-size: 12px;
  line-height: 1.5;
  color: var(--g-ink-3);
}

.disclaimer :deep(svg) {
  flex: none;
  margin-top: 2px;
}

@media (max-width: 1180px) {
  .viz {
    grid-template-columns: minmax(0, 1fr);
  }
}

@media (max-width: 900px) {
  .kpi {
    grid-template-columns: minmax(0, 1fr);
  }

  .kpi-hero {
    box-shadow: inset 0 -1px 0 var(--g-line);
  }
}

@media (max-width: 640px) {
  .ctl-export {
    width: 100%;
  }

  .ctl-export-btns .g-btn {
    flex: 1;
  }

  .kpi-hero-value {
    font-size: 36px;
  }

  .kpi-stats {
    --stat-min: 132px;
  }

  .ctl-run {
    flex: 1;
  }

  .cards {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
