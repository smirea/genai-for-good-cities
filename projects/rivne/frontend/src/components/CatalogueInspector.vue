<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { GIcon } from "@genai-cities/genie-ui";
import { fetchCatalogue, fmt, localized, state, t, ui } from "../store.ts";
import CatalogueSummary from "./CatalogueSummary.vue";
</script>

<template>
  <div class="ci">
    <form class="ci-date" @submit.prevent="fetchCatalogue">
      <label class="g-field">
        <span class="g-label">{{ t.chat.catalogueDateLabel }}</span>
        <input v-model="state.catalogueAsOf" type="date" class="g-input g-input--sm" />
      </label>
      <button type="submit" class="g-btn g-btn--sm g-btn--dark" :disabled="state.catalogueLoading">
        <span v-if="state.catalogueLoading" class="g-spin" /><GIcon v-else name="refresh" :size="13" />
        {{ t.chat.refreshCatalogueBtn }}
      </button>
    </form>

    <CatalogueSummary />

    <template v-if="state.catalogue">
      <section class="ci-sec">
        <h3 class="g-eyebrow">{{ t.chat.measuresHeading }} · {{ state.catalogue.measures.length }}</h3>
        <article v-for="m in state.catalogue.measures" :key="m.measure_id" class="ci-card">
          <div class="ci-card-head">
            <strong>{{ state.locale === "uk" ? m.name_uk : m.name_en }}</strong>
            <span class="g-tag g-tag--outline">{{ m.lifetime_years }} {{ ui.yr }}</span>
          </div>
          <div class="ci-cost g-num">
            <span>{{ fmt(m.unit_cost_uah.low) }}</span>
            <span class="ci-cost-mid">{{ fmt(m.unit_cost_uah.mid) }}</span>
            <span>{{ fmt(m.unit_cost_uah.high) }}</span>
            <code>{{ ui.unitLabels[m.units] ?? m.units }}</code>
          </div>
          <p class="ci-ref g-mono">{{ m.standard_ref }}</p>
          <p class="ci-lim">{{ localized(m.limitations, m.limitations_uk) }}</p>
        </article>
      </section>

      <section class="ci-sec">
        <h3 class="g-eyebrow">{{ t.chat.financingHeading }}</h3>
        <article v-for="f in state.catalogue.financing_programmes" :key="f.programme_id" class="ci-card">
          <div class="ci-card-head">
            <strong>{{ state.locale === "uk" ? f.name_uk : f.name_en }}</strong>
            <span class="ci-share">{{ Math.round(f.indicative_grant_share * 100) }}%</span>
          </div>
          <p class="ci-admin">{{ f.administrator }}</p>
          <div class="ci-forms">
            <span v-for="lf in f.eligible_legal_forms" :key="lf" class="g-tag g-tag--ok">{{ ui.legalFormOptions[lf] ?? lf }}</span>
            <span v-for="lf in f.excluded_legal_forms ?? []" :key="`x-${lf}`" class="g-tag g-tag--danger g-tag--outline">
              <GIcon name="x" :size="10" />{{ ui.legalFormOptions[lf] ?? lf }}
            </span>
          </div>
          <p class="ci-lim">{{ localized(f.limitations, f.limitations_uk) }}</p>
          <p class="ci-ref g-mono">{{ f.effective_date }} · {{ ui.draftStatus }}</p>
        </article>
      </section>
    </template>
  </div>
</template>

<style scoped>
.ci {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.ci-date {
  display: flex;
  align-items: flex-end;
  gap: 8px;
}

.ci-date .g-field {
  flex: 1;
}

.ci-sec {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.ci-card {
  padding: 12px 14px;
  border-radius: 12px;
  background: var(--g-inset);
  box-shadow: inset 0 0 0 1px var(--g-line);
}

.ci-card-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
  font-size: 13.5px;
  color: var(--g-ink);
}

.ci-cost {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 4px 10px;
  margin-top: 8px;
  font-size: 12.5px;
  color: var(--g-ink-3);
}

.ci-cost-mid {
  font-size: 15px;
  font-weight: 700;
  color: var(--g-ink);
}

.ci-cost code {
  font-size: 11px;
  color: var(--g-accent-ink);
}

.ci-share {
  font-size: 18px;
  font-weight: 700;
  color: var(--g-ok);
  font-variant-numeric: tabular-nums;
}

.ci-admin {
  margin-top: 2px;
  font-size: 12px;
  color: var(--g-ink-3);
}

.ci-forms {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  margin-top: 8px;
}

.ci-ref {
  margin-top: 6px;
  font-size: 11px;
  color: var(--g-ink-3);
  overflow-wrap: anywhere;
}

.ci-lim {
  margin-top: 6px;
  font-size: 12.5px;
  line-height: 1.5;
  color: var(--g-ink-2);
}
</style>
