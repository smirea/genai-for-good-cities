<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from "vue";
import type { SegOption, SegValue } from "../ui-types.ts";

const props = withDefaults(
  defineProps<{
    modelValue: SegValue;
    options: SegOption[];
    ariaLabel?: string;
    size?: "sm" | "md";
    tone?: "light" | "dark";
    disabled?: boolean;
    block?: boolean;
  }>(),
  { size: "md", tone: "light", ariaLabel: undefined, disabled: false, block: false },
);

const emit = defineEmits<{ "update:modelValue": [value: SegValue] }>();

const root = ref<HTMLElement | null>(null);
const thumb = ref({ x: 0, w: 0, visible: false });

function measure() {
  const el = root.value;
  if (!el) return;
  const idx = props.options.findIndex((o) => o.value === props.modelValue);
  const btn = el.querySelectorAll<HTMLElement>(".g-seg-btn")[idx];
  if (!btn || btn.offsetWidth === 0) {
    thumb.value = { ...thumb.value, visible: false };
    return;
  }
  thumb.value = { x: btn.offsetLeft, w: btn.offsetWidth, visible: true };
}

let observer: ResizeObserver | null = null;
onMounted(() => {
  measure();
  observer = new ResizeObserver(() => measure());
  if (root.value) observer.observe(root.value);
});
onBeforeUnmount(() => observer?.disconnect());
watch(
  () => [props.modelValue, props.options.map((o) => o.label).join("|")],
  () => nextTick(measure),
);
</script>

<template>
  <div
    ref="root"
    class="g-seg"
    :class="[`g-seg--${size}`, `g-seg--${tone}`, { 'g-seg--block': block }]"
    role="group"
    :aria-label="ariaLabel"
  >
    <span
      class="g-seg-thumb"
      aria-hidden="true"
      :style="{ transform: `translateX(${thumb.x}px)`, width: `${thumb.w}px`, opacity: thumb.visible ? 1 : 0 }"
    />
    <button
      v-for="opt in options"
      :key="`${String(opt.value)}-${opt.label}`"
      type="button"
      class="g-seg-btn"
      :aria-pressed="opt.value === modelValue"
      :title="opt.title"
      :disabled="disabled || opt.disabled"
      @click="emit('update:modelValue', opt.value)"
    >
      {{ opt.label }}
    </button>
  </div>
</template>
