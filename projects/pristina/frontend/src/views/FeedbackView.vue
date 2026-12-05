<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { EmptyState, GIcon } from "@genai-cities/genie-ui";
import { computed } from "vue";
import { feedbackNeighborhood, socialCaveat, socialItem, underreportingCaveat } from "../content-i18n.ts";
import { state, t, themeLabel, ui } from "../store.ts";
import type { FeedbackCell } from "../types.ts";
import { fill } from "../ui-copy.ts";

const fb = computed(() => state.feedback);
const hotThreshold = computed(() => Math.max(1, state.thresholds.min_edge_complaints_30d));
const socialItems = computed(() => (fb.value?.social_media_sentiment.items ?? []).map((item) => socialItem(item, state.locale)));

const matrix = computed(() => {
  const cells = fb.value?.cells ?? [];
  const rows: Array<{ id: string; label: string }> = [];
  const cols: Array<{ id: string; cell: FeedbackCell }> = [];
  const map = new Map<string, FeedbackCell>();
  for (const c of cells) {
    if (!rows.some((r) => r.id === c.neighborhood_id)) {
      rows.push({ id: c.neighborhood_id, label: feedbackNeighborhood(c.neighborhood_id, state.locale, c.neighborhood_label) });
    }
    if (!cols.some((x) => x.id === c.theme_id)) cols.push({ id: c.theme_id, cell: c });
    map.set(`${c.neighborhood_id}|${c.theme_id}`, c);
  }
  const max = Math.max(1, ...cells.map((c) => c.count ?? 0));
  return { rows, cols, map, max };
});

function cellKind(c: FeedbackCell | undefined): "none" | "value" | "primary" | "complement" {
  if (!c) return "none";
  if (!c.suppressed) return "value";
  return (c.suppression_reason ?? c.display_value).includes("complement") ? "complement" : "primary";
}

// Absolute problem threshold (min_edge_complaints_30d) avoids false flags on small grids; calm tiers sit beneath it.
function cellTier(c: FeedbackCell | undefined): "0" | "1" | "2" | "3" | "hot" {
  if (!c || c.suppressed || c.count === null) return "0";
  if (c.count >= hotThreshold.value) return "hot";
  const r = c.count / hotThreshold.value;
  if (r >= 0.72) return "3";
  if (r >= 0.45) return "2";
  return "1";
}
</script>

