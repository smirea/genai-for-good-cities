<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { GIcon } from "@genai-cities/genie-ui";
import { computed } from "vue";
import { flagLabel, pendingCount, refreshAll, selectProposal, state, statusLabel, t, ui } from "../store.ts";
import { fill } from "../ui-copy.ts";

const emit = defineEmits<{ picked: [] }>();

const ORDER: Record<string, number> = { pending_review: 0, approved: 1, rejected: 2 };

const items = computed(() =>
  [...state.proposals].sort(
    (a, b) => (ORDER[a.status] ?? 3) - (ORDER[b.status] ?? 3) || (b.created_at ?? "").localeCompare(a.created_at ?? ""),
  ),
);

function tone(status: string) {
  return status === "approved" ? "ok" : status === "rejected" ? "danger" : "warn";
}

function pick(id: string) {
  const p = state.proposals.find((x) => x.proposal_id === id);
  if (!p) return;
  selectProposal(p);
  emit("picked");
}
</script>

<template>
  <section class="g-sheet queue">
    <header class="g-sheet-head">
      <div>
        <h2 class="g-sheet-title">{{ ui.queueTitle }}</h2>
        <p class="g-sheet-sub">{{ fill(ui.queueSub, { pending: pendingCount, total: state.proposals.length }) }}</p>
      </div>
      <button
        type="button"
        class="g-btn g-btn--ghost g-btn--icon g-btn--sm"
        :title="ui.refreshQueue"
        :aria-label="ui.refreshQueue"
        :disabled="state.refreshing"
        @click="refreshAll"
      >
        <span v-if="state.refreshing" class="g-spin" /><GIcon v-else name="refresh" :size="15" />
      </button>
    </header>

    <p v-if="!items.length" class="q-empty">{{ t.review.noProposals }}</p>
    <ul v-else class="q-list" role="listbox" :aria-label="ui.queueTitle">
      <li v-for="p in items" :key="p.proposal_id">
        <button
          type="button"
          role="option"
          class="q-item"
          :class="`is-${tone(p.status)}`"
          :aria-selected="state.selectedId === p.proposal_id"
          @click="pick(p.proposal_id)"
        >
          <span class="q-rail" aria-hidden="true" />
          <span class="q-main">
            <span class="q-top">
              <code class="q-permit">{{ p.permit_no }}</code>
              <span class="q-status" :class="`is-${tone(p.status)}`">{{ statusLabel(p.status) }}</span>
            </span>
            <span class="q-place">
              <GIcon name="pin" :size="12" />
              <span class="g-truncate">
                {{ p.cadastral_municipality_ko || t.review.missingKo }} · KP {{ p.parcel_kp || "?" }}
              </span>
            </span>
            <span class="q-meta">
              <span class="q-conf" :title="`${ui.confidence} ${Math.round(p.base_confidence * 100)}%`">
                <span class="q-conf-bar"><span :style="{ width: `${Math.round(p.base_confidence * 100)}%` }" /></span>
                <span class="g-mono">{{ p.extraction_method }} · {{ Math.round(p.base_confidence * 100) }}%</span>
              </span>
              <span v-if="p.redaction_log.length" class="q-pii" :title="fill(ui.piiBadge, { n: p.redaction_log.length })">
                <GIcon name="shield-check" :size="12" />{{ p.redaction_log.length }}
              </span>
            </span>
            <span v-if="p.uncertainty_flags.length" class="q-flags">
              <span v-for="f in p.uncertainty_flags.slice(0, 2)" :key="f" class="g-tag g-tag--danger">{{ flagLabel(f) }}</span>
              <span v-if="p.uncertainty_flags.length > 2" class="g-tag">+{{ p.uncertainty_flags.length - 2 }}</span>
            </span>
          </span>
          <GIcon name="chevron-right" :size="15" class="q-chev" />
        </button>
      </li>
    </ul>
  </section>
</template>

<style scoped>
.q-empty {
  padding: 18px;
  font-size: 13px;
  color: var(--g-ink-3);
}

.q-list {
  display: flex;
  flex-direction: column;
  gap: 4px;
  max-height: min(62vh, 640px);
  padding: 6px;
  margin: 0;
  overflow-y: auto;
  list-style: none;
}

.q-item {
  --tone: var(--g-warn);
  position: relative;
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  padding: 10px 10px 10px 14px;
  border: 0;
  border-radius: 10px;
  background: transparent;
  text-align: left;
  cursor: pointer;
  transition: background 0.12s;
}

.q-item.is-ok {
  --tone: var(--g-ok);
}

.q-item.is-danger {
  --tone: var(--g-danger);
}

.q-item:hover {
  background: var(--g-inset);
}

.q-item[aria-selected="true"] {
  background: var(--g-accent-soft);
  box-shadow: inset 0 0 0 1px var(--g-accent-line);
}

.q-rail {
  position: absolute;
  top: 12px;
  bottom: 12px;
  left: 5px;
  width: 3px;
  border-radius: 3px;
  background: var(--tone);
  opacity: 0.8;
}

.q-main {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}

.q-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.q-permit {
  font-size: 12.5px;
  font-weight: 680;
  color: var(--g-ink);
}

.q-status {
  flex: none;
  font-size: 11px;
  font-weight: 650;
  color: var(--tone);
}

.q-status.is-warn {
  color: var(--g-warn);
}

.q-place {
  display: flex;
  align-items: center;
  gap: 5px;
  min-width: 0;
  font-size: 12.5px;
  color: var(--g-ink-2);
}

.q-meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  font-size: 11px;
  color: var(--g-ink-3);
}

.q-conf {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
}

.q-conf-bar {
  flex: none;
  width: 38px;
  height: 4px;
  border-radius: 4px;
  background: var(--g-inset-2);
  overflow: hidden;
}

.q-conf-bar span {
  display: block;
  height: 100%;
  border-radius: inherit;
  background: var(--g-accent);
}

.q-pii {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  color: var(--g-accent-ink);
  font-weight: 650;
}

.q-flags {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  margin-top: 2px;
}

.q-chev {
  flex: none;
  color: var(--g-ink-4);
}
</style>
