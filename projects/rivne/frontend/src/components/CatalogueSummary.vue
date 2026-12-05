<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { GIcon, ThresholdMeter } from "@genai-cities/genie-ui";
import { computed } from "vue";
import { fmt, localized, state, ui } from "../store.ts";
import { fill } from "../ui-copy.ts";

const props = withDefaults(defineProps<{ compact?: boolean }>(), { compact: false });

const cat = computed(() => state.catalogue);
const tariffs = computed(() => cat.value?.conversions_and_tariffs.tariffs_uah ?? null);

const gap = computed(() => {
  const tf = tariffs.value;
  if (!tf || tf.district_heating_actual_municipal_cost_per_gcal <= 0) return null;
  const regulatedPct = (tf.district_heating_regulated_per_gcal / tf.district_heating_actual_municipal_cost_per_gcal) * 100;
  return { regulatedPct, subsidyPct: 100 - regulatedPct };
});
</script>

<template>
  <section v-if="cat && tariffs" class="g-sheet cs">
    <header class="g-sheet-head">
      <div>
        <h2 class="g-sheet-title">{{ ui.catalogueTitle }}</h2>
        <p class="g-sheet-sub g-mono">{{ cat.catalogue_version }}</p>
      </div>
      <span class="g-tag" :class="cat.stale_warning ? 'g-tag--danger' : 'g-tag--ok'">
        <GIcon :name="cat.stale_warning ? 'alert' : 'check'" :size="11" />{{ cat.stale_warning ? ui.catalogueStaleTag : ui.catalogueFresh }}
      </span>
    </header>
    <div class="g-sheet-section">
      <ThresholdMeter
        :label="`${cat.effective_date} → ${cat.as_of}`"
        :value="cat.age_days"
        :threshold="cat.staleness_threshold_days ?? 180"
        :max="Math.max(cat.staleness_threshold_days ?? 180, cat.age_days) * 1.15"
        :unit="state.locale === 'uk' ? ' дн.' : ' d'"
        :digits="0"
        direction="max"
        :threshold-label="fill(ui.catalogueAge, { days: cat.age_days, max: cat.staleness_threshold_days ?? 180 })"
      />
      <p v-if="cat.staleness_notice" class="cs-stale">{{ localized(cat.staleness_notice, cat.staleness_notice_uk) }}</p>
      <p class="cs-status"><GIcon name="clock" :size="12" />{{ ui.draftStatus }}</p>
    </div>

    <div class="g-sheet-section">
      <div class="g-eyebrow">{{ ui.tariffsTitle }}</div>
      <div v-if="gap" class="cs-gap">
        <div class="cs-gap-bar" role="img" :aria-label="fill(ui.tariffGap, { pct: fmt(gap.subsidyPct, 0) })">
          <span class="cs-gap-reg" :style="{ width: `${gap.regulatedPct}%` }">{{ fmt(tariffs.district_heating_regulated_per_gcal) }}</span>
          <span class="cs-gap-sub">{{ fmt(tariffs.district_heating_actual_municipal_cost_per_gcal) }}</span>
        </div>
        <div class="cs-gap-legend">
          <span><i class="cs-dot cs-dot--reg" />{{ ui.regulatedHeat }}</span>
          <span><i class="cs-dot cs-dot--act" />{{ ui.actualHeat }}</span>
        </div>
        <p class="cs-gap-note">{{ fill(ui.tariffGap, { pct: fmt(gap.subsidyPct, 0) }) }}</p>
      </div>
      <dl v-if="!props.compact" class="g-kv cs-kv">
        <dt>{{ ui.elecRes }}</dt>
        <dd>{{ fmt(tariffs.electricity_residential_per_kwh, 2) }} {{ ui.unitLabels.perKwh }}</dd>
        <dt>{{ ui.elecSme }}</dt>
        <dd>{{ fmt(tariffs.electricity_sme_per_kwh, 2) }} {{ ui.unitLabels.perKwh }}</dd>
        <template v-if="tariffs.natural_gas_residential_per_m3">
          <dt>{{ ui.gasRes }}</dt>
          <dd>{{ fmt(tariffs.natural_gas_residential_per_m3, 2) }} {{ ui.unitLabels.perM3 }}</dd>
        </template>
        <template v-if="tariffs.natural_gas_commercial_per_m3">
          <dt>{{ ui.gasCom }}</dt>
          <dd>{{ fmt(tariffs.natural_gas_commercial_per_m3, 2) }} {{ ui.unitLabels.perM3 }}</dd>
        </template>
        <dt>{{ ui.diesel }}</dt>
        <dd>{{ fmt(tariffs.diesel_per_litre.low) }}–{{ fmt(tariffs.diesel_per_litre.high) }} {{ ui.unitLabels.perLitre }}</dd>
        <dt>{{ ui.unitLabels.gcal }}</dt>
        <dd>{{ fmt(cat.conversions_and_tariffs.gcal_to_mwh, 3) }} {{ ui.unitLabels.mwh }}</dd>
      </dl>
    </div>

    <div v-if="props.compact" class="g-sheet-section">
      <div class="g-eyebrow">{{ ui.financing }}</div>
      <ul class="cs-fin">
        <li v-for="f in cat.financing_programmes" :key="f.programme_id">
          <span class="cs-fin-name">{{ state.locale === "uk" ? f.name_uk : f.name_en }}</span>
          <span class="cs-fin-share">{{ Math.round(f.indicative_grant_share * 100) }}%</span>
        </li>
      </ul>
    </div>
    <footer v-if="props.compact" class="g-sheet-foot">
      <button type="button" class="g-btn g-btn--ghost g-btn--block" @click="state.catalogueOpen = true">
        <GIcon name="layers" :size="14" />{{ ui.catalogueOpen }}<GIcon name="arrow-right" :size="13" />
      </button>
    </footer>
  </section>