<template>
  <div class="g-stack">
    <div class="g-page-head">
      <div>
        <h1 class="g-page-title">{{ ui.feedbackTitle }}</h1>
      </div>
      <span class="g-tag g-tag--accent g-tag--lg"><GIcon name="lock" :size="13" />{{ t.feedback.optionalBadge }}</span>
    </div>

    <EmptyState v-if="!fb" icon="users" :title="ui.noData" />
    <template v-else>
      <section class="g-sheet">
        <div class="g-stat-grid">
          <div class="g-stat">
            <span class="g-stat-label">{{ ui.suppressionFloor }}</span>
            <span class="g-stat-value">k ≥ {{ fb.suppression_k }}</span>
          </div>
          <div class="g-stat">
            <span class="g-stat-label">{{ ui.cellsTotal }}</span>
            <span class="g-stat-value">{{ fb.cells.length }}</span>
          </div>
          <div class="g-stat">
            <span class="g-stat-label">{{ ui.primarySuppressed }}</span>
            <span class="g-stat-value">{{ fb.primary_suppressed_count }}</span>
          </div>
          <div class="g-stat">
            <span class="g-stat-label">{{ ui.complementSuppressed }}</span>
            <span class="g-stat-value">{{ fb.secondary_suppressed_count }}</span>
          </div>
        </div>
      </section>

      <section class="g-sheet">
        <header class="g-sheet-head">
          <div>
            <h2 class="g-sheet-title">{{ t.feedback.heading }}</h2>
          </div>
          <ul class="fx-legend">
            <li><i class="lg-heat" />{{ t.feedback.countCol }}</li>
            <li><i class="lg-hot" />{{ fill(ui.legendHot, { n: hotThreshold }) }}</li>
            <li><i class="lg-primary" />{{ ui.legendPrimary }}</li>
            <li><i class="lg-comp" />{{ ui.legendComplement }}</li>
            <li><i class="lg-none">·</i>{{ ui.legendNone }}</li>
          </ul>
        </header>
        <div class="g-table-wrap">
          <table class="fx" :aria-label="t.feedback.heading">
            <thead>
              <tr>
                <th scope="col" class="fx-corner">{{ t.feedback.neighborhoodCol }}</th>
                <th v-for="col in matrix.cols" :key="col.id" scope="col" :title="themeLabel(col.cell)">
                  <span class="fx-col">{{ themeLabel(col.cell) }}</span>
                </th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="row in matrix.rows" :key="row.id">
                <th scope="row" class="fx-row">{{ row.label }}</th>
                <td v-for="col in matrix.cols" :key="col.id">
                  <div
                    class="fx-cell"
                    :data-kind="cellKind(matrix.map.get(`${row.id}|${col.id}`))"
                    :data-tier="cellTier(matrix.map.get(`${row.id}|${col.id}`))"
                    :title="matrix.map.get(`${row.id}|${col.id}`)?.display_value"
                  >
                    <template v-if="cellKind(matrix.map.get(`${row.id}|${col.id}`)) === 'value'">
                      <span class="fx-val">{{ matrix.map.get(`${row.id}|${col.id}`)?.count }}</span>
                      <span v-if="cellTier(matrix.map.get(`${row.id}|${col.id}`)) === 'hot'" class="fx-hot-cue" aria-hidden="true">▲</span>
                    </template>
                    <template v-else-if="cellKind(matrix.map.get(`${row.id}|${col.id}`)) === 'primary'">&lt;{{ fb.suppression_k }}</template>
                    <template v-else-if="cellKind(matrix.map.get(`${row.id}|${col.id}`)) === 'complement'">
                      <GIcon name="lock" :size="12" />
                    </template>
                    <template v-else>·</template>
                  </div>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <footer class="g-sheet-foot">
          <p class="g-hint fx-caveat"><GIcon name="info" :size="13" />{{ underreportingCaveat(state.locale, fb.underreporting_caveat) }}</p>
        </footer>
      </section>

      <section class="g-sheet dpia">
        <header class="g-sheet-head">
          <div class="g-row" style="--gap: 10px">
            <span class="dpia-icon"><GIcon name="shield-alert" :size="18" /></span>
            <div>
              <h2 class="g-sheet-title">{{ t.feedback.socialHeading }}</h2>
              <p class="g-sheet-sub">{{ ui.dpiaTitle }}</p>
            </div>
          </div>
          <div class="g-row">
            <span class="g-tag g-tag--danger" :title="fb.social_media_sentiment.data_origin">{{ t.feedback.socialBadge }}</span>
            <span v-if="!fb.social_media_sentiment.scraping_enabled" class="g-tag"><GIcon name="x" :size="12" />{{ ui.scrapingOff }}</span>
          </div>
        </header>
        <div class="g-sheet-body g-stack" style="--gap: 12px">
          <div class="g-callout g-callout--danger">
            <span class="g-callout-icon"><GIcon name="alert" :size="16" /></span>
            <div class="g-callout-body">{{ socialCaveat(state.locale, fb.social_media_sentiment.caveat) }}</div>
          </div>
          <ul class="dpia-list">
            <li v-for="item in socialItems" :key="item.topic">
              <div class="dpia-item-head">
                <span class="dpia-area">{{ item.corridor_or_area }}</span>
                <span class="g-tag">{{ ui.mentions }}: {{ item.mention_band }}</span>
              </div>
              <div class="dpia-topic">{{ item.topic }}</div>
              <p class="dpia-tone">{{ item.tone_summary }}</p>
            </li>
          </ul>
        </div>
      </section>
    </template>
  </div>
</template>

<style scoped>
.fx {
  width: 100%;
  min-width: 640px;
  border-collapse: separate;
  border-spacing: 4px;
  padding: 8px 12px 12px;
  font-size: 13px;
}

.fx th {
  padding: 6px 4px;
  font-weight: 600;
  text-align: left;
}

.fx-corner,
.fx-row {
  position: sticky;
  left: 0;
  z-index: 1;
  background: var(--g-sheet);
}

.fx-corner {
  font-size: 10.5px;
  letter-spacing: 0.075em;
  text-transform: uppercase;
  color: var(--g-ink-3);
  vertical-align: bottom;
}

.fx-col {
  display: block;
  min-width: 96px;
  max-width: 150px;
  overflow-wrap: anywhere;
  font-size: 11.5px;
  line-height: 1.35;
  color: var(--g-ink-2);
}

.fx thead th {
  vertical-align: bottom;
}

.fx-row {
  min-width: 150px;
  font-size: 12.5px;
  color: var(--g-ink);
}

@media (max-width: 640px) {
  .fx-row {
    min-width: 112px;
    max-width: 128px;
    font-size: 12px;
    line-height: 1.3;
  }
  .fx-corner,
  .fx-row {
    box-shadow: 6px 0 8px -6px rgba(15, 23, 42, 0.18);
  }
}

