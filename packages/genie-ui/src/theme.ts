// SPDX-License-Identifier: Apache-2.0
import { computed, ref } from "vue";

export type ThemePreference = "system" | "light" | "dark";
export type ResolvedTheme = "light" | "dark";

const STORAGE_KEY = "genie-theme";

function readStored(): ThemePreference {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (raw === "light" || raw === "dark" || raw === "system") return raw;
  } catch {
    // Storage unavailable (private mode or sandboxed frame)
  }
  return "system";
}

function readSystem(): ResolvedTheme {
  try {
    return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
  } catch {
    return "light";
  }
}

const preference = ref<ThemePreference>("system");
const systemTheme = ref<ResolvedTheme>("light");
let initialized = false;

export const resolvedTheme = computed<ResolvedTheme>(() =>
  preference.value === "system" ? systemTheme.value : preference.value,
);

function syncDocument(): void {
  if (typeof document === "undefined") return;
  const root = document.documentElement;
  if (preference.value === "system") {
    root.removeAttribute("data-theme");
  } else {
    root.dataset.theme = preference.value;
  }
  const meta = document.querySelector<HTMLMetaElement>('meta[name="theme-color"]');
  if (meta) {
    const canvas = getComputedStyle(root).getPropertyValue("--g-canvas").trim();
    if (canvas) meta.content = canvas;
  }
}

export function initTheme(): void {
  if (typeof window === "undefined") return;
  if (!initialized) {
    initialized = true;
    preference.value = readStored();
    systemTheme.value = readSystem();
    const mq = window.matchMedia("(prefers-color-scheme: dark)");
    mq.addEventListener("change", (ev) => {
      systemTheme.value = ev.matches ? "dark" : "light";
      syncDocument();
    });
  }
  syncDocument();
}

export function setThemePreference(next: ThemePreference): void {
  preference.value = next;
  try {
    if (next === "system") window.localStorage.removeItem(STORAGE_KEY);
    else window.localStorage.setItem(STORAGE_KEY, next);
  } catch {
    // Ignore storage quota errors
  }
  syncDocument();
}

export function toggleTheme(): void {
  setThemePreference(resolvedTheme.value === "dark" ? "light" : "dark");
}

export function useTheme() {
  initTheme();
  return {
    preference,
    resolved: resolvedTheme,
    setTheme: setThemePreference,
    toggle: toggleTheme,
  };
}
