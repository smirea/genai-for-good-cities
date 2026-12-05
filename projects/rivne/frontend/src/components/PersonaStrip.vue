<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { GIcon } from "@genai-cities/genie-ui";
import { computed } from "vue";
import { loadPersona, state, ui } from "../store.ts";
import type { PersonaId } from "../types.ts";

const PERSONAS: Array<{ id: PersonaId; icon: string; tone: string }> = [
  { id: "andriy", icon: "building", tone: "amber" },
  { id: "iryna", icon: "battery", tone: "teal" },
  { id: "kindergarten", icon: "sun", tone: "green" },
  { id: "olena", icon: "shield-check", tone: "violet" },
];

const busy = computed(() => state.creating || state.running || state.authBusy);
</script>

<template>
  <section class="ps" :aria-label="ui.personasTitle">
    <header class="ps-head">
      <span class="g-eyebrow">{{ ui.personasTitle }}</span>
      <span class="ps-hint">{{ ui.personasHint }}</span>
    </header>
    <div class="ps-grid">
      <button
        v-for="p in PERSONAS"
        :key="p.id"
        type="button"
        class="ps-card"
        :data-tone="p.tone"
        :disabled="busy"
        :aria-busy="state.persona === p.id || (p.id === 'olena' && state.authBusy)"
        @click="loadPersona(p.id)"
      >
        <span class="ps-icon"><GIcon :name="p.icon" :size="18" /></span>
        <span class="ps-text">
          <span class="ps-name">{{ ui.personas[p.id].name }}</span>
          <span class="ps-meta">{{ ui.personas[p.id].meta }}</span>
        </span>
        <span class="ps-go">
          <span v-if="state.persona === p.id || (p.id === 'olena' && state.authBusy)" class="g-spin" />
          <template v-else>{{ ui.personas[p.id].action }}<GIcon name="arrow-right" :size="13" /></template>
        </span>
      </button>
    </div>
  </section>
</template>

<style scoped>
.ps {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.ps-head {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 4px 12px;
}

.ps-hint {
  font-size: 12.5px;
  color: var(--g-ink-3);
}

.ps-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 10px;
}

.ps-card {
  position: relative;
  display: grid;
  grid-template-columns: auto minmax(0, 1fr);
  grid-template-rows: auto auto;
  align-items: center;
  gap: 10px 11px;
  padding: 13px 14px 12px;
  border: 0;
  border-radius: 12px;
  background: var(--g-sheet);
  box-shadow:
    inset 0 0 0 1px var(--g-line),
    var(--g-shadow-xs);
  text-align: left;
  cursor: pointer;
  overflow: hidden;
  transition:
    background 0.16s var(--g-ease),
    box-shadow 0.16s var(--g-ease);
}

.ps-card:hover:not(:disabled) {
  background: var(--g-inset);
  box-shadow:
    inset 0 0 0 1px var(--g-accent-line),
    var(--g-shadow-sm);
}

.ps-card:focus-visible {
  outline: none;
  box-shadow:
    inset 0 0 0 1px var(--g-accent),
    var(--g-ring);
}

.ps-card:disabled {
  cursor: progress;
  opacity: 0.72;
}

.ps-icon {
  display: grid;
  place-items: center;
  width: 34px;
  height: 34px;
  border-radius: 9px;
  background: var(--g-inset-2);
  color: var(--g-ink-2);
  transition: background 0.16s, color 0.16s;
}

.ps-card:hover:not(:disabled) .ps-icon {
  background: var(--g-accent-soft);
  color: var(--g-accent-ink);
}

.ps-text {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.ps-name {
  font-size: 14px;
  font-weight: 640;
  color: var(--g-ink);
}

.ps-meta {
  font-size: 12px;
  line-height: 1.35;
  color: var(--g-ink-3);
}

.ps-go {
  grid-column: 1 / -1;
  display: inline-flex;
  align-items: center;
  gap: 4px;
  min-height: 18px;
  font-size: 12px;
  font-weight: 600;
  color: var(--g-accent-ink);
}

@media (max-width: 1180px) {
  .ps-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 640px) {
  .ps-grid {
    gap: 8px;
  }

  .ps-card {
    grid-template-columns: minmax(0, 1fr);
    align-content: start;
    gap: 8px;
    padding: 12px;
  }

  .ps-icon {
    width: 32px;
    height: 32px;
  }

  .ps-name {
    font-size: 13.5px;
  }

  .ps-meta {
    font-size: 11.5px;
  }
}
</style>
