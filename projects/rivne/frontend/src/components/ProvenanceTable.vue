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
              <code class="pv-key">{{ row.key }}</code>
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

.pv-key {
  font-size: 11px;
  color: var(--g-ink-3);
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
</style>
