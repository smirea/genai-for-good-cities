<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { GIcon } from "@genai-cities/genie-ui";
import { computed } from "vue";
import { downloadReport, isRunStale, runScenarios, state, ui } from "../store.ts";
import { fill } from "../ui-copy.ts";

const visible = computed(() => isRunStale.value || state.staleConflict !== null);

const body = computed(() => {
  const run = state.run;
  const conflict = state.staleConflict;
  const profileVersion = state.profile?.version ?? conflict?.profileVersion ?? "?";
  return fill(ui.value.staleBody, {
    profile: profileVersion,
    run: conflict?.runId ?? run?.run_id ?? "—",
    runVersion: conflict?.runVersion ?? run?.profile_version ?? "?",
  });
});

const busy = computed(() => state.running || state.exporting !== null);
</script>

<template>
  <Transition name="g-fade">
    <section v-if="visible" class="stale" role="alert">
      <span class="stale-icon"><GIcon name="history" :size="20" /></span>
      <div class="stale-body">
        <div class="stale-title">
          {{ state.staleConflict ? ui.staleConflictTitle : ui.staleTitle }}
          <span class="g-tag g-tag--danger g-tag--mono">409 STALE_SCENARIO_RUN</span>
        </div>
        <p>{{ body }}</p>
        <p v-if="state.staleConflict" class="stale-detail g-mono">{{ state.staleConflict.detail }}</p>
      </div>
      <div class="stale-actions">
        <button type="button" class="g-btn g-btn--danger" :disabled="busy || !state.profile" @click="runScenarios(true)">
          <span v-if="state.running" class="g-spin" /><GIcon v-else name="refresh" :size="15" />
          {{ ui.rerun }}
        </button>
        <button type="button" class="g-btn g-btn--ghost" :disabled="busy" @click="downloadReport(state.staleConflict?.format ?? 'pdf', true)">
          <GIcon name="download" :size="15" />
          {{ ui.staleExport }} · {{ (state.staleConflict?.format ?? "pdf").toUpperCase() }}
        </button>
      </div>
    </section>
  </Transition>
</template>

<style scoped>
.stale {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr) auto;
  align-items: center;
  gap: 14px 16px;
  padding: 16px 18px;
  border-radius: var(--g-r);
  background:
    repeating-linear-gradient(-45deg, transparent 0 10px, color-mix(in srgb, var(--g-danger) 5%, transparent) 10px 20px),
    var(--g-danger-soft);
  box-shadow:
    inset 0 0 0 1px var(--g-danger-line),
    inset 4px 0 0 var(--g-danger);
}

.stale-icon {
  display: grid;
  place-items: center;
  width: 42px;
  height: 42px;
  border-radius: 12px;
  background: var(--g-danger);
  color: #fff;
  box-shadow: 0 8px 20px -10px var(--g-danger);
}

.stale-title {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px 10px;
  font-size: 15px;
  font-weight: 680;
  color: var(--g-danger);
}

.stale-body p {
  margin-top: 4px;
  font-size: 13px;
  line-height: 1.5;
  color: var(--g-ink-2);
}

.stale-detail {
  font-size: 11.5px !important;
  color: var(--g-ink-3) !important;
  overflow-wrap: anywhere;
}

.stale-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  justify-content: flex-end;
}

@media (max-width: 980px) {
  .stale {
    grid-template-columns: auto minmax(0, 1fr);
  }

  .stale-actions {
    grid-column: 1 / -1;
    justify-content: flex-start;
  }
}

@media (max-width: 640px) {
  .stale-actions .g-btn {
    flex: 1 1 100%;
  }
}
</style>
