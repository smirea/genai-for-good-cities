<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { EmptyState, GIcon, SegmentedControl } from "@genai-cities/genie-ui";
import { computed, nextTick, ref } from "vue";
import FlagInspector from "../components/FlagInspector.vue";
import { fill } from "../ui-copy.ts";
import {
  DEFAULT_THRESHOLDS,
  evaluateFlags,
  flagHeadline,
  flagIcon,
  flagLocationShort,
  flagTone,
  isPlanner,
  previewOnly,
  state,
  t,
  ui,
} from "../store.ts";

const showThresholds = ref(false);
const filter = ref<"all" | "route" | "neighborhood">("all");
const detail = ref<HTMLElement | null>(null);

const filterOptions = computed(() => [
  { value: "all", label: `${ui.value.filterAll} · ${state.flags.length}` },
  { value: "route", label: `${ui.value.filterRoutes} · ${state.flags.filter((f) => f.location_type === "route").length}` },
  { value: "neighborhood", label: `${ui.value.filterAreas} · ${state.flags.filter((f) => f.location_type === "neighborhood").length}` },
]);

const visible = computed(() => state.flags.filter((f) => filter.value === "all" || f.location_type === filter.value));
const snapshotOptions = computed(() => state.snapshots.map((s) => ({ value: s.snapshot_id, label: s.snapshot_id, title: s.period_label })));

const fields = computed(() => [
  { key: "max_headway_variance_pct", label: t.value.flags.maxHeadwayVar, step: 1 },
  { key: "max_peak_delay_min", label: t.value.flags.maxPeakDelay, step: 0.5 },
  { key: "min_route_complaints_30d", label: t.value.flags.minRouteComplaints, step: 1 },
  { key: "max_gps_age_hours", label: t.value.flags.maxGpsAge, step: 1 },
  { key: "min_gps_coverage_pct", label: ui.value.minGpsCoverage, step: 5 },
  { key: "catchment_walk_radius_m", label: t.value.flags.walkCatchment, step: 50 },
  { key: "min_edge_complaints_30d", label: t.value.flags.minEdgeComplaints, step: 1 },
] as const);

const changed = computed(() => fields.value.filter((f) => state.thresholds[f.key] !== DEFAULT_THRESHOLDS[f.key]).length);
const previewDiffers = computed(() => state.previewCount !== null && state.previewCount !== state.flags.length);

async function select(id: string) {
  state.selectedFlagId = id;
  if (window.matchMedia("(max-width: 1180px)").matches) {
    await nextTick();
    detail.value?.scrollIntoView({ behavior: "smooth", block: "start" });
  }
}

function resetThresholds() {
  Object.assign(state.thresholds, DEFAULT_THRESHOLDS);
}
</script>

