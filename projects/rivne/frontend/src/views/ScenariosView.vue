<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { EmptyState, GIcon, SegmentedControl } from "@genai-cities/genie-ui";
import { computed } from "vue";
import HeatReduction from "../components/HeatReduction.vue";
import PaybackChart from "../components/PaybackChart.vue";
import PersonaStrip from "../components/PersonaStrip.vue";
import ScenarioCard from "../components/ScenarioCard.vue";
import StaleBanner from "../components/StaleBanner.vue";
import { downloadReport, fmt, GRANT_STEPS, runScenarios, setGrant, state, t, ui } from "../store.ts";
import type { ReportFormat } from "../types.ts";
import { fill } from "../ui-copy.ts";

const grantOptions = computed(() =>
  GRANT_STEPS.map((v) => ({ value: v, label: v === null ? t.value.scenarios.grantAuto : `${Math.round(v * 100)}%` })),
);

const run = computed(() => state.run);

const kpis = computed(() => {
  const r = run.value;
  if (!r || !r.scenarios.length) return null;
  const b = r.baseline_summary;
  const area = Math.max(1, b.floor_area_m2 || 1);
  const intensity = b.specific_heat_intensity_kwh_m2_yr ?? (b.annual_heating_kwh > 0 ? b.annual_heating_kwh / area : null);
  const owner = r.scenarios.map((s) => s.owner_payback_after_grant_years.mid_years).filter((v): v is number => v !== null);
  const muni = r.scenarios.map((s) => s.municipal_fiscal_payback_years.mid_years).filter((v): v is number => v !== null);
  return {
    intensity: intensity && intensity > 0 ? { value: fmt(intensity, 1), unit: `kWh/m²·${ui.value.yr}` } : { value: fmt(b.diesel_generator_litres_per_year), unit: ui.value.dieselPerYear },
    owner: owner.length ? fmt(Math.min(...owner), 1) : null,
    muni: muni.length ? fmt(Math.min(...muni), 1) : null,
    co2: fmt(Math.max(...r.scenarios.map((s) => s.annual_co2_reduction_tonnes.mid)), 1),
  };
});

const exportFormats: Array<{ fmt: ReportFormat; label: () => string; icon: string }> = [
  { fmt: "pdf", label: () => t.value.scenarios.downloadPdf, icon: "file" },
  { fmt: "md", label: () => t.value.scenarios.downloadMd, icon: "copy" },
  { fmt: "json", label: () => t.value.scenarios.downloadJson, icon: "stack" },
];

