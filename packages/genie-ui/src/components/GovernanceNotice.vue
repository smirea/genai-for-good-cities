<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { ref } from "vue";
import GIcon from "./Icon.vue";

withDefaults(
  defineProps<{ label: string; text: string; details?: string[]; icon?: string; moreLabel?: string; lessLabel?: string }>(),
  { details: () => [], icon: "shield-alert", moreLabel: "More", lessLabel: "Less" },
);

const expanded = ref(false);
</script>

<template>
  <div class="g-notice" role="note" :data-expanded="expanded">
    <span class="g-notice-icon"><GIcon :name="icon" :size="16" /></span>
    <div class="g-notice-text">
      <p class="g-notice-lead">
        <strong class="g-notice-label">{{ label }}</strong>
        <span>{{ text }}</span>
      </p>
      <ul v-if="expanded && details.length" class="g-notice-details">
        <li v-for="item in details" :key="item">{{ item }}</li>
      </ul>
    </div>
    <div class="g-notice-aside">
      <slot />
      <button
        type="button"
        class="g-notice-toggle"
        :class="{ 'g-only-sm': !details.length }"
        :aria-expanded="expanded"
        @click="expanded = !expanded"
      >
        {{ expanded ? lessLabel : moreLabel }}
      </button>
    </div>
  </div>
</template>