<template>
  <div class="g-stack">
    <div class="g-page-head">
      <div>
        <h1 class="g-page-title">{{ ui.flagsTitle }}</h1>
        <p class="g-page-desc">{{ ui.flagsDesc }}</p>
      </div>
      <SegmentedControl v-model="state.snapshotId" :options="snapshotOptions" :aria-label="t.flags.snapshotLabel" size="sm" />
    </div>

    <section class="g-sheet tb" :data-open="showThresholds">
      <div class="tb-bar">
        <span class="tb-icon"><GIcon name="sliders" :size="16" /></span>
        <div class="tb-text">
          <div class="tb-title">
            {{ ui.thresholdProfile }} <code>{{ state.thresholds.threshold_profile_version }}</code>
            <span class="g-tag g-tag--warn">{{ ui.placeholderTag }}</span>
            <span v-if="changed" class="g-tag g-tag--accent">{{ fill(ui.modifiedCount, { n: changed }) }}</span>
          </div>
          <p class="tb-sub">{{ t.flags.placeholderWarning }}</p>
          <p class="tb-count" aria-live="polite">
            <span class="g-num">{{ fill(ui.flagsNow, { n: state.flags.length }) }}</span>
            <template v-if="changed && (previewDiffers || state.previewBusy)">
              <GIcon name="arrow-right" :size="12" />
              <span class="g-num tb-count-next" :class="{ 'is-busy': state.previewBusy }">
                {{ fill(ui.flagsPreviewed, { n: state.previewCount ?? "…" }) }}
              </span>
            </template>
          </p>
        </div>
        <div class="tb-actions">
          <button type="button" class="g-btn g-btn--sm g-btn--ghost" :aria-expanded="showThresholds" @click="showThresholds = !showThresholds">
            <GIcon :name="showThresholds ? 'chevron-up' : 'sliders'" :size="14" />
            <span>{{ showThresholds ? ui.hideThresholds : ui.editThresholds }}</span>
          </button>
          <button v-if="changed" type="button" class="g-btn g-btn--sm" @click="resetThresholds">
            <GIcon name="refresh" :size="13" />{{ ui.reset }}
          </button>
          <button type="button" class="g-btn g-btn--primary" :disabled="state.evaluating" @click="evaluateFlags">
            <span v-if="state.evaluating" class="g-spin" /><GIcon v-else :name="isPlanner ? 'refresh' : 'eye'" :size="15" />
            {{ state.evaluating ? t.flags.evaluating : isPlanner ? ui.runPersist : ui.runPreview }}
          </button>
        </div>
      </div>
      <Transition name="g-fade">
        <div v-if="showThresholds" class="tb-grid">
          <label v-for="f in fields" :key="f.key" class="g-field" :class="{ 'is-changed': state.thresholds[f.key] !== DEFAULT_THRESHOLDS[f.key] }">
            <span class="g-label">{{ f.label }}</span>
            <input v-model.number="state.thresholds[f.key]" class="g-input g-num" type="number" :step="f.step" min="0" />
            <span class="g-hint g-mono">{{ ui.defaultLabel }} {{ DEFAULT_THRESHOLDS[f.key] }}</span>
          </label>
        </div>
      </Transition>
    </section>

    <div v-if="previewOnly" class="g-callout g-callout--accent" role="status">
      <span class="g-callout-icon"><GIcon name="eye" :size="16" /></span>
      <div class="g-callout-body">{{ t.flags.previewBanner }}</div>
    </div>

    <div class="g-split g-split--left" style="--aside: 380px">
      <section class="g-sheet fl">
        <header class="fl-head">
          <SegmentedControl v-model="filter" :options="filterOptions" size="sm" block :aria-label="ui.filterAll" />
        </header>
        <div v-if="state.flagsLoading && !state.flags.length" class="fl-loading">
          <span v-for="n in 5" :key="n" class="g-skel" style="height: 54px" />
        </div>
        <EmptyState v-else-if="!visible.length" icon="flag" :title="ui.noFlagsTitle" :body="ui.noFlagsBody" />
        <ul v-else class="fl-list" role="listbox" :aria-label="t.tabs.flags">
          <li v-for="f in visible" :key="f.flag_id">
            <button
              type="button"
              role="option"
              class="fl-item"
              :data-tone="flagTone(f.flag_type)"
              :aria-selected="f.flag_id === state.selectedFlagId"
              @click="select(f.flag_id)"
            >
              <span class="fl-icon"><GIcon :name="flagIcon(f.flag_type)" :size="15" /></span>
              <span class="fl-body">
                <span class="fl-type">{{ t.flags.flagTypes[f.flag_type] ?? f.flag_type }}</span>
                <span class="fl-loc g-truncate">{{ flagLocationShort(f) }}</span>
              </span>
              <span class="fl-side">
                <span class="fl-metric g-num">{{ flagHeadline(f) }}</span>
                <span class="fl-status" :class="{ 'is-done': f.disposition }">
                  {{ f.disposition ? t.flags.statuses[f.disposition.status] ?? f.disposition.status : ui.pending }}
                </span>
              </span>
            </button>
          </li>
        </ul>
      </section>
      <div ref="detail" class="g-sticky fl-detail">
        <FlagInspector />
      </div>
    </div>
  </div>
</template>

<style scoped>
.tb-bar {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 14px 12px 16px;
}

