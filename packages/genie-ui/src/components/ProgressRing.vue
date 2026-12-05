<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { computed } from "vue";

const props = withDefaults(
  defineProps<{ value: number; size?: number; stroke?: number; tone?: "accent" | "ok" | "warn" | "danger"; label?: string }>(),
  { size: 112, stroke: 9, tone: "accent", label: undefined },
);

const r = computed(() => (props.size - props.stroke) / 2);
const circumference = computed(() => 2 * Math.PI * r.value);
const offset = computed(() => circumference.value * (1 - Math.max(0, Math.min(100, props.value)) / 100));
</script>

<template>
  <div class="g-ring" :data-tone="tone" :style="{ width: `${size}px`, height: `${size}px` }">
    <svg :width="size" :height="size" :viewBox="`0 0 ${size} ${size}`" role="img" :aria-label="label ?? `${Math.round(value)}%`">
      <circle class="g-ring-track" :cx="size / 2" :cy="size / 2" :r="r" :stroke-width="stroke" fill="none" />
      <circle
        class="g-ring-value"
        :cx="size / 2"
        :cy="size / 2"
        :r="r"
        :stroke-width="stroke"
        fill="none"
        stroke-linecap="round"
        :stroke-dasharray="circumference"
        :style="{ strokeDashoffset: offset }"
        :transform="`rotate(-90 ${size / 2} ${size / 2})`"
      />
    </svg>
    <div class="g-ring-center"><slot /></div>
  </div>
</template>
