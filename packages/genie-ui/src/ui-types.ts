// SPDX-License-Identifier: Apache-2.0
export type Tone = "accent" | "ok" | "warn" | "danger" | "neutral" | "info";

export interface ShellNavItem {
  id: string;
  label: string;
  short?: string;
  icon: string;
  badge?: string | number | null;
  badgeTone?: Tone;
}

export interface ShellLanguage {
  code: string;
  label: string;
  title?: string;
}

export interface ShellLabels {
  menu: string;
  close: string;
  language: string;
  navigation: string;
  skip: string;
  themeToDark?: string;
  themeToLight?: string;
  themeLabel?: string;
}

export type SegValue = string | number | boolean | null;

export interface SegOption {
  value: SegValue;
  label: string;
  title?: string;
  disabled?: boolean;
}
