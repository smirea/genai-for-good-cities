<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { nextTick, onBeforeUnmount, ref, watch } from "vue";
import GIcon from "./Icon.vue";

const props = withDefaults(
  defineProps<{
    open: boolean;
    title: string;
    eyebrow?: string;
    subtitle?: string;
    width?: string;
    closeLabel?: string;
  }>(),
  { eyebrow: undefined, subtitle: undefined, width: "520px", closeLabel: "Close" },
);

const emit = defineEmits<{ "update:open": [value: boolean]; close: [] }>();

const panel = ref<HTMLElement | null>(null);
let restoreFocus: HTMLElement | null = null;

function close() {
  emit("update:open", false);
  emit("close");
}

function onKey(event: KeyboardEvent) {
  if (event.key === "Escape") close();
}

watch(
  () => props.open,
  async (isOpen) => {
    if (isOpen) {
      restoreFocus = document.activeElement as HTMLElement | null;
      document.documentElement.classList.add("g-scroll-lock");
      window.addEventListener("keydown", onKey);
      await nextTick();
      panel.value?.focus();
    } else {
      document.documentElement.classList.remove("g-scroll-lock");
      window.removeEventListener("keydown", onKey);
      restoreFocus?.focus?.();
    }
  },
  { immediate: true },
);

onBeforeUnmount(() => {
  document.documentElement.classList.remove("g-scroll-lock");
  window.removeEventListener("keydown", onKey);
});
</script>

<template>
  <Teleport to="body">
    <Transition name="g-so" :duration="{ enter: 320, leave: 220 }">
      <div v-if="open" class="g-so-root">
        <div class="g-so-backdrop" aria-hidden="true" @click="close" />
        <section
          ref="panel"
          class="g-so-panel"
          role="dialog"
          aria-modal="true"
          :aria-label="title"
          tabindex="-1"
          :style="{ '--so-w': width }"
        >
          <header class="g-so-head">
            <div class="g-so-head-text">
              <div v-if="eyebrow" class="g-eyebrow">{{ eyebrow }}</div>
              <h2 class="g-so-title">{{ title }}</h2>
              <p v-if="subtitle" class="g-so-sub">{{ subtitle }}</p>
            </div>
            <button type="button" class="g-btn g-btn--ghost g-btn--icon" :aria-label="closeLabel" @click="close">
              <GIcon name="x" />
            </button>
          </header>
          <div class="g-so-body">
            <slot />
          </div>
          <footer v-if="$slots.footer" class="g-so-foot">
            <slot name="footer" />
          </footer>
        </section>
      </div>
    </Transition>
  </Teleport>
</template>
