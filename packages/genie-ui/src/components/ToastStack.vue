<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import type { ToastItem } from "../utils.ts";
import GIcon from "./Icon.vue";

defineProps<{ items: ToastItem[]; closeLabel?: string }>();
const emit = defineEmits<{ dismiss: [id: number] }>();
</script>

<template>
  <div class="g-toasts" aria-live="polite">
    <TransitionGroup name="g-toast">
      <div
        v-for="item in items"
        :key="item.id"
        class="g-toast"
        :data-tone="item.tone"
        :role="item.tone === 'error' ? 'alert' : 'status'"
      >
        <span class="g-toast-icon">
          <GIcon :name="item.tone === 'error' ? 'alert' : item.tone === 'ok' ? 'check' : 'info'" :size="16" />
        </span>
        <div class="g-toast-body">
          <strong v-if="item.title" class="g-toast-title">{{ item.title }}</strong>
          <span class="g-toast-text">{{ item.text }}</span>
        </div>
        <button type="button" class="g-toast-close" :aria-label="closeLabel ?? 'Dismiss'" @click="emit('dismiss', item.id)">
          <GIcon name="x" :size="14" />
        </button>
      </div>
    </TransitionGroup>
  </div>
</template>
