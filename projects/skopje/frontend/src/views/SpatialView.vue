<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { GenieChatPanel, GIcon, SegmentedControl, type SegValue } from "@genai-cities/genie-ui";
import { computed, nextTick, onMounted, ref } from "vue";
import SpatialMap from "../components/SpatialMap.vue";
import {
  askAboutSite,
  client,
  fmt,
  fmtDate,
  PRESETS,
  RADIUS_STEPS,
  registerChatSender,
  runSpatial,
  setPoint,
  shortStatus,
  state,
  t,
  ui,
  zoneTypeLabel,
} from "../store.ts";

const chat = ref<InstanceType<typeof GenieChatPanel> | null>(null);
const chatAnchor = ref<HTMLElement | null>(null);

const labels = computed(() => ({ ...t.value.chatLabels, ...ui.value.chatExtra }));
const radiusOptions = computed(() => RADIUS_STEPS.map((r) => ({ value: r, label: r >= 1000 ? `${r / 1000} km` : `${r} m` })));
const result = computed(() => state.spatial.result);
const activePreset = computed(
  () => PRESETS.find((p) => Math.abs(p.lon - state.spatial.lon) < 1e-4 && Math.abs(p.lat - state.spatial.lat) < 1e-4)?.id ?? null,
);

const stats = computed(() => {
  const s = result.value?.summary;
  const planned = s?.planned_obligation_trees_within_radius ?? 0;
  return [
    { key: "active", label: ui.value.activeTrees, value: s?.active_trees_within_radius ?? 0, tone: "plain" },
    { key: "removed", label: ui.value.removedTrees, value: s?.removed_trees_within_radius ?? 0, tone: "plain" },
    { key: "zones", label: ui.value.zonesNear, value: s?.green_zones_within_radius ?? 0, tone: "plain" },
    { key: "planned", label: ui.value.unverifiedPlanned, value: planned, tone: planned > 0 ? "warn" : "plain" },
  ];
});

function setRadius(value: SegValue) {
  state.spatial.radius = Number(value);
  void runSpatial();
}

function isCounted(id: string) {
  return state.obligations.find((o) => o.obligation_id === id)?.counted_in_official_cadastre ?? false;
}

function distance(m: number) {
  return m >= 1000 ? `${fmt(m / 1000, 2)} km` : `${fmt(m)} m`;
}

async function ask() {
  chatAnchor.value?.scrollIntoView({ behavior: "smooth", block: "start" });
  await nextTick();
  await askAboutSite();
}

onMounted(() => {
  registerChatSender((text) => chat.value?.sendPrompt(text));
});
</script>

