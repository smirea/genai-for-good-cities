<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { initTheme, useTheme } from "../theme.ts";
import type { SegValue, ShellLabels, ShellLanguage, ShellNavItem } from "../ui-types.ts";
import GIcon from "./Icon.vue";
import SegmentedControl from "./SegmentedControl.vue";

const props = withDefaults(
  defineProps<{
    theme: string;
    brandTitle: string;
    brandSubtitle?: string;
    crumbRoot?: string;
    nav: ShellNavItem[];
    active: string;
    languages: ShellLanguage[];
    language: string;
    labels?: Partial<ShellLabels>;
  }>(),
  { brandSubtitle: undefined, crumbRoot: undefined, labels: () => ({}) },
);

const emit = defineEmits<{ "update:active": [id: string]; "update:language": [code: string] }>();

const { resolved: colorScheme, toggle: toggleColorScheme } = useTheme();
const isDark = computed(() => colorScheme.value === "dark");
const drawerOpen = ref(false);
const compact = ref(false);
const menuBtn = ref<HTMLButtonElement | null>(null);
const closeBtn = ref<HTMLButtonElement | null>(null);
let compactQuery: MediaQueryList | null = null;
const current = computed(() => props.nav.find((n) => n.id === props.active));
const ui = computed<ShellLabels>(() => ({
  menu: "Open navigation",
  close: "Close navigation",
  language: "Language",
  navigation: "Workspace",
  skip: "Skip to content",
  themeToDark: "Switch to dark mode",
  themeToLight: "Switch to light mode",
  themeLabel: "Appearance",
  ...props.labels,
}));
const themeToggleTitle = computed(() => (isDark.value ? ui.value.themeToLight : ui.value.themeToDark));
const langOptions = computed(() => props.languages.map((l) => ({ value: l.code, label: l.label, title: l.title })));

function openDrawer() {
  drawerOpen.value = true;
  void nextTick(() => closeBtn.value?.focus());
}

function closeDrawer() {
  if (!drawerOpen.value) return;
  drawerOpen.value = false;
  if (compact.value) menuBtn.value?.focus();
}

function syncCompact() {
  compact.value = Boolean(compactQuery?.matches);
  if (!compact.value) drawerOpen.value = false;
}

function go(id: string) {
  closeDrawer();
  if (id !== props.active) {
    emit("update:active", id);
    window.scrollTo({ top: 0, behavior: "auto" });
  }
}

function setLanguage(value: SegValue) {
  emit("update:language", String(value));
}

function onKey(event: KeyboardEvent) {
  if (event.key === "Escape" && drawerOpen.value) closeDrawer();
}

watch(
  () => props.theme,
  (next, prev) => {
    if (prev) document.documentElement.classList.remove(prev);
    document.documentElement.classList.add(next);
    initTheme();
  },
  { immediate: true },
);

onMounted(() => {
  window.addEventListener("keydown", onKey);
  compactQuery = window.matchMedia("(max-width: 860px)");
  compactQuery.addEventListener("change", syncCompact);
  syncCompact();
});
onBeforeUnmount(() => {
  window.removeEventListener("keydown", onKey);
  compactQuery?.removeEventListener("change", syncCompact);
});
</script>

<template>
  <div class="g-app" :class="theme" :data-drawer="drawerOpen ? 'open' : 'closed'">
    <a class="g-skip" href="#g-main">{{ ui.skip }}</a>

    <aside class="g-sidebar" :aria-label="ui.navigation" :inert="compact && !drawerOpen">
      <div class="g-brand">
        <span class="g-brand-mark"><slot name="emblem" /></span>
        <div class="g-brand-text">
          <div class="g-brand-title">{{ brandTitle }}</div>
          <div v-if="brandSubtitle" class="g-brand-sub">{{ brandSubtitle }}</div>
        </div>
        <button ref="closeBtn" type="button" class="g-btn g-btn--ghost g-btn--icon g-only-sm" :aria-label="ui.close" @click="closeDrawer">
          <GIcon name="x" />
        </button>
      </div>

      <slot name="sidebar-top" />

      <nav class="g-nav" :aria-label="ui.navigation">
        <div class="g-eyebrow g-nav-label">{{ ui.navigation }}</div>
        <button
          v-for="item in nav"
          :key="item.id"
          type="button"
          class="g-nav-item"
          :aria-current="item.id === active ? 'page' : undefined"
          @click="go(item.id)"
        >
          <GIcon :name="item.icon" />
          <span class="g-truncate">{{ item.label }}</span>
          <span
            v-if="item.badge !== undefined && item.badge !== null && item.badge !== ''"
            class="g-nav-badge"
            :data-tone="item.badgeTone ?? 'neutral'"
          >
            {{ item.badge }}
          </span>
        </button>
      </nav>

      <div class="g-only-sm g-sidebar-status"><slot name="status" /></div>
      <slot name="sidebar" />
      <div class="g-sidebar-footer"><slot name="sidebar-footer" /></div>
    </aside>

    <div class="g-scrim" aria-hidden="true" @click="closeDrawer" />

    <div class="g-main">
      <header class="g-topbar">
        <button
          ref="menuBtn"
          type="button"
          class="g-btn g-btn--ghost g-btn--icon g-menu-btn"
          :aria-label="ui.menu"
          :aria-expanded="drawerOpen"
          @click="openDrawer"
        >
          <GIcon name="menu" />
        </button>
        <nav class="g-crumbs" aria-label="Breadcrumb">
          <span v-if="crumbRoot" class="g-crumb-root g-hide-sm">{{ crumbRoot }}</span>
          <GIcon v-if="crumbRoot" name="chevron-right" :size="14" class="g-crumb-sep g-hide-sm" />
          <span class="g-crumb-current" aria-current="page">
            <span class="g-hide-sm">{{ current?.label }}</span>
            <span class="g-only-sm">{{ current?.short ?? current?.label }}</span>
          </span>
        </nav>
        <div class="g-topbar-status g-hide-sm"><slot name="status" /></div>
        <div class="g-topbar-spacer" />
        <div class="g-topbar-actions"><slot name="actions" /></div>
        <button
          type="button"
          class="g-btn g-btn--ghost g-btn--icon g-btn--sm g-theme-btn"
          :aria-label="themeToggleTitle"
          :aria-pressed="isDark"
          :title="themeToggleTitle"
          @click="toggleColorScheme"
        >
          <GIcon :name="isDark ? 'sun' : 'moon'" :size="15" />
        </button>
        <SegmentedControl
          :model-value="language"
          :options="langOptions"
          :aria-label="ui.language"
          size="sm"
          @update:model-value="setLanguage"
        />
      </header>
      <slot name="notice" />

      <main id="g-main" class="g-content" tabindex="-1">
        <slot />
      </main>

      <footer class="g-footer">
        <slot name="footer" />
      </footer>
    </div>

    <nav class="g-bottom-nav" :aria-label="ui.navigation">
      <button
        v-for="item in nav"
        :key="item.id"
        type="button"
        class="g-bn-item"
        :aria-current="item.id === active ? 'page' : undefined"
        @click="go(item.id)"
      >
        <span class="g-bn-icon">
          <GIcon :name="item.icon" :size="20" />
          <span
            v-if="item.badge !== undefined && item.badge !== null && item.badge !== ''"
            class="g-bn-badge"
            :data-tone="item.badgeTone ?? 'neutral'"
          >
            {{ item.badge }}
          </span>
        </span>
        <span class="g-bn-label">{{ item.short ?? item.label }}</span>
      </button>
    </nav>
  </div>
</template>
