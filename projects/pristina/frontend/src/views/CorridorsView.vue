<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { GIcon, SegmentedControl } from "@genai-cities/genie-ui";
import { computed } from "vue";
import CorridorMap from "../components/CorridorMap.vue";
import RouteInspector from "../components/RouteInspector.vue";
import { loadProfile, neighborhoodName, routeColor, state, t, ui } from "../store.ts";
import type { RouteDelta } from "../types.ts";
import { fill } from "../ui-copy.ts";

const snapshotOptions = computed(() => state.snapshots.map((s) => ({ value: s.snapshot_id, label: s.snapshot_id, title: s.period_label })));

const stats = computed(() => {
  const staleRoute = state.routes.find((r) => r.data_status === "insufficient_evidence") ?? null;
  return {
    lines: state.routes.length,
    sufficient: state.routes.filter((r) => r.data_status !== "insufficient_evidence").length,
    flags: state.flags.length,
    pendingFlags: state.flags.filter((f) => !f.disposition).length,
    stale: state.routes.filter((r) => r.data_status === "insufficient_evidence").length,
    staleRouteId: staleRoute?.route_id ?? null,
    gaps: state.spatial?.neighborhoods.filter((n) => n.outside_catchment).length ?? 0,
  };
});

function focusStale() {
  if (stats.value.staleRouteId) void loadProfile(stats.value.staleRouteId);
}

function fmtDelta(v: number | null, digits = 1, unit = ""): string {
  if (v === null) return "—";
  if (v === 0) return "0";
  const glyph = v > 0 ? "▲" : "▼";
  return `${glyph} ${Math.abs(v).toFixed(digits).replace(/\.0$/, "")}${unit}`;
}

function deltaTone(v: number | null): string {
  if (v === null || v === 0) return "flat";
  return v > 0 ? "up" : "down";
}

function fmtVal(v: number | null, unit = ""): string {
  return v === null ? ui.value.withheld : `${v}${unit}`;
}

function statusChanged(d: RouteDelta): boolean {
  return d.from_data_status !== d.to_data_status;
}

function statusLabel(s: string): string {
  return s === "insufficient_evidence" ? t.value.profiles.insufficientEvidence : t.value.profiles.sufficientData;
}

function flagRefLabel(ref: { location_type: string; location_id: string; flag_type: string }): string {
  const nbh = state.spatial?.neighborhoods.find((n) => n.neighborhood_id === ref.location_id);
  const where = ref.location_type === "route" ? `${t.value.profiles.linePrefix} ${ref.location_id}` : nbh ? neighborhoodName(nbh) : ref.location_id;
  return `${where} · ${t.value.flags.flagTypes[ref.flag_type] ?? ref.flag_type}`;
}
</script>