function onGrant(v: unknown) {
  void setGrant(v as number | null);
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
        <div class="ctl-field">
          <span class="g-label">{{ t.scenarios.grantSensitivityLabel.replace(":", "") }}</span>
          <SegmentedControl
            :model-value="state.grantOverride"
            :options="grantOptions"
            size="sm"
            :disabled="state.running || !state.profile"
            :aria-label="t.scenarios.grantSensitivityLabel"
            @update:model-value="onGrant"
          />
        </div>
        <button type="button" class="g-btn g-btn--dark ctl-run" :disabled="state.running || !state.profile" @click="runScenarios(true)">
          <span v-if="state.running" class="g-spin" /><GIcon v-else name="refresh" :size="15" />
          {{ state.running ? ui.running : ui.rerun }}
        </button>
        <div class="ctl-spacer" />
        <div class="ctl-export" role="group" :aria-label="ui.exportTitle">
          <button
            v-for="f in exportFormats"
            :key="f.fmt"
            type="button"
            class="g-btn g-btn--sm"
            :class="f.fmt === 'pdf' ? 'g-btn--primary' : 'g-btn--ghost'"
            :disabled="state.exporting !== null"
            :title="f.label()"
            @click="downloadReport(f.fmt)"
          >
            <span v-if="state.exporting === f.fmt" class="g-spin" /><GIcon v-else :name="f.fmt === 'pdf' ? 'download' : f.icon" :size="14" />
            {{ f.fmt.toUpperCase() }}
          </button>
        </div>
      </section>

      <div v-if="run.catalogue_staleness_notice || run.data_quality_warnings?.length" class="g-stack g-stack--sm">
        <div v-if="run.catalogue_staleness_notice" class="g-callout g-callout--warn">
          <span class="g-callout-icon"><GIcon name="calendar" :size="16" /></span>
          <div class="g-callout-body">
            <div class="g-callout-title">{{ ui.catalogueStale }}</div>
            {{ run.catalogue_staleness_notice }}
          </div>
        </div>
        <div v-if="run.data_quality_warnings?.length" class="g-callout g-callout--warn" role="alert">
          <span class="g-callout-icon"><GIcon name="alert" :size="16" /></span>
          <div class="g-callout-body">
            <div class="g-callout-title">{{ t.scenarios.dataQualityHeading }}</div>
            <ul class="warn-list">
              <li v-for="w in run.data_quality_warnings" :key="w">{{ w }}</li>
            </ul>
          </div>
        </div>
      </div>

      <section v-if="kpis" class="g-sheet" :class="{ 'is-dim': state.running }">
        <div class="g-stat-grid kpi">
          <div class="g-stat">
            <span class="g-stat-label">{{ ui.kpiBaseline }}</span>
            <span class="g-stat-value">{{ kpis.intensity.value }}<small class="kpi-unit"> {{ kpis.intensity.unit }}</small></span>
            <span class="g-stat-sub">{{ ui.kpiBaselineSub }} · {{ fmt(run.baseline_summary.floor_area_m2) }} m²</span>
          </div>
          <div class="g-stat">
            <span class="g-stat-label">{{ ui.kpiOwner }}</span>
            <span class="g-stat-value kpi-blue">{{ kpis.owner ?? ui.resilienceOnly }}<small v-if="kpis.owner" class="kpi-unit"> {{ ui.yr }}</small></span>
            <span class="g-stat-sub">{{ ui.kpiOwnerSub }}</span>
          </div>
          <div class="g-stat">
            <span class="g-stat-label">{{ ui.kpiMuni }}</span>
            <span class="g-stat-value kpi-green">{{ kpis.muni ?? "—" }}<small v-if="kpis.muni" class="kpi-unit"> {{ ui.yr }}</small></span>
            <span class="g-stat-sub">{{ ui.kpiMuniSub }}</span>
          </div>
          <div class="g-stat">
            <span class="g-stat-label">{{ ui.kpiCo2 }}</span>
            <span class="g-stat-value">{{ kpis.co2 }}<small class="kpi-unit"> t/{{ ui.yr }}</small></span>
            <span class="g-stat-sub">{{ ui.kpiCo2Sub }}</span>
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
            <p class="base-basis">{{ run.baseline_summary.baseline_basis }}</p>
            <dl class="g-kv">
              <dt>{{ t.profile.areaLabel }}</dt>
              <dd>{{ fmt(run.baseline_summary.floor_area_m2) }} m²</dd>
              <template v-if="run.baseline_summary.annual_heating_mwh > 0">
                <dt>Gcal / MWh</dt>
                <dd>{{ fmt(run.baseline_summary.annual_heating_gcal, 1) }} / {{ fmt(run.baseline_summary.annual_heating_mwh, 1) }}</dd>
              </template>
              <dt>{{ ui.normFactor }}</dt>
              <dd>{{ fmt(run.baseline_summary.heating_season_normalization_factor, 2) }}</dd>
              <template v-if="run.baseline_summary.diesel_generator_litres_per_year > 0">
                <dt>{{ t.profile.dieselLitresLabel }}</dt>
                <dd>{{ fmt(run.baseline_summary.diesel_generator_litres_per_year) }} L · {{ fmt(run.baseline_summary.diesel_generator_kwh_per_year) }} kWh</dd>
              </template>
            </dl>
            <div v-for="n in run.scope_notices" :key="n" class="g-callout g-callout--warn base-scope">
              <span class="g-callout-icon"><GIcon name="shield-alert" :size="15" /></span>
              <div class="g-callout-body">{{ n }}</div>
            </div>
          </div>
          <footer class="g-sheet-foot base-export">
            <div>
              <div class="base-export-title">{{ ui.exportTitle }}</div>
              <div class="g-hint">{{ ui.exportDesc }}</div>
            </div>
            <div class="base-export-btns">
              <button
                v-for="f in exportFormats"
                :key="f.fmt"
                type="button"
                class="g-btn g-btn--sm g-btn--ghost"
                :disabled="state.exporting !== null"
                @click="downloadReport(f.fmt)"
              >
                <GIcon :name="f.icon" :size="13" />{{ f.label() }}
              </button>
            </div>
          </footer>
        </section>
      </div>

      <PaybackChart :class="{ 'is-dim': state.running }" />

      <div class="cards" :class="{ 'is-dim': state.running }">
        <ScenarioCard v-for="(sc, i) in run.scenarios" :key="sc.scenario_id" :scenario="sc" :index="i" />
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
  gap: 6px;
}

.g-stack--sm {
  gap: 8px;
}

.warn-list {
  margin: 4px 0 0;
  padding-left: 18px;
}

.kpi-unit {
  margin-left: 3px;
  font-size: 12px;
  font-weight: 560;
  letter-spacing: 0;
  color: var(--g-ink-3);
}

.kpi-blue {
  color: #2563eb;
}

.kpi-green {
  color: #059669;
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

.base-export {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.base-export-title {
  font-size: 13px;
  font-weight: 640;
  color: var(--g-ink);
}

.base-export-btns {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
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

@media (max-width: 640px) {
  .ctl-export {
    width: 100%;
  }

  .ctl-export .g-btn {
    flex: 1;
  }

  .ctl-run {
    flex: 1;
  }

  .cards {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
