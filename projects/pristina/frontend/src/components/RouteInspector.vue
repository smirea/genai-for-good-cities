<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { GIcon, ThresholdMeter } from "@genai-cities/genie-ui";
import { computed } from "vue";
import { jurisdictionNote, placeName, routeSummary, underreportingCaveat } from "../content-i18n.ts";
import { docTitle, downloadRoutePacket, focusFlagFor, openEvidence, routeColor, routeName, state, stopName, t, ui } from "../store.ts";
import { fill } from "../ui-copy.ts";

const p = computed(() => state.profile);
const insufficient = computed(() => p.value?.data_status === "insufficient_evidence");
const routeFlags = computed(() => state.flags.filter((f) => f.location_type === "route" && f.location_id === p.value?.route_id));

const complaintRows = computed(() => {
  const entries = Object.entries(p.value?.complaints_by_neighborhood ?? {});
  const max = Math.max(1, ...entries.map(([, v]) => (typeof v === "number" ? v : 0)));
  return entries.map(([name, v]) => ({
    name: placeName(name, state.locale),
    value: v,
    suppressed: typeof v !== "number",
    complement: typeof v === "string" && v.includes("complement"),
    pct: typeof v === "number" ? (v / max) * 100 : 100,
  }));
});

const insideCount = computed(() => p.value?.stops.filter((s) => s.inside_pristina_jurisdiction).length ?? 0);
</script>

