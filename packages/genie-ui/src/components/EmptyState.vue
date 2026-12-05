<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import GIcon from "./Icon.vue";

withDefaults(defineProps<{ icon?: string; title: string; body?: string }>(), { icon: "inbox", body: undefined });
</script>

<template>
  <div class="g-empty">
    <span class="g-empty-icon"><GIcon :name="icon" :size="20" /></span>
    <p class="g-empty-title">{{ title }}</p>
    <p v-if="body" class="g-empty-body">{{ body }}</p>
    <div v-if="$slots.default" class="g-empty-actions"><slot /></div>
  </div>
</template>
