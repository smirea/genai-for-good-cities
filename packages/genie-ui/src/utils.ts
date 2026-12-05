// SPDX-License-Identifier: Apache-2.0
import { reactive } from "vue";
import { HttpError } from "./apiClient.ts";

export interface ErrorInfo {
  status: number | null;
  message: string;
}

export function describeError(err: unknown): ErrorInfo {
  if (err instanceof HttpError) {
    return { status: err.status, message: err.detail };
  }
  if (err instanceof Error) {
    const match = /HTTP (\d{3})/.exec(err.message);
    return { status: match ? Number(match[1]) : null, message: err.message };
  }
  return { status: null, message: String(err) };
}

export function errorText(err: unknown): string {
  const info = describeError(err);
  return info.status ? `HTTP ${info.status} · ${info.message}` : info.message;
}

export type ToastTone = "ok" | "error" | "info";

export interface ToastItem {
  id: number;
  tone: ToastTone;
  title?: string;
  text: string;
}

export function createToaster() {
  const items = reactive<ToastItem[]>([]);
  let seq = 0;

  function dismiss(id: number) {
    const idx = items.findIndex((t) => t.id === id);
    if (idx >= 0) items.splice(idx, 1);
  }

  function push(text: string, tone: ToastTone = "ok", title?: string) {
    const id = ++seq;
    items.push({ id, tone, text, title });
    if (items.length > 4) items.shift();
    setTimeout(() => dismiss(id), tone === "error" ? 9000 : 4200);
  }

  return { items, push, dismiss };
}

export function formatNumber(value: number, locale: string, digits = 0): string {
  return value.toLocaleString(locale, { minimumFractionDigits: digits, maximumFractionDigits: digits });
}