<template>
  <div class="g-stack">
    <div class="g-page-head">
      <div>
        <h1 class="g-page-title">{{ ui.spatialTitle }}</h1>
        <p class="g-page-desc">{{ ui.spatialDesc }}</p>
      </div>
    </div>

    <div class="g-split map-split" style="--aside: 340px">
      <section class="g-sheet map-sheet">
        <div class="toolbar">
          <div class="presets" role="group" :aria-label="ui.presetsLabel">
            <span class="g-eyebrow">{{ ui.presetsLabel }}</span>
            <button
              v-for="p in PRESETS"
              :key="p.id"
              type="button"
              class="g-chip"
              :aria-pressed="activePreset === p.id"
              @click="setPoint(p.lon, p.lat)"
            >
              <GIcon name="pin" :size="12" />{{ p.label[state.locale] }}
            </button>
          </div>
          <div class="toolbar-right">
            <SegmentedControl
              :model-value="state.spatial.radius"
              :options="radiusOptions"
              :aria-label="ui.radius"
              size="sm"
              @update:model-value="setRadius"
            />
            <SegmentedControl
              v-model="state.spatial.zoom"
              :options="[
                { value: 'site', label: ui.zoomSite },
                { value: 'city', label: ui.zoomCity },
              ]"
              :aria-label="ui.zoomLabel"
              size="sm"
            />
            <label class="heat-toggle" :title="ui.impactTitle">
              <input v-model="state.spatial.heat" type="checkbox" class="g-switch" />
              <GIcon name="thermo" :size="13" /><span>UHI</span>
            </label>
          </div>
        </div>

        <div class="map-box">
          <SpatialMap />
          <div v-if="state.spatial.busy" class="map-busy"><span class="g-spin" /></div>
          <p class="map-hint g-hide-sm"><GIcon name="crosshair" :size="12" />{{ ui.mapHint }}</p>
        </div>

        <div class="map-foot">
          <ul class="legend" :aria-label="t.query.mapLegend">
            <li><span class="lg lg-tree" />{{ ui.legend.active }}</li>
            <li><span class="lg lg-removed" />{{ ui.legend.removed }}</li>
            <li><span class="lg lg-zone" />{{ ui.legend.zone }}</li>
            <li><span class="lg lg-obl" />{{ ui.legend.obligation }}</li>
            <li><span class="lg lg-counted" />{{ ui.legend.counted }}</li>
            <li><span class="lg lg-radius" />{{ ui.legend.radius }}</li>
            <li v-if="state.spatial.heat"><span class="lg lg-uhi" />{{ ui.legend.uhi }}</li>
          </ul>
          <form class="coords" @submit.prevent="runSpatial">
            <span class="g-eyebrow">{{ ui.coordinates }}</span>
            <label class="coord">
              <span>lon</span>
              <input v-model.number="state.spatial.lon" class="g-input g-input--sm g-input--mono" type="number" step="0.0001" :aria-label="t.query.lonLabel" />
            </label>
            <label class="coord">
              <span>lat</span>
              <input v-model.number="state.spatial.lat" class="g-input g-input--sm g-input--mono" type="number" step="0.0001" :aria-label="t.query.latLabel" />
            </label>
            <button type="submit" class="g-btn g-btn--sm" :disabled="state.spatial.busy" :title="t.query.runRadiusBtn">
              <GIcon name="search" :size="13" /><span class="g-hide-sm">{{ t.query.runRadiusBtn }}</span>
            </button>
          </form>
        </div>
      </section>

      <section class="g-sheet results">
        <header class="g-sheet-head">
          <div>
            <h2 class="g-sheet-title">{{ ui.resultsTitle }}</h2>
            <p class="g-sheet-sub g-mono">
              {{ distance(state.spatial.radius) }} · {{ result?.query.metric_crs ?? "EPSG:32634" }}
            </p>
          </div>
        </header>

        <div class="g-stat-grid res-stats" style="--stat-min: 120px">
          <div v-for="s in stats" :key="s.key" class="g-stat" :class="`is-${s.tone}`">
            <span class="g-stat-label">{{ s.label }}</span>
            <span class="g-stat-value">{{ s.value }}</span>
          </div>
        </div>

        <div class="res-body">
          <p v-if="result && !result.cadastre_trees.length && !result.green_zones.length && !result.obligations.length" class="res-empty">
            {{ ui.resultsEmpty }}
          </p>

          <div v-if="result?.green_zones.length" class="res-group">
            <h3 class="g-eyebrow">{{ ui.zonesNear }}</h3>
            <ul>
              <li v-for="z in result.green_zones" :key="z.zone_id" class="res-row">
                <span class="res-dot is-zone" />
                <span class="res-main">
                  <strong class="g-truncate">{{ z.name }}</strong>
                  <small>{{ zoneTypeLabel(z.zone_type) }}</small>
                </span>
                <span class="res-dist" :class="{ 'is-in': z.inside_zone }">{{ z.inside_zone ? ui.inside : distance(z.distance_m) }}</span>
              </li>
            </ul>
          </div>

          <div v-if="result?.obligations.length" class="res-group">
            <h3 class="g-eyebrow">{{ ui.oblNear }}</h3>
            <ul>
              <li v-for="o in result.obligations" :key="o.obligation_id" class="res-row">
                <span class="res-dot is-obl" :class="{ 'is-counted': isCounted(o.obligation_id) }" />
                <span class="res-main">
                  <strong class="g-truncate">{{ o.required_trees }} × <em>{{ o.species_canonical }}</em></strong>
                  <small class="g-mono g-truncate">{{ o.permit_no }} · {{ shortStatus(o.status) }}</small>
                  <small class="res-due"><GIcon name="calendar" :size="11" />{{ fmtDate(o.due_date) }}</small>
                </span>
                <span class="res-dist">{{ distance(o.distance_m) }}</span>
              </li>
            </ul>
          </div>

          <div v-if="result?.cadastre_trees.length" class="res-group">
            <h3 class="g-eyebrow">{{ ui.treesNear }}</h3>
            <ul>
              <li v-for="tr in result.cadastre_trees" :key="tr.tree_id" class="res-row">
                <span class="res-dot" :class="tr.status === 'active' ? 'is-tree' : 'is-removed'" />
                <span class="res-main">
                  <strong class="g-truncate"><em>{{ tr.species_canonical }}</em></strong>
                  <small class="g-mono g-truncate">
                    {{ tr.tree_id }} · DBH {{ fmt(tr.dbh_cm) }} cm<template v-if="tr.status !== 'active'"> · {{ ui.removed }}</template>
                  </small>
                </span>
                <span class="res-dist">{{ distance(tr.distance_m) }}</span>
              </li>
            </ul>
          </div>
        </div>

        <footer class="g-sheet-foot">
          <button type="button" class="g-btn g-btn--primary g-btn--block" :disabled="!result" @click="ask">
            <GIcon name="spark" :size="15" />{{ t.query.askAboutSiteBtn }}
          </button>
        </footer>
      </section>
    </div>

    <div ref="chatAnchor" class="chat-anchor">
      <GenieChatPanel
        ref="chat"
        :client="client"
        :language="state.locale"
        :category-labels="['review_status_approved']"
        :sticky-graphs="['OKF_skopje_v1']"
        :placeholder="t.query.chatPlaceholder"
        :suggested-prompts="t.query.suggestedPrompts"
        :footer-note="t.query.chatFooter"
        :labels="labels"
        title="GENIE.AI"
        :subtitle="ui.chatSub"
      >
        <template #context>
          <span class="g-tag g-tag--ok g-tag--mono"><GIcon name="shield-check" :size="12" />review_status_approved</span>
        </template>
      </GenieChatPanel>
    </div>
  </div>