<template>
  <aside class="ri g-sheet" :aria-busy="state.profileLoading">
    <template v-if="p">
      <div class="ri-scroll">
      <header class="ri-head" :style="{ '--line': routeColor(p.route_id) }">
        <div class="ri-badge" aria-hidden="true">{{ p.route_id }}</div>
        <div class="ri-head-text">
          <div class="g-eyebrow">{{ t.profiles.linePrefix }} {{ p.route_id }} · {{ p.snapshot_id }}</div>
          <h2 class="ri-title">{{ routeName(p) }}</h2>
        </div>
      </header>

      <div class="ri-tags">
        <span v-if="insufficient" class="g-tag g-tag--danger"><GIcon name="alert" :size="12" />{{ t.profiles.insufficientEvidence }}</span>
        <span v-else class="g-tag g-tag--ok"><GIcon name="check" :size="12" />{{ t.profiles.sufficientData }}</span>
        <span class="g-tag">{{ fill(ui.insideCount, { inside: insideCount, total: p.stops.length }) }}</span>
        <button
          v-for="f in routeFlags"
          :key="f.flag_id"
          type="button"
          class="g-tag g-tag--accent ri-flag"
          @click="focusFlagFor('route', p.route_id) && (state.selectedFlagId = f.flag_id)"
        >
          <GIcon name="flag" :size="12" />{{ t.flags.flagTypes[f.flag_type] ?? f.flag_type }}
        </button>
      </div>

      <p class="ri-summary">{{ routeSummary(p.route_id, state.locale, p.corridor_summary) }}</p>

      <div v-if="insufficient" class="g-callout g-callout--danger ri-withheld" role="alert">
        <span class="g-callout-icon"><GIcon name="shield-alert" :size="18" /></span>
        <div class="g-callout-body">
          <strong class="g-callout-title">{{ ui.withheldTitle }}</strong>
          {{
            fill(ui.withheldBody, {
              age: p.gps_age_hours ?? "—",
              maxAge: state.thresholds.max_gps_age_hours,
              cov: p.gps_coverage_pct,
              minCov: state.thresholds.min_gps_coverage_pct,
            })
          }}
        </div>
      </div>

      <section class="ri-section">
        <div class="ri-meters">
          <ThresholdMeter
            :label="t.profiles.headwayVariance"
            :value="p.headway_variance_pct"
            :threshold="state.thresholds.max_headway_variance_pct"
            unit="%"
            :threshold-label="ui.threshold"
            :null-label="ui.noData"
          />
          <ThresholdMeter
            :label="t.profiles.peakDelay"
            :value="p.mean_peak_delay_min"
            :threshold="state.thresholds.max_peak_delay_min"
            :unit="` ${ui.minutes}`"
            :threshold-label="ui.threshold"
            :null-label="ui.noData"
          />
          <ThresholdMeter
            :label="ui.gpsAge"
            :value="p.gps_age_hours"
            :threshold="state.thresholds.max_gps_age_hours"
            :unit="` ${ui.hours}`"
            :digits="1"
            :threshold-label="ui.threshold"
            :null-label="ui.noData"
          />
          <ThresholdMeter
            :label="ui.gpsCoverage"
            :value="p.gps_coverage_pct"
            :threshold="state.thresholds.min_gps_coverage_pct"
            unit="%"
            direction="min"
            :max="100"
            :threshold-label="ui.threshold"
            :null-label="ui.noData"
          />
        </div>
      </section>

      <div class="g-stat-grid ri-stats">
        <div class="g-stat">
          <span class="g-stat-label">{{ t.profiles.scheduledHeadway }}</span>
          <span class="g-stat-value">{{ p.scheduled_headway_min }}<small>{{ ui.minutes }}</small></span>
        </div>
        <div class="g-stat">
          <span class="g-stat-label">{{ t.profiles.observedHeadway }}</span>
          <span class="g-stat-value">{{ p.observed_headway_min ?? "—" }}<small v-if="p.observed_headway_min !== null">{{ ui.minutes }}</small></span>
        </div>
        <div class="g-stat">
          <span class="g-stat-label">{{ t.profiles.complaints30d }}</span>
          <span class="g-stat-value">{{ p.complaints_30d_total }}</span>
        </div>
      </div>

      <section class="ri-section">
        <h3 class="g-eyebrow ri-h">{{ ui.stopSequence }}</h3>
        <ol class="ri-stops" :style="{ '--line': routeColor(p.route_id) }">
          <li v-for="(s, i) in p.stops" :key="s.stop_id" :class="{ 'is-out': !s.inside_pristina_jurisdiction }">
            <span class="ri-stop-dot" aria-hidden="true">{{ i + 1 }}</span>
            <div class="ri-stop-body">
              <div class="ri-stop-name">{{ stopName(s) }}</div>
              <div class="ri-stop-meta">
                <code>{{ s.stop_id }}</code>
                <code>{{ s.lat.toFixed(4) }}, {{ s.lon.toFixed(4) }}</code>
              </div>
            </div>
            <span v-if="s.inside_pristina_jurisdiction" class="g-tag g-tag--ok ri-scope">{{ t.profiles.inJurisdiction }}</span>
            <span v-else class="g-tag g-tag--warn ri-scope">{{ ui.outsideShort }}</span>
          </li>
        </ol>
        <p v-if="p.jurisdiction_note" class="g-hint ri-note">
          <GIcon name="info" :size="13" />{{ jurisdictionNote(p.route_id, state.locale, p.jurisdiction_note) }}
        </p>
      </section>

      <section v-if="complaintRows.length" class="ri-section">
        <h3 class="g-eyebrow ri-h">{{ t.profiles.complaintsHeading }}</h3>
        <ul class="ri-bars">
          <li v-for="row in complaintRows" :key="row.name">
            <span class="ri-bar-name g-truncate">{{ row.name }}</span>
            <span class="ri-bar-track" :class="{ 'is-supp': row.suppressed }">
              <i :style="{ width: `${row.pct}%` }" />
            </span>
            <span class="ri-bar-val g-num" :class="{ 'is-supp': row.suppressed }">
              {{ row.suppressed ? (row.complement ? `— ${ui.complementShort}` : "<5") : row.value }}
            </span>
          </li>
        </ul>
        <p class="g-hint">{{ underreportingCaveat(state.locale, p.underreporting_caveat) }}</p>
      </section>

      <section class="ri-section">
        <h3 class="g-eyebrow ri-h">{{ ui.evidenceDocs }}</h3>
        <div class="ri-docs">
          <button v-for="doc in p.evidence_doc_ids" :key="doc" type="button" class="g-chip ri-doc" :title="doc" @click="openEvidence(doc)">
            <GIcon name="file" :size="13" /><span>{{ docTitle(doc) }}</span>
          </button>
        </div>
      </section>
      </div>

      <footer class="ri-foot">
        <button type="button" class="g-btn g-btn--primary" @click="downloadRoutePacket('pdf')">
          <GIcon name="download" :size="15" />{{ t.profiles.committeePacketPdf }}
        </button>
        <button type="button" class="g-btn" @click="downloadRoutePacket('md')">
          <GIcon name="file" :size="15" />{{ t.profiles.packetMd }}
        </button>
      </footer>
    </template>
    <div v-else class="ri-loading">
      <span class="g-skel" style="height: 28px; width: 60%" />
      <span class="g-skel" />
      <span class="g-skel g-skel--short" />
      <span class="g-skel" style="height: 120px" />
    </div>
  </aside>
</template>

<style scoped>
.ri {
  display: flex;
  flex-direction: column;
  overflow: hidden;
  transition: opacity 0.2s;
}

.ri-scroll {
  min-height: 0;
  flex: 1;
  overflow-y: auto;
  overscroll-behavior: contain;
  scrollbar-width: thin;
}

@media (min-width: 1181px) {
  .ri {
    max-height: calc(100dvh - var(--g-topbar-h) - 84px);
  }
}

