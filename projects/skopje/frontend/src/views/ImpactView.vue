<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { GIcon, ProgressRing } from "@genai-cities/genie-ui";
import { computed, ref } from "vue";
import HeatScatter from "../components/HeatScatter.vue";
import { fmt, focusMunicipalityOnMap, municipalities, munName, selectedMunicipality, state, t, ui } from "../store.ts";
import { fill } from "../ui-copy.ts";

const UHI_MAX = 4.6;
const CANOPY_MAX = 40;

const sel = computed(() => selectedMunicipality.value);
const detail = ref<HTMLElement | null>(null);

function pick(id: string) {
  state.impactSelected = id;
  if (matchMedia("(max-width: 1180px)").matches) {
    requestAnimationFrame(() => detail.value?.scrollIntoView({ behavior: "smooth", block: "start" }));
  }
}

function tierTone(tier: string) {
  return tier === "critical" ? "danger" : tier === "high" ? "warn" : "neutral";
}

// Same thresholds the priority model uses: under 15% canopy is critical, under 22% is below the city norm.
function canopyTone(pct: number): "danger" | "warn" | "ok" {
  return pct < 15 ? "danger" : pct < 22 ? "warn" : "ok";
}

function tierLabel(tier: string) {
  return ui.value.tierLabels[tier] ?? tier;
}
</script>

<template>
  <div class="g-stack">
    <div class="g-page-head">
      <div>
        <h1 class="g-page-title">{{ ui.impactTitle }}</h1>
        <p class="g-page-desc">{{ ui.impactDesc }}</p>
      </div>
      <span class="g-tag g-tag--warn g-tag--mono g-tag--lg" :title="t.impact.syntheticBadge">
        <GIcon name="layers" :size="12" />{{ state.impact?.data_layer_badge ?? "synthetic_demo_layers" }}
      </span>
    </div>

    <div v-if="state.impact" class="g-callout g-callout--warn">
      <span class="g-callout-icon"><GIcon name="info" :size="16" /></span>
      <div class="g-callout-body">{{ ui.impactDisclaimer }}</div>
    </div>

    <div class="g-split" style="--aside: 380px">
      <div class="g-stack" style="--gap: 16px; min-width: 0">
        <section class="g-sheet">
          <header class="g-sheet-head">
            <div>
              <h2 class="g-sheet-title">{{ ui.rankTitle }}</h2>
              <p class="g-sheet-sub">{{ ui.rankSub }}</p>
            </div>
          </header>
          <div class="rank-cols" aria-hidden="true">
            <span />
            <span>{{ t.impact.colMunicipality }}</span>
            <span>{{ ui.rankColUhi }}</span>
            <span>{{ ui.rankColCanopy }}</span>
            <span class="rank-od-h"><GIcon name="clock" :size="11" /></span>
          </div>
          <ol class="rank" role="listbox" :aria-label="ui.rankTitle">
            <li v-for="(m, i) in municipalities" :key="m.municipality_id">
              <button
                type="button"
                role="option"
                class="row"
                :aria-selected="sel?.municipality_id === m.municipality_id"
                @click="pick(m.municipality_id)"
              >
                <span class="row-n">{{ i + 1 }}</span>
                <span class="row-name">
                  <strong class="g-truncate">{{ munName(m) }}</strong>
                  <span class="tier" :class="`is-${tierTone(m.priority_tier)}`">{{ tierLabel(m.priority_tier) }}</span>
                </span>
                <span class="bar-cell">
                  <span class="bar bar--heat" :class="`is-${tierTone(m.priority_tier)}`"><span :style="{ width: `${(m.uhi_delta_c / UHI_MAX) * 100}%` }" /></span>
                  <span class="bar-v">+{{ fmt(m.uhi_delta_c, 1) }}°</span>
                </span>
                <span class="bar-cell">
                  <span class="bar bar--canopy" :class="`is-${canopyTone(m.biotope_canopy_pct)}`"><span :style="{ width: `${(m.biotope_canopy_pct / CANOPY_MAX) * 100}%` }" /></span>
                  <span class="bar-v">{{ fmt(m.biotope_canopy_pct, 1) }}%</span>
                </span>
                <span class="row-od">
                  <span v-if="m.overdue_obligation_trees" class="od" :title="ui.overdueTrees">
                    <GIcon name="clock" :size="11" />{{ m.overdue_obligation_trees }}
                  </span>
                </span>
              </button>
            </li>
          </ol>
        </section>

        <section class="g-sheet">
          <header class="g-sheet-head">
            <div>
              <h2 class="g-sheet-title">{{ ui.scatterTitle }}</h2>
              <p class="g-sheet-sub">{{ ui.scatterSub }}</p>
            </div>
          </header>
          <div class="g-sheet-body"><HeatScatter /></div>
        </section>
      </div>

      <aside v-if="sel" ref="detail" class="g-sheet detail g-sticky">
        <header class="d-head">
          <div class="d-title">
            <span class="tier tier--lg" :class="`is-${tierTone(sel.priority_tier)}`">{{ tierLabel(sel.priority_tier) }}</span>
            <h2>{{ munName(sel) }}</h2>
            <p class="g-mono">{{ sel.municipality_id }} · {{ ui.priority }} {{ fmt(sel.priority_score, 1) }}</p>
          </div>
        </header>

        <div class="d-hero">
          <div class="d-heat">
            <span class="d-heat-label"><GIcon name="thermo" :size="13" />{{ t.impact.colUhi }}</span>
            <span class="d-heat-value">+{{ fmt(sel.uhi_delta_c, 1) }}<small>°C</small></span>
            <span class="d-heat-scale"><span :style="{ width: `${(sel.uhi_delta_c / UHI_MAX) * 100}%` }" /></span>
          </div>
          <div class="d-canopy">
            <ProgressRing
              :value="(sel.biotope_canopy_pct / CANOPY_MAX) * 100"
              :size="76"
              :stroke="7"
              :tone="canopyTone(sel.biotope_canopy_pct)"
              :label="`${fmt(sel.biotope_canopy_pct, 1)}% ${fill(ui.canopyTarget, { t: CANOPY_MAX })}`"
            >
              <span class="d-ring-v" :class="`is-${canopyTone(sel.biotope_canopy_pct)}`">{{ fmt(sel.biotope_canopy_pct, 1) }}<small>%</small></span>
            </ProgressRing>
            <span class="d-heat-label">{{ t.impact.colCanopy }}</span>
            <span class="d-target">{{ fill(ui.canopyTarget, { t: CANOPY_MAX }) }}</span>
          </div>
        </div>

        <dl class="d-kv">
          <div>
            <dt>{{ ui.impervious }}</dt>
            <dd>{{ sel.impervious_surface_pct !== undefined ? `${fmt(sel.impervious_surface_pct)}%` : "—" }}</dd>
          </div>
          <div>
            <dt>{{ ui.activeTrees }}</dt>
            <dd>{{ sel.active_cadastre_trees }}</dd>
          </div>
          <div>
            <dt>{{ ui.removedTrees }}</dt>
            <dd>{{ sel.removed_cadastre_trees }}</dd>
          </div>
          <div>
            <dt>{{ ui.unfulfilled }}</dt>
            <dd>{{ sel.unfulfilled_obligation_trees }}</dd>
          </div>
          <div :class="{ 'is-bad': sel.overdue_obligation_trees }">
            <dt>{{ ui.overdueTrees }}</dt>
            <dd>{{ sel.overdue_obligation_trees }}</dd>
          </div>
          <div v-if="sel.verified_replacement_trees !== undefined">
            <dt>{{ ui.verifiedReplacement }}</dt>
            <dd>{{ sel.verified_replacement_trees }}</dd>
          </div>
        </dl>

        <div class="d-why">
          <div class="g-eyebrow">{{ ui.flagsWhy }}</div>
          <div v-if="sel.flag_reasons.length" class="d-reasons">
            <span v-for="r in sel.flag_reasons" :key="r" class="g-tag g-tag--danger">{{ ui.reasonLabels[r] ?? r }}</span>
          </div>
          <p v-else class="d-none">—</p>
        </div>

        <footer class="g-sheet-foot">
          <button type="button" class="g-btn g-btn--block" :disabled="!sel.centroid" @click="focusMunicipalityOnMap(sel)">
            <GIcon name="map" :size="14" />{{ ui.focusOnMap }}
          </button>
        </footer>
      </aside>
    </div>
  </div>
