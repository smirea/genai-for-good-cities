// SPDX-License-Identifier: Apache-2.0
export { GenieBffClient, HttpError } from "./apiClient.ts";
export type { ChatLabels, ChatMetadata, ChatTurnResult, SourceDocumentChip } from "./apiClient.ts";
export { ICONS, type IconName } from "./icons.ts";
export { parseRichText, type RichBlock, type RichInline } from "./markdown.ts";
export type { SegOption, SegValue, ShellLabels, ShellLanguage, ShellNavItem, Tone } from "./ui-types.ts";
export { initTheme, resolvedTheme, setThemePreference, toggleTheme, useTheme, type ResolvedTheme, type ThemePreference } from "./theme.ts";
export { createToaster, describeError, errorText, formatNumber, type ErrorInfo, type ToastItem, type ToastTone } from "./utils.ts";
export { default as AppShell } from "./components/AppShell.vue";
export { default as EmptyState } from "./components/EmptyState.vue";
export { default as GenieChatPanel } from "./components/GenieChatPanel.vue";
export { default as GIcon } from "./components/Icon.vue";
export { default as GovernanceNotice } from "./components/GovernanceNotice.vue";
export { default as ProgressRing } from "./components/ProgressRing.vue";
export { default as SegmentedControl } from "./components/SegmentedControl.vue";
export { default as SlideOver } from "./components/SlideOver.vue";
export { default as ThresholdMeter } from "./components/ThresholdMeter.vue";
export { default as ToastStack } from "./components/ToastStack.vue";