.ri[aria-busy="true"] {
  opacity: 0.72;
}

.ri-head {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  padding: 16px 18px 10px;
}

.ri-badge {
  flex: none;
  display: grid;
  place-items: center;
  min-width: 42px;
  height: 42px;
  padding: 0 8px;
  border-radius: 11px;
  background: #0b1220;
  color: #fff;
  font-family: var(--g-font-display);
  font-size: 17px;
  font-weight: 720;
  letter-spacing: -0.02em;
  box-shadow: inset 0 -3px 0 var(--line), 0 6px 16px -6px var(--line);
}

.ri-head-text {
  min-width: 0;
}

.ri-title {
  margin-top: 3px;
  font-size: 15.5px;
  font-weight: 650;
  line-height: 1.3;
  letter-spacing: -0.018em;
}

.ri-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  padding: 0 18px;
}

.ri-flag {
  border: 0;
  cursor: pointer;
}

.ri-summary {
  padding: 10px 18px 0;
  font-size: 13px;
  color: var(--g-ink-3);
}

.ri-withheld {
  margin: 14px 18px 0;
}

.ri-section {
  padding: 16px 18px;
  border-top: 1px solid var(--g-line);
}

.ri-section:first-of-type {
  margin-top: 14px;
}

.ri-h {
  margin-bottom: 10px;
}

.ri-meters {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
  gap: 14px 20px;
}

.ri-stats {
  border-top: 1px solid var(--g-line);
  border-bottom: 1px solid var(--g-line);
  border-radius: 0;
  --stat-min: 110px;
}

.ri-stats .g-stat-value {
  font-size: 19px;
}

.ri-stops {
  position: relative;
  display: flex;
  flex-direction: column;
  gap: 0;
  margin: 0;
  padding: 0;
  list-style: none;
}

.ri-stops li {
  position: relative;
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 7px 0;
}

.ri-stops li:not(:last-child)::before {
  content: "";
  position: absolute;
  left: 10px;
  top: 26px;
  bottom: -8px;
  width: 2px;
  margin-left: -1px;
  background: var(--line);
  opacity: 0.55;
}

.ri-stops li.is-out::before,
.ri-stops li:has(+ li.is-out)::before {
  background: repeating-linear-gradient(180deg, var(--line) 0 3px, transparent 3px 6px);
}

.ri-stop-dot {
  position: relative;
  z-index: 1;
  flex: none;
  display: grid;
  place-items: center;
  width: 20px;
  height: 20px;
  border-radius: 50%;
  background: var(--g-sheet);
  border: 2px solid var(--line);
  font-size: 10px;
  font-weight: 700;
  color: var(--g-ink-2);
  font-variant-numeric: tabular-nums;
}

.is-out .ri-stop-dot {
  border-style: dashed;
  color: var(--g-ink-3);
}

.ri-stop-body {
  flex: 1;
  min-width: 0;
}

.ri-stop-name {
  font-size: 13px;
  font-weight: 560;
  line-height: 1.35;
}

.ri-stop-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 2px 10px;
  margin-top: 2px;
  font-size: 11px;
  color: var(--g-ink-3);
}

.ri-scope {
  flex: none;
  margin-top: 1px;
}

.ri-note {
  display: flex;
  gap: 6px;
  margin-top: 8px;
}

.ri-bars {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin: 0 0 10px;
  padding: 0;
  list-style: none;
}

.ri-bars li {
  display: grid;
  grid-template-columns: minmax(0, 132px) minmax(0, 1fr) 92px;
  align-items: center;
  gap: 10px;
  font-size: 12.5px;
}

.ri-bar-track {
  position: relative;
  height: 8px;
  border-radius: 4px;
  background: var(--g-inset-2);
  overflow: hidden;
}

.ri-bar-track i {
  position: absolute;
  inset: 0 auto 0 0;
  border-radius: inherit;
  background: var(--g-accent);
  transition: width 0.5s var(--g-ease);
}

.ri-bar-track.is-supp i {
  background: repeating-linear-gradient(-45deg, rgba(15, 23, 42, 0.16) 0 4px, transparent 4px 8px);
}

.ri-bar-val {
  text-align: right;
  font-weight: 650;
}

.ri-bar-val.is-supp {
  font-size: 11px;
  font-weight: 600;
  color: var(--g-ink-3);
}

.ri-docs {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.ri-doc {
  height: auto;
  min-height: 30px;
  padding-block: 5px;
  border-radius: 10px;
  text-align: left;
  white-space: normal;
}

.ri-foot {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  padding: 12px 18px;
  border-top: 1px solid var(--g-line);
  background: var(--g-inset);
}

.ri-loading {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: 20px;
}
</style>