</template>

<style scoped>
.rank {
  margin: 0;
  padding: 0 6px 6px;
  list-style: none;
}

.rank-cols,
.row {
  display: grid;
  grid-template-columns: 22px minmax(176px, 1.6fr) minmax(0, 1fr) minmax(0, 1fr) 40px;
  gap: 12px;
}

.rank-cols {
  align-items: center;
  margin: 0 6px;
  padding: 10px 10px 6px;
  font-size: 10.5px;
  font-weight: 650;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  color: var(--g-ink-3);
}

.rank-cols span {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.rank-od-h {
  display: flex;
  justify-content: flex-end;
  color: var(--g-danger);
}

.row {
  align-items: center;
  width: 100%;
  padding: 9px 10px;
  border: 0;
  border-radius: 10px;
  background: transparent;
  text-align: left;
  cursor: pointer;
  transition: background 0.12s;
}

.row:hover {
  background: var(--g-inset);
}

.row[aria-selected="true"] {
  background: var(--g-accent-soft);
  box-shadow: inset 0 0 0 1px var(--g-accent-line);
}

.row-n {
  font-family: var(--g-mono);
  font-size: 11.5px;
  color: var(--g-ink-4);
  text-align: right;
}

.row-name {
  display: flex;
  align-items: center;
  gap: 7px;
  min-width: 0;
}

.row-name strong {
  font-size: 13.5px;
  font-weight: 640;
  color: var(--g-ink);
}

.tier {
  flex: none;
  padding: 1px 6px;
  border-radius: 5px;
  background: var(--g-inset-2);
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.05em;
  text-transform: uppercase;
  color: var(--g-ink-3);
}

.tier.is-danger {
  background: var(--g-danger-soft);
  color: var(--g-danger);
}

.tier.is-warn {
  background: var(--g-warn-soft);
  color: var(--g-warn);
}

.tier--lg {
  align-self: flex-start;
  font-size: 10.5px;
}

.bar-cell {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}

.bar {
  flex: 1;
  height: 5px;
  border-radius: 99px;
  background: var(--g-inset-2);
  overflow: hidden;
}

.bar span {
  display: block;
  height: 100%;
  border-radius: inherit;
}

/* Quiet-until-problem salience: moderate heat stays calm grey-warm; high/critical municipalities light up. */
.bar--heat span {
  background: var(--g-ink-4);
}

.bar--heat.is-warn span {
  background: var(--g-warn-bar);
}

.bar--heat.is-danger span {
  background: var(--g-heat);
}

.bar--canopy span {
  background: color-mix(in srgb, var(--g-ok) 68%, transparent);
}

.bar--canopy.is-warn span {
  background: var(--g-warn-bar);
}

.bar--canopy.is-danger span {
  background: var(--g-danger);
}

.bar-v {
  flex: none;
  width: 42px;
  font-family: var(--g-mono);
  font-size: 11.5px;
  color: var(--g-ink-2);
  text-align: right;
}

.row-od {
  display: flex;
  justify-content: flex-end;
}

.od {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  padding: 1px 6px;
  border-radius: 999px;
  background: var(--g-danger-soft);
  color: var(--g-danger);
  font-size: 11px;
  font-weight: 700;
}

.detail {
  display: flex;
  flex-direction: column;
  overflow: hidden;
  scroll-margin-top: 128px;
}

.d-head {
  padding: 18px 18px 6px;
}

.d-title {
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.d-title h2 {
  font-family: var(--g-font-display);
  font-size: 26px;
  font-weight: 680;
  letter-spacing: -0.02em;
  color: var(--g-ink);
}

.d-title p {
  font-size: 11.5px;
  color: var(--g-ink-3);
}

.d-hero {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: 16px;
  align-items: center;
  margin: 10px 18px;
  padding: 14px;
  border-radius: 12px;
  background:
    linear-gradient(135deg, var(--g-heat-soft), transparent 60%),
    var(--g-inset);
  box-shadow: inset 0 0 0 1px var(--g-heat-line);
}

.d-heat {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.d-heat-label {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 10.5px;
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: var(--g-ink-3);
}

.d-heat-value {
  font-family: var(--g-font-display);
  font-size: 38px;
  font-weight: 700;
  letter-spacing: -0.03em;
  line-height: 1;
  color: var(--g-heat-strong);
  font-variant-numeric: tabular-nums;
}

.d-heat-value small {
  margin-left: 2px;
  font-size: 0.45em;
  font-weight: 650;
}

.d-heat-scale {
  height: 6px;
  border-radius: 6px;
  background: var(--g-heat-soft);
  overflow: hidden;
}

.d-heat-scale span {
  display: block;
  height: 100%;
  border-radius: inherit;
  background: var(--g-heat);
}

.d-canopy {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
}

.d-ring-v {
  font-size: 16px;
  font-weight: 700;
  color: var(--g-ink);
  font-variant-numeric: tabular-nums;
}

.d-ring-v small {
  font-size: 0.65em;
  color: var(--g-ink-3);
}

.d-ring-v.is-danger {
  color: var(--g-danger);
}

.d-ring-v.is-warn {
  color: var(--g-warn);
}

.d-target {
  font-size: 11px;
  color: var(--g-ink-3);
  white-space: nowrap;
}

.d-kv {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 1px;
  margin: 6px 18px 0;
  border-radius: 10px;
  background: var(--g-line);
  overflow: hidden;
  box-shadow: 0 0 0 1px var(--g-line);
}

.d-kv > div {
  padding: 9px 11px;
  background: var(--g-sheet);
}

.d-kv dt {
  font-size: 11px;
  color: var(--g-ink-3);
}

.d-kv dd {
  margin: 2px 0 0;
  font-size: 17px;
  font-weight: 680;
  color: var(--g-ink);
  font-variant-numeric: tabular-nums;
}

.d-kv .is-bad dd {
  color: var(--g-danger);
}

.d-why {
  padding: 14px 18px;
}

.d-reasons {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
  margin-top: 7px;
}

.d-none {
  margin-top: 4px;
  color: var(--g-ink-3);
}

@media (max-width: 640px) {
  .rank-cols {
    display: none;
  }

  .row {
    grid-template-columns: 18px minmax(0, 1fr) minmax(0, 1fr) auto;
    gap: 6px 10px;
  }

  .row-name {
    grid-column: 2 / 4;
  }

  .row-od {
    grid-column: 4;
    grid-row: 1;
  }

  .bar-cell:nth-of-type(3) {
    grid-column: 2;
  }

  .d-title h2 {
    font-size: 22px;
  }
}
</style>