<template>
  <div class="g-stack">
    <div class="g-page-head">
      <div>
        <h1 class="g-page-title">{{ ui.corridorsTitle }}</h1>
        <p class="g-page-desc">{{ ui.corridorsDesc }}</p>
      </div>
      <SegmentedControl v-model="state.snapshotId" :options="snapshotOptions" :aria-label="t.flags.snapshotLabel" size="sm" />
    </div>

    <div class="g-sheet">
      <div class="g-stat-grid">
        <div class="g-stat">
          <div class="g-stat-head">
            <span class="g-stat-label">{{ ui.lines }}</span>
            <span class="g-stat-icon" aria-hidden="true"><GIcon name="route" :size="14" /></span>
          </div>
          <span class="g-stat-value">{{ stats.lines }}</span>
          <span class="g-stat-sub">{{ fill(ui.kpiLinesSub, { n: stats.sufficient }) }}</span>
        </div>
        <button type="button" class="g-stat g-stat--btn" @click="state.view = 'flags'">
          <span class="g-stat-inner">
            <span class="g-stat-head">
              <span class="g-stat-label">{{ t.tabs.flags }}</span>
              <span class="g-stat-icon" aria-hidden="true"><GIcon name="flag" :size="14" /></span>
            </span>
            <span class="g-stat-value">{{ stats.flags }}</span>
            <span v-if="stats.pendingFlags !== stats.flags" class="g-stat-sub">{{ fill(ui.kpiFlagsSub, { n: stats.pendingFlags }) }}</span>
            <span v-else class="g-stat-sub">{{ state.snapshotId }}</span>
          </span>
        </button>
        <button
          type="button"
          class="g-stat g-stat--btn"
          :disabled="!stats.staleRouteId"
          :aria-pressed="stats.staleRouteId !== null && state.selectedRouteId === stats.staleRouteId"
          @click="focusStale"
        >
          <span class="g-stat-inner">
            <span class="g-stat-head">
              <span class="g-stat-label">{{ t.profiles.insufficientEvidence }}</span>
              <span class="g-stat-icon" aria-hidden="true"><GIcon name="alert" :size="14" /></span>
            </span>
            <span class="g-stat-value" :class="{ 'is-danger': stats.stale > 0 }">{{ stats.stale }}</span>
            <span class="g-stat-sub">{{ fill(ui.kpiStaleSub, { h: state.thresholds.max_gps_age_hours }) }}</span>
          </span>
        </button>
        <div class="g-stat">
          <div class="g-stat-head">
            <span class="g-stat-label">{{ ui.legendGap }}</span>
            <span class="g-stat-icon" aria-hidden="true"><GIcon name="pin" :size="14" /></span>
          </div>
          <span class="g-stat-value" :class="{ 'is-warn': stats.gaps > 0 }">{{ stats.gaps }}</span>
          <span class="g-stat-sub">{{ fill(ui.kpiGapsSub, { m: state.catchmentM }) }}</span>
        </div>
      </div>
    </div>

    <div class="g-split" style="--aside: 408px">
      <CorridorMap />
      <div class="g-sticky"><RouteInspector /></div>
    </div>

    <section v-if="state.diff" class="g-sheet">
      <header class="g-sheet-head">
        <div>
          <h2 class="g-sheet-title">{{ t.profiles.snapshotDeltaHeading }}</h2>
          <p class="g-sheet-sub g-mono">{{ fill(ui.deltaDesc, { from: state.diff.from_snapshot_id, to: state.diff.to_snapshot_id }) }}</p>
        </div>
        <div class="g-row">
          <span class="g-tag g-tag--danger">{{ ui.newlyTriggered }} · {{ state.diff.newly_triggered_flags.length }}</span>
          <span class="g-tag g-tag--ok">{{ ui.resolved }} · {{ state.diff.resolved_flags.length }}</span>
          <span class="g-tag">{{ ui.persisting }} · {{ state.diff.persisting_flag_count }}</span>
        </div>
      </header>
      <div class="g-table-wrap">
        <table class="g-table delta">
          <thead>
            <tr>
              <th>{{ t.profiles.colLine }}</th>
              <th>{{ t.profiles.colStatusChange }}</th>
              <th class="is-num">{{ t.profiles.colDeltaHeadway }}</th>
              <th class="is-num">{{ t.profiles.colDeltaDelay }}</th>
              <th class="is-num">{{ t.profiles.colDeltaComplaints }}</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="d in state.diff.route_deltas"
              :key="d.route_id"
              :class="{ 'is-selected': d.route_id === state.selectedRouteId }"
              tabindex="0"
              @click="loadProfile(d.route_id)"
              @keydown.enter="loadProfile(d.route_id)"
            >
              <td>
                <span class="delta-line" :style="{ '--line': routeColor(d.route_id) }">{{ d.route_id }}</span>
              </td>
              <td>
                <span v-if="statusChanged(d)" class="g-tag" :class="d.to_data_status === 'insufficient_evidence' ? 'g-tag--danger' : 'g-tag--ok'">
                  {{ statusLabel(d.from_data_status) }} → {{ statusLabel(d.to_data_status) }}
                </span>
                <span v-else-if="d.to_data_status === 'insufficient_evidence'" class="g-tag g-tag--danger">{{ t.profiles.insufficientEvidence }}</span>
                <span v-else class="delta-ok"><GIcon name="check" :size="12" />{{ t.profiles.sufficientData }}</span>
              </td>
              <td class="is-num">
                <span class="delta-from g-hide-xs">{{ fmtVal(d.from_headway_variance_pct, "%") }} → {{ fmtVal(d.to_headway_variance_pct, "%") }}</span>
                <span class="delta-val" :data-dir="deltaTone(d.delta_headway_variance_pct)">{{ fmtDelta(d.delta_headway_variance_pct, 1, " pp") }}</span>
              </td>
              <td class="is-num">
                <span class="delta-from g-hide-xs">{{ fmtVal(d.from_peak_delay_min) }} → {{ fmtVal(d.to_peak_delay_min) }}</span>
                <span class="delta-val" :data-dir="deltaTone(d.delta_peak_delay_min)">{{ fmtDelta(d.delta_peak_delay_min) }}</span>
              </td>
              <td class="is-num">
                <template v-if="d.complaints_suppressed">
                  <span class="g-tag">{{ t.profiles.suppressedShort }}</span>
                </template>
                <template v-else>
                  <span class="delta-from g-hide-xs">{{ fmtVal(d.from_complaints_30d) }} → {{ fmtVal(d.to_complaints_30d) }}</span>
                  <span class="delta-val" :data-dir="deltaTone(d.delta_complaints_30d)">{{ fmtDelta(d.delta_complaints_30d, 0) }}</span>
                </template>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <footer v-if="state.diff.newly_triggered_flags.length" class="g-sheet-foot delta-foot">
        <span class="g-eyebrow">{{ ui.newlyTriggered }}</span>
        <span v-for="f in state.diff.newly_triggered_flags" :key="`${f.location_id}-${f.flag_type}`" class="g-tag g-tag--outline">
          <GIcon name="flag" :size="12" />{{ flagRefLabel(f) }}
        </span>
      </footer>
    </section>
  </div>
</template>

<style scoped>
.is-danger {
  color: var(--g-danger);
}

.is-warn {
  color: var(--g-warn);
}

.delta tbody tr {
  cursor: pointer;
}

.delta-line {
  display: inline-grid;
  place-items: center;
  min-width: 34px;
  height: 24px;
  padding: 0 7px;
  border-radius: 7px;
  background: var(--g-night);
  color: #f8fafc;
  font-weight: 700;
  font-size: 12px;
  box-shadow:
    inset 0 0 0 1px var(--g-line-2),
    inset 0 -2px 0 var(--line);
}

.delta-ok {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 12px;
  color: var(--g-ok);
}

.delta-from {
  margin-right: 10px;
  font-size: 11.5px;
  color: var(--g-ink-3);
}

.delta-val {
  display: inline-block;
  min-width: 44px;
  padding: 2px 7px;
  border-radius: 6px;
  font-weight: 650;
  text-align: center;
}

.delta-val[data-dir="up"] {
  color: var(--g-danger);
  background: var(--g-danger-soft);
}

.delta-val[data-dir="down"] {
  color: var(--g-ok);
  background: var(--g-ok-soft);
}

.delta-val[data-dir="flat"] {
  color: var(--g-ink-3);
}

.delta-foot {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px 8px;
}

@media (max-width: 640px) {
  .g-hide-xs {
    display: none;
  }
}
</style>
