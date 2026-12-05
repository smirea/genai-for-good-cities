<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { ref } from "vue";
import GIcon from "./Icon.vue";

withDefaults(
  defineProps<{ label: string; text: string; icon?: string; moreLabel?: string; lessLabel?: string }>(),
  { icon: "shield-alert", moreLabel: "More", lessLabel: "Less" },
);

const expanded = ref(false);
</script>

<template>
  <div class="g-notice" role="note" :data-expanded="expanded">
    <span class="g-notice-icon"><GIcon :name="icon" :size="16" /></span>
    <p class="g-notice-text">
      <strong class="g-notice-label">{{ label }}</strong>
      <span>{{ text }}</span>
    </p>
    <div class="g-notice-aside">
      <slot />
      <button type="button" class="g-notice-toggle g-only-sm" :aria-expanded="expanded" @click="expanded = !expanded">
        {{ expanded ? lessLabel : moreLabel }}
      </button>
    </div>
  </div>
</template>