.fx td {
  padding: 0;
}

.fx-cell {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 3px;
  width: 100%;
  height: 38px;
  min-width: 64px;
  border-radius: 9px;
  color: var(--g-ink);
  font-weight: 600;
  font-variant-numeric: tabular-nums;
  box-shadow: inset 0 0 0 1px var(--g-line);
  transition: background 0.2s;
}

.fx-cell[data-tier="1"] {
  background: color-mix(in srgb, var(--g-accent) 7%, var(--g-sheet));
}

.fx-cell[data-tier="2"] {
  background: color-mix(in srgb, var(--g-accent) 14%, var(--g-sheet));
}

.fx-cell[data-tier="3"] {
  background: color-mix(in srgb, var(--g-accent) 22%, var(--g-sheet));
  box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--g-accent) 28%, transparent);
}

.fx-cell[data-tier="hot"] {
  background: color-mix(in srgb, var(--g-warn-bar) 42%, var(--g-sheet));
  box-shadow: inset 0 0 0 1.5px var(--g-warn);
  font-weight: 700;
}

.fx-cell[data-tier="hot"] .fx-val {
  text-decoration: underline;
  text-underline-offset: 2px;
}

.fx-hot-cue {
  font-size: 8.5px;
  color: var(--g-warn);
}

.fx-cell[data-kind="primary"],
.fx-cell[data-kind="complement"] {
  background: repeating-linear-gradient(-45deg, var(--g-inset-2) 0 5px, var(--g-sheet) 5px 10px);
  color: var(--g-ink-3);
  font-size: 11.5px;
  font-weight: 620;
  box-shadow: inset 0 0 0 1px var(--g-line-2);
}

.fx-cell[data-kind="complement"] {
  background: repeating-linear-gradient(45deg, var(--g-inset-2) 0 4px, var(--g-sheet) 4px 8px);
  color: var(--g-ink-2);
  box-shadow: inset 0 0 0 1px var(--g-line-3);
}

.fx-cell[data-kind="none"] {
  border: 1px dashed var(--g-line-2);
  box-shadow: none;
  color: var(--g-ink-3);
}

.fx-legend {
  display: flex;
  flex-wrap: wrap;
  gap: 6px 14px;
  margin: 0;
  padding: 0;
  list-style: none;
  font-size: 11.5px;
  color: var(--g-ink-3);
}

.fx-legend li {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.fx-legend i {
  width: 14px;
  height: 14px;
  border-radius: 4px;
  box-shadow: inset 0 0 0 1px var(--g-line-2);
}

.lg-heat {
  background: linear-gradient(90deg, color-mix(in srgb, var(--g-accent) 8%, var(--g-sheet)), color-mix(in srgb, var(--g-accent) 24%, var(--g-sheet)));
}

.lg-hot {
  background: color-mix(in srgb, var(--g-warn-bar) 42%, var(--g-sheet));
  box-shadow: inset 0 0 0 1.5px var(--g-warn);
}

.lg-primary {
  background: repeating-linear-gradient(-45deg, var(--g-inset-2) 0 3px, var(--g-sheet) 3px 6px);
}

.lg-comp {
  background: repeating-linear-gradient(45deg, var(--g-inset-2) 0 3px, var(--g-sheet) 3px 6px);
  box-shadow: inset 0 0 0 1px var(--g-line-3);
}

.fx-legend .lg-none {
  display: grid;
  place-items: center;
  font-style: normal;
  font-weight: 700;
  color: var(--g-ink-3);
  box-shadow: none;
}

.fx-caveat {
  display: flex;
  gap: 6px;
}

.fx-caveat .g-icon {
  margin-top: 2px;
}

.dpia {
  border-color: var(--g-danger-line);
}

.dpia-icon {
  display: grid;
  place-items: center;
  width: 34px;
  height: 34px;
  border-radius: 10px;
  background: var(--g-danger-soft);
  color: var(--g-danger);
}

.dpia-list {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
  gap: 10px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.dpia-list li {
  padding: 12px 14px;
  border-radius: 10px;
  background: var(--g-inset);
  box-shadow: inset 0 0 0 1px var(--g-line);
}

.dpia-item-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
}

.dpia-area {
  font-size: 11px;
  font-weight: 650;
  letter-spacing: 0.04em;
  text-transform: uppercase;
  color: var(--g-ink-3);
}

.dpia-topic {
  margin-top: 6px;
  font-size: 13.5px;
  font-weight: 620;
}

.dpia-tone {
  margin-top: 4px;
  font-size: 12.5px;
  color: var(--g-ink-2);
}
</style>