</template>

<style scoped>
.map-sheet {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 12px 14px;
  border-bottom: 1px solid var(--g-line);
}

.presets {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
}

.presets .g-eyebrow {
  margin-right: 2px;
}

.toolbar-right {
  display: flex;
  align-items: center;
  gap: 10px;
}

.heat-toggle {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  font-weight: 650;
  color: var(--g-ink-2);
  cursor: pointer;
}

.map-box {
  position: relative;
  padding: 12px 14px 0;
}

.map-busy {
  position: absolute;
  top: 24px;
  left: 26px;
  display: grid;
  place-items: center;
  width: 30px;
  height: 30px;
  border-radius: 8px;
  background: var(--g-map-overlay-bg);
  box-shadow: 0 0 0 1px var(--g-map-overlay-line), var(--g-shadow-xs);
}

.map-hint {
  position: absolute;
  top: 24px;
  left: 50%;
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 4px 10px;
  border-radius: 999px;
  background: var(--g-map-overlay-bg);
  box-shadow: 0 0 0 1px var(--g-map-overlay-line), var(--g-shadow-xs);
  font-size: 11.5px;
  color: var(--g-map-overlay-ink);
  transform: translateX(-50%);
  pointer-events: none;
  white-space: nowrap;
}

.map-foot {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 10px 16px;
  padding: 10px 14px 14px;
}

.legend {
  display: flex;
  flex-wrap: wrap;
  gap: 4px 12px;
  margin: 0;
  padding: 0;
  list-style: none;
  font-size: 11.5px;
  color: var(--g-ink-3);
}

.legend li {
  display: inline-flex;
  align-items: center;
  gap: 5px;
}

.lg {
  display: inline-block;
  width: 10px;
  height: 10px;
  border-radius: 50%;
}

.lg-tree {
  background: var(--g-map-tree);
}

.lg-removed {
  background: var(--g-map-removed);
}