</template>

<style scoped>
.cs-stale {
  margin-top: 8px;
  font-size: 12px;
  color: var(--g-danger);
}

.cs-status {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-top: 10px;
  font-size: 11.5px;
  color: var(--g-ink-3);
}

.cs-gap {
  margin-top: 10px;
}

.cs-gap-bar {
  display: flex;
  height: 26px;
  border-radius: 7px;
  overflow: hidden;
  font-size: 11.5px;
  font-weight: 650;
  font-variant-numeric: tabular-nums;
}

.cs-gap-reg,
.cs-gap-sub {
  display: flex;
  align-items: center;
  padding: 0 9px;
  white-space: nowrap;
}

.cs-gap-reg {
  background: var(--g-series-b);
  color: var(--g-on-accent);
}

.cs-gap-sub {
  flex: 1;
  justify-content: flex-end;
  background: repeating-linear-gradient(
    -45deg,
    var(--g-ok-soft) 0 6px,
    color-mix(in srgb, var(--g-ok) 22%, var(--g-sheet)) 6px 12px
  );
  color: var(--g-ok);
}

.cs-gap-legend {
  display: flex;
  flex-wrap: wrap;
  gap: 4px 14px;
  margin-top: 7px;
  font-size: 11.5px;
  color: var(--g-ink-3);
}

.cs-gap-legend span {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.cs-dot {
  width: 8px;
  height: 8px;
  border-radius: 2px;
}

.cs-dot--reg {
  background: var(--g-series-b);
}

.cs-dot--act {
  background: var(--g-ok);
}

.cs-gap-note {
  margin-top: 8px;
  font-size: 12px;
  line-height: 1.5;
  color: var(--g-ink-2);
}

.cs-kv {
  margin-top: 14px;
  font-size: 12.5px;
}

.cs-fin {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin: 8px 0 0;
  padding: 0;
  list-style: none;
}

.cs-fin li {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 10px;
  font-size: 12.5px;
}

.cs-fin-name {
  min-width: 0;
  color: var(--g-ink-2);
}

.cs-fin-share {
  font-weight: 700;
  color: var(--g-ok);
  font-variant-numeric: tabular-nums;
}
</style>
