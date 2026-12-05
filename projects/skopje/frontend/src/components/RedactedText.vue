<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { computed } from "vue";

const props = defineProps<{ text: string }>();

const parts = computed(() =>
  props.text.split(/(\[REDACTED_[A-Z_]+\])/g).map((chunk) => ({ chunk, redacted: /^\[REDACTED_[A-Z_]+\]$/.test(chunk) })),
);
</script>

<template>
  <span class="rt">
    <template v-for="(p, i) in parts" :key="i">
      <mark v-if="p.redacted" class="rt-mark" :title="p.chunk">{{ p.chunk.slice(10, -1).toLowerCase() }}</mark>
      <template v-else>{{ p.chunk }}</template>
    </template>
  </span>
</template>

<style scoped>
.rt-mark {
  display: inline-block;
  margin: 0 1px;
  padding: 0 6px;
  border-radius: 4px;
  background: repeating-linear-gradient(135deg, #1c2a23 0 5px, #26362d 5px 10px);
  color: #c9f2dc;
  font-family: var(--g-mono);
  font-size: 0.82em;
  line-height: 1.6;
  letter-spacing: 0.02em;
  vertical-align: baseline;
}
</style>