.lg-zone {
  border-radius: 3px;
  background: repeating-linear-gradient(45deg, var(--g-map-zone-hatch) 0 2px, var(--g-map-zone-fill) 2px 5px);
  box-shadow: inset 0 0 0 1px var(--g-map-zone-stroke);
}

.lg-obl,
.lg-counted {
  width: 9px;
  height: 9px;
  border-radius: 2px;
  background: var(--g-map-obl);
  transform: rotate(45deg);
}

.lg-counted {
  background: var(--g-map-counted);
}

.lg-radius {
  border: 1.5px dashed var(--g-accent);
  background: color-mix(in srgb, var(--g-accent) 10%, transparent);
}

.lg-uhi {
  background: radial-gradient(circle, rgba(249, 115, 22, 0.72), rgba(249, 115, 22, 0.14));
}

.coords {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
}

.coord {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-family: var(--g-mono);
  font-size: 11px;
  color: var(--g-ink-3);
}

.coord .g-input {
  width: 92px;
}

.results {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.res-stats {
  border-radius: 0;
  border-bottom: 1px solid var(--g-line);
}

.res-stats .g-stat-value {
  font-size: 20px;
}

.g-stat.is-warn .g-stat-value {
  color: var(--g-warn);
}

.res-body {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 14px;
  min-height: 0;
  max-height: 440px;
  padding: 12px 14px;
  overflow-y: auto;
}

.res-due {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  white-space: nowrap;
}

@media (min-width: 1181px) {
  .map-split {
    align-items: stretch;
  }

  /* The map sheet sets the row height; results scroll inside it so the chat stays near the fold. */
  .results {
    height: 0;
    min-height: 100%;
  }

  .res-body {
    max-height: none;
  }
}

.res-empty {
  font-size: 13px;
  color: var(--g-ink-3);
}

.res-group ul {
  margin: 6px 0 0;
  padding: 0;
  list-style: none;
}

.res-row {
  display: flex;
  align-items: center;
  gap: 9px;
  padding: 7px 0;
  border-bottom: 1px solid var(--g-line);
}

.res-row:last-child {
  border-bottom: 0;
}

.res-dot {
  flex: none;
  width: 9px;
  height: 9px;
  border-radius: 50%;
}

.res-dot.is-tree {
  background: var(--g-map-tree);
}

.res-dot.is-removed {
  background: var(--g-map-removed);
}

.res-dot.is-zone {
  border-radius: 3px;
  background: var(--g-map-zone-fill);
  box-shadow: inset 0 0 0 1px var(--g-map-zone-stroke);
}

.res-dot.is-obl {
  border-radius: 2px;
  background: var(--g-map-obl);
  transform: rotate(45deg) scale(0.9);
}

.res-dot.is-obl.is-counted {
  background: var(--g-map-counted);
}

.res-main {
  display: flex;
  flex: 1;
  flex-direction: column;
  min-width: 0;
}

.res-main strong {
  font-size: 13px;
  font-weight: 600;
  color: var(--g-ink);
}

.res-main small {
  font-size: 11px;
  color: var(--g-ink-3);
}

.res-dist {
  flex: none;
  font-family: var(--g-mono);
  font-size: 11.5px;
  color: var(--g-ink-2);
}

.res-dist.is-in {
  padding: 1px 6px;
  border-radius: 5px;
  background: var(--g-ok-soft);
  color: var(--g-ok);
  font-family: inherit;
  font-weight: 650;
}

.chat-anchor {
  scroll-margin-top: calc(var(--g-topbar-h) + 16px);
}

@media (max-width: 640px) {
  .toolbar,
  .map-foot {
    padding-inline: 12px;
  }

  .map-box {
    padding: 10px 10px 0;
  }

  .toolbar-right {
    flex-wrap: wrap;
    width: 100%;
    gap: 8px 10px;
  }

  .coords {
    width: 100%;
  }

  .coords .g-eyebrow {
    width: 100%;
  }

  .coord {
    flex: 1;
    min-width: 0;
  }

  .coord .g-input {
    width: 100%;
    min-width: 0;
  }
}
</style>
