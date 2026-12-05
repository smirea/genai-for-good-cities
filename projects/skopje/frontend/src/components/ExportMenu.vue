<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { GIcon } from "@genai-cities/genie-ui";
import { onBeforeUnmount, ref, watch } from "vue";
import { downloadLayer, type LayerId, state, ui } from "../store.ts";

const open = ref(false);
const busy = ref<LayerId | null>(null);
const root = ref<HTMLElement | null>(null);

const ITEMS: Array<{ id: LayerId; icon: string }> = [
  { id: "cadastre", icon: "tree" },
  { id: "obligations", icon: "calendar" },
  { id: "priority", icon: "thermo" },
];

function onDoc(e: MouseEvent) {
  if (root.value && !root.value.contains(e.target as Node)) open.value = false;
}

function onKey(e: KeyboardEvent) {
  if (e.key === "Escape") open.value = false;
}

watch(open, (isOpen) => {
  if (isOpen) {
    document.addEventListener("mousedown", onDoc);
    document.addEventListener("keydown", onKey);
  } else {
    document.removeEventListener("mousedown", onDoc);
    document.removeEventListener("keydown", onKey);
  }
});

onBeforeUnmount(() => {
  document.removeEventListener("mousedown", onDoc);
  document.removeEventListener("keydown", onKey);
});

async function pick(id: LayerId) {
  busy.value = id;
  try {
    await downloadLayer(id);
  } finally {
    busy.value = null;
    open.value = false;
  }
}
</script>

<template>
  <div ref="root" class="xm">
    <button
      type="button"
      class="g-btn g-btn--ghost g-btn--sm"
      :aria-expanded="open"
      aria-haspopup="true"
      :title="ui.exportTitle"
      @click="open = !open"
    >
      <GIcon name="download" :size="14" /><span class="g-hide-sm">{{ ui.exportBtn }}</span>
    </button>
    <Transition name="xm">
      <div v-if="open" class="xm-pop" role="menu" :aria-label="ui.exportTitle">
        <div class="xm-head">
          <strong>{{ ui.exportTitle }}</strong>
          <span class="g-mono">{{ ui.exportSub }} · v{{ state.cadastreVersion }}</span>
        </div>
        <button
          v-for="it in ITEMS"
          :key="it.id"
          type="button"
          role="menuitem"
          class="xm-item"
          :disabled="busy !== null"
          @click="pick(it.id)"
        >
          <span class="xm-icon" :class="`is-${it.id}`"><GIcon :name="it.icon" :size="15" /></span>
          <span class="xm-text">
            <strong>{{ ui.layers[it.id].title }}</strong>
            <small>{{ ui.layers[it.id].sub }}</small>
          </span>
          <span v-if="busy === it.id" class="g-spin" /><GIcon v-else name="download" :size="14" class="xm-dl" />
        </button>
      </div>
    </Transition>
  </div>
</template>

<style scoped>
.xm {
  position: relative;
}

.xm-pop {
  position: absolute;
  top: calc(100% + 8px);
  right: 0;
  z-index: 60;
  width: 330px;
  padding: 6px;
  border-radius: 14px;
  background: var(--g-sheet);
  box-shadow:
    0 0 0 1px var(--g-line),
    0 18px 40px -12px rgba(16, 24, 20, 0.28);
}

.xm-head {
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: 8px 10px 10px;
  border-bottom: 1px solid var(--g-line);
  margin-bottom: 4px;
}

.xm-head strong {
  font-size: 13px;
  font-weight: 650;
  color: var(--g-ink);
}

.xm-head span {
  font-size: 10.5px;
  color: var(--g-ink-3);
}

.xm-item {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  padding: 9px 10px;
  border: 0;
  border-radius: 10px;
  background: transparent;
  text-align: left;
  cursor: pointer;
}

.xm-item:hover:not(:disabled),
.xm-item:focus-visible {
  background: var(--g-inset);
}

.xm-item:disabled {
  cursor: progress;
}

.xm-icon {
  display: grid;
  flex: none;
  place-items: center;
  width: 32px;
  height: 32px;
  border-radius: 9px;
  background: var(--g-accent-soft);
  color: var(--g-accent);
}

.xm-icon.is-obligations {
  background: var(--g-warn-soft);
  color: var(--g-warn);
}

.xm-icon.is-priority {
  background: var(--g-heat-soft);
  color: var(--g-heat-strong);
}

.xm-text {
  display: flex;
  flex: 1;
  flex-direction: column;
  min-width: 0;
}

.xm-text strong {
  font-size: 13px;
  font-weight: 620;
  color: var(--g-ink);
}

.xm-text small {
  font-size: 11.5px;
  color: var(--g-ink-3);
}

.xm-dl {
  flex: none;
  color: var(--g-ink-4);
}

.xm-enter-active,
.xm-leave-active {
  transition:
    opacity 0.14s,
    transform 0.14s var(--g-ease);
}

.xm-enter-from,
.xm-leave-to {
  opacity: 0;
  transform: translateY(-4px);
}

@media (max-width: 640px) {
  .xm-pop {
    position: fixed;
    top: calc(var(--g-topbar-h) + 6px);
    right: 12px;
    left: 12px;
    width: auto;
  }
}
</style>