.tb-icon {
  flex: none;
  display: grid;
  place-items: center;
  width: 32px;
  height: 32px;
  border-radius: 9px;
  background: var(--g-warn-soft);
  color: var(--g-warn);
  box-shadow: inset 0 0 0 1px var(--g-warn-line);
}

.tb-text {
  flex: 1;
  min-width: 0;
}

.tb-title {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px 8px;
  font-size: 13.5px;
  font-weight: 640;
}

.tb-title code {
  font-size: 12px;
  color: var(--g-ink-2);
}

.tb-sub {
  margin-top: 3px;
  font-size: 12px;
  color: var(--g-ink-3);
}

.tb-actions {
  display: flex;
  align-items: center;
  gap: 6px;
  flex: none;
}

.tb-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(190px, 1fr));
  align-items: end;
  gap: 14px 16px;
  padding: 16px;
  border-top: 1px solid var(--g-line);
  background: var(--g-inset);
  border-radius: 0 0 var(--g-r) var(--g-r);
}

.tb-count {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 4px 8px;
  margin-top: 6px;
  font-size: 12px;
  font-weight: 600;
  color: var(--g-ink-2);
}

.tb-count-next {
  color: var(--g-accent-ink);
}

.tb-count-next.is-busy {
  opacity: 0.55;
}

.g-field.is-changed .g-input {
  border-color: var(--g-accent-line);
  box-shadow: 0 0 0 3px var(--g-accent-soft);
}

.fl {
  overflow: hidden;
}

.fl-head {
  padding: 10px;
  border-bottom: 1px solid var(--g-line);
}

.fl-loading {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 10px;
}

.fl-list {
  display: flex;
  flex-direction: column;
  gap: 2px;
  margin: 0;
  padding: 6px;
  list-style: none;
}

.fl-item {
  --tone: var(--g-accent);
  --tone-soft: var(--g-accent-soft);
  position: relative;
  display: flex;
  align-items: center;
  gap: 11px;
  width: 100%;
  padding: 10px 10px 10px 12px;
  border: 1px solid transparent;
  border-radius: 10px;
  background: transparent;
  text-align: left;
  cursor: pointer;
  transition: background 0.15s, border-color 0.15s, box-shadow 0.15s;
}

.fl-item[data-tone="danger"] {
  --tone: var(--g-danger);
  --tone-soft: var(--g-danger-soft);
}

.fl-item[data-tone="warn"] {
  --tone: var(--g-warn);
  --tone-soft: var(--g-warn-soft);
}

.fl-item:hover {
  background: var(--g-inset);
}

.fl-item[aria-selected="true"] {
  background: var(--g-sheet);
  border-color: var(--g-line-2);
  box-shadow: var(--g-shadow-sm);
}

.fl-item[aria-selected="true"]::before {
  content: "";
  position: absolute;
  left: -1px;
  top: 10px;
  bottom: 10px;
  width: 3px;
  border-radius: 0 3px 3px 0;
  background: var(--tone);
}

.fl-icon {
  flex: none;
  display: grid;
  place-items: center;
  width: 30px;
  height: 30px;
  border-radius: 9px;
  color: var(--tone);
  background: var(--tone-soft);
}

.fl-body {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
}

.fl-type {
  font-size: 11px;
  font-weight: 650;
  letter-spacing: 0.02em;
  color: var(--tone);
}

.fl-loc {
  font-size: 13.5px;
  font-weight: 600;
  color: var(--g-ink);
}

.fl-side {
  flex: none;
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 2px;
}

.fl-metric {
  font-size: 13px;
  font-weight: 680;
}

.fl-status {
  font-size: 10.5px;
  font-weight: 600;
  color: var(--g-ink-3);
}

.fl-status.is-done {
  color: var(--g-ok);
}

@media (max-width: 640px) {
  .tb-bar {
    flex-wrap: wrap;
  }
  .tb-actions {
    width: 100%;
    flex-wrap: wrap;
  }
  .tb-actions .g-btn--primary {
    margin-left: auto;
  }
}
</style>
