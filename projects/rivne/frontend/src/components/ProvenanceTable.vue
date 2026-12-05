<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { GIcon } from "@genai-cities/genie-ui";
import { computed } from "vue";
import { fieldLabel, fieldValue, state, t, TIER_ORDER, tierTone, ui } from "../store.ts";

const rows = computed(() =>
  Object.entries(state.profile?.fields ?? {}).map(([key, rec]) => ({
    key,
    rec,
    changed: rec.provenance === "advisor_verified" && rec.user_reported_value !== rec.value,
  })),
);
</script>

<template>
  <section v-if="state.profile" class="g-sheet">
    <header class="g-sheet-head">
      <div>
        <h2 class="g-sheet-title">{{ t.profile.provenanceHeading }}</h2>
        <p class="g-sheet-sub">{{ ui.provenanceDesc }}</p>
      </div>
      <div class="legend">
        <span v-for="tier in TIER_ORDER" :key="tier" class="g-tag" :class="`g-tag--${tierTone(tier)}`">
          {{ t.provenanceLabels[tier] }}
        </span>
      </div>
    </header>
    <div class="g-table-wrap">
      <table class="g-table pv">
        <thead>
          <tr>
            <th>{{ t.profile.colField }}</th>
            <th>{{ t.profile.colEffectiveValue }}</th>
            <th>{{ t.profile.colProvenance }}</th>
            <th>{{ t.profile.colUserValue }}</th>
            <th>{{ t.profile.colAdvisorNote }}</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="row in rows" :key="row.key">
            <td>
              <div class="pv-field">{{ fieldLabel(row.key) }}</div>
            </td>
            <td class="pv-val">{{ fieldValue(row.key, row.rec.value) }}</td>
            <td>
              <span class="g-tag" :class="`g-tag--${tierTone(row.rec.provenance)}`">
                {{ t.provenanceLabels[row.rec.provenance] ?? row.rec.provenance }}
              </span>
            </td>
            <td>
              <span :class="{ 'pv-orig': row.changed }">{{ fieldValue(row.key, row.rec.user_reported_value) }}</span>
              <span v-if="row.changed" class="g-tag g-tag--outline pv-kept"><GIcon name="lock" :size="11" />{{ ui.preserved }}</span>
            </td>
            <td class="pv-note">{{ row.rec.advisor_note ?? "—" }}</td>
          </tr>
        </tbody>
      </table>
    </div>
    <ul class="pv-cards">
      <li v-for="row in rows" :key="row.key" class="pv-card">
        <div class="pv-card-head">
          <span class="pv-field">{{ fieldLabel(row.key) }}</span>
          <span class="g-tag" :class="`g-tag--${tierTone(row.rec.provenance)}`">
            {{ t.provenanceLabels[row.rec.provenance] ?? row.rec.provenance }}
          </span>
        </div>
        <dl class="pv-card-vals">
          <template v-if="row.rec.user_reported_value !== null && row.rec.user_reported_value !== undefined">
            <dt>{{ ui.colUser }}</dt>
            <dd :class="{ 'pv-orig': row.changed }">
              {{ fieldValue(row.key, row.rec.user_reported_value) }}
              <span v-if="row.changed" class="g-tag g-tag--outline pv-kept"><GIcon name="lock" :size="11" />{{ ui.preserved }}</span>
            </dd>
          </template>
          <template v-if="row.rec.advisor_verified_value !== null && row.rec.advisor_verified_value !== undefined">
            <dt>{{ ui.colAdvisor }}</dt>
            <dd>{{ fieldValue(row.key, row.rec.advisor_verified_value) }}</dd>
          </template>
          <dt>{{ ui.colEffective }}</dt>
          <dd class="pv-val">{{ fieldValue(row.key, row.rec.value) }}</dd>
        </dl>
        <p v-if="row.rec.advisor_note" class="pv-note">{{ row.rec.advisor_note }}</p>
      </li>
    </ul>
  </section>
</template>

<style scoped>
.legend {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}

.pv td {
  vertical-align: top;
}

.pv-field {
  font-weight: 560;
  color: var(--g-ink);
}

.pv-val {
  font-weight: 640;
  color: var(--g-ink);
  font-variant-numeric: tabular-nums;
}

.pv-orig {
  color: var(--g-ink-3);
}

.pv-kept {
  margin-left: 6px;
}

.pv-note {
  max-width: 260px;
  font-size: 12.5px;
  color: var(--g-ink-2);
}

.pv-cards {
  display: none;
  margin: 0;
  padding: 0;
  list-style: none;
}

.pv-card {
  padding: 12px 16px;
  border-top: 1px solid var(--g-line);
}

.pv-card-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 6px 10px;
}

.pv-card-vals {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr);
  gap: 4px 14px;
  margin: 8px 0 0;
  font-size: 13px;
}

.pv-card-vals dt {
  color: var(--g-ink-3);
}

.pv-card-vals dd {
  margin: 0;
  text-align: right;
  font-variant-numeric: tabular-nums;
  overflow-wrap: anywhere;
}

.pv-card .pv-note {
  max-width: none;
  margin-top: 6px;
}

@media (max-width: 640px) {
  .g-table-wrap {
    display: none;
  }

  .pv-cards {
    display: block;
  }
}
</style>
