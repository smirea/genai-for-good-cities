<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { GIcon } from "@genai-cities/genie-ui";
import { computed, nextTick, onBeforeUnmount, onMounted, ref } from "vue";
import { growthNote } from "../content-i18n.ts";
import {
  bundleOffsets,
  clampToFrame,
  fitProjection,
  placeLabels,
  smoothPath,
  type LabelRequest,
  type Point,
  type RouteLine,
} from "../corridor-geometry.ts";
import { focusFlagFor, loadProfile, neighborhoodName, routeColor, state, stopName, stopShortName, t, ui } from "../store.ts";
import type { BusStop, CorridorNeighborhood } from "../types.ts";

const wrap = ref<HTMLElement | null>(null);
const size = ref({ w: 860, h: 560 });
const hover = ref<{ x: number; y: number; title: string; lines: string[] } | null>(null);

const measureLabel = ref<SVGTextElement | null>(null);
const measureSelected = ref<SVGTextElement | null>(null);
const measureEpoch = ref(0);
const widthCache = new Map<string, number>();
const LABEL_PAD = 9;
const SELECTED_INSET = 16;

function labelWidth(text: string, selected: boolean): number {
  void measureEpoch.value;
  const key = `${selected ? "s" : "n"}|${text}`;
  let textW = widthCache.get(key);
  if (textW === undefined) {
    const el = selected ? measureSelected.value : measureLabel.value;
    textW = text.length * 6.3;
    if (el) {
      el.textContent = text;
      textW = el.getComputedTextLength();
      widthCache.set(key, textW);
    }
  }
  return textW + (selected ? SELECTED_INSET : LABEL_PAD) + LABEL_PAD;
}

function remeasure() {
  widthCache.clear();
  measureEpoch.value++;
}

let observer: ResizeObserver | null = null;
onMounted(() => {
  void nextTick(remeasure);
  void document.fonts?.ready.then(remeasure);
  const el = wrap.value;
  if (!el) return;
  const measure = () => {
    const w = Math.max(300, Math.round(el.clientWidth));
    const h = w < 480 ? Math.round(Math.max(380, w * 1.1)) : Math.round(Math.min(640, Math.max(420, w * 0.9)));
    size.value = { w, h };
  };
  measure();
  observer = new ResizeObserver(measure);
  observer.observe(el);
});
onBeforeUnmount(() => observer?.disconnect());

const compact = computed(() => size.value.w < 480);

const projection = computed(() => {
  const sp = state.spatial;
  const pts: Array<{ lon: number; lat: number }> = [];
  for (const r of sp?.routes ?? []) for (const s of r.stops) if (s.inside_pristina_jurisdiction) pts.push(s);
  for (const n of sp?.neighborhoods ?? []) pts.push(n);
  if (pts.length === 0) pts.push({ lon: 21.12, lat: 42.62 }, { lon: 21.2, lat: 42.68 });
  return fitProjection(pts, size.value.w, size.value.h, compact.value ? 34 : 64);
});

const routeOrder = computed(() => {
  const ids = (state.spatial?.routes ?? []).map((r) => r.route_id);
  return [...ids.filter((id) => id !== state.selectedRouteId), ...ids.filter((id) => id === state.selectedRouteId)];
});

interface StopNode {
  stop: BusStop;
  p: Point;
  routes: string[];
  exit: boolean;
}

const stopNodes = computed(() => {
  const nodes = new Map<string, StopNode>();
  const proj = projection.value;
  for (const r of state.spatial?.routes ?? []) {
    let prev: Point | null = null;
    for (const s of r.stops) {
      const raw = proj.project(s);
      let p = raw;
      let exit = false;
      if (!s.inside_pristina_jurisdiction && prev) {
        const clamped = clampToFrame(prev, raw, size.value.w, size.value.h, compact.value ? 18 : 26);
        p = clamped.point;
        exit = true;
      }
      const key = exit ? `${s.stop_id}@${r.route_id}` : s.stop_id;
      const node = nodes.get(key) ?? { stop: s, p, routes: [], exit };
      if (!node.routes.includes(r.route_id)) node.routes.push(r.route_id);
      nodes.set(key, node);
      prev = p;
    }
  }
  return nodes;
});

const lines = computed(() => {
  const input: RouteLine[] = (state.spatial?.routes ?? []).map((r) => {
    const keys: string[] = [];
    const points: Point[] = [];
    for (const s of r.stops) {
      const key = s.inside_pristina_jurisdiction ? s.stop_id : `${s.stop_id}@${r.route_id}`;
      const node = stopNodes.value.get(key);
      if (!node) continue;
      keys.push(key);
      points.push(node.p);
    }
    return { id: r.route_id, keys, points };
  });
  const offsets = bundleOffsets(input, compact.value ? 2.6 : 3.6);
  return input.map((line) => {
    const route = state.spatial?.routes.find((r) => r.route_id === line.id);
    const pts = offsets.get(line.id) ?? line.points;
    const exitIdx = route ? route.stops.findIndex((s) => !s.inside_pristina_jurisdiction) : -1;
    const inside = exitIdx > 0 ? pts.slice(0, exitIdx) : pts;
    const outside = exitIdx > 0 ? pts.slice(exitIdx - 1) : [];
    return {
      id: line.id,
      d: smoothPath(inside, 14),
      exitD: outside.length > 1 ? smoothPath(outside, 8) : "",
      stale: route?.data_status === "insufficient_evidence",
      color: routeColor(line.id),
    };
  });
});

const orderedLines = computed(() => routeOrder.value.map((id) => lines.value.find((l) => l.id === id)).filter((l) => l !== undefined));

const catchmentPx = computed(() => state.catchmentM * projection.value.pxPerMeter);

const interiorStops = computed(() => [...stopNodes.value.values()].filter((n) => !n.exit));
const exitStops = computed(() => [...stopNodes.value.values()].filter((n) => n.exit));
const selectedStopIds = computed(() => {
  const r = state.spatial?.routes.find((x) => x.route_id === state.selectedRouteId);
  return new Set(r?.stops.map((s) => s.stop_id) ?? []);
});

const neighborhoods = computed(() =>
  (state.spatial?.neighborhoods ?? []).map((n) => ({
    n,
    p: projection.value.project(n),
    flagged: state.flags.some((f) => f.location_type === "neighborhood" && f.location_id === n.neighborhood_id),
  })),
);

const labels = computed(() => {
  const reqs: LabelRequest[] = [];
  for (const node of stopNodes.value.values()) {
    const onSelected = node.routes.includes(state.selectedRouteId);
    const text = node.exit ? `${stopShortName(node.stop)} ↗` : stopShortName(node.stop);
    reqs.push({
      id: node.exit ? `${node.stop.stop_id}@${node.routes[0]}` : node.stop.stop_id,
      x: node.p.x,
      y: node.p.y,
      w: labelWidth(text, onSelected),
      text,
      priority: (onSelected ? 100 : 0) + node.routes.length * 4 + (node.exit ? 2 : 0),
      gap: 9,
    });
  }
  for (const { n, p } of neighborhoods.value) {
    if (!n.outside_catchment) continue;
    const text = `${neighborhoodName(n)} · ${Math.round(n.nearest_stop_distance_m)} ${ui.value.meters}`;
    reqs.push({
      id: `nb:${n.neighborhood_id}`,
      x: p.x,
      y: p.y,
      w: labelWidth(text, false),
      text,
      priority: 60,
      gap: 11,
    });
  }
  const obstacles = [...interiorStops.value.map((s) => s.p), ...neighborhoods.value.map((x) => x.p)];
  return placeLabels(reqs, obstacles, size.value.w, size.value.h, 20, compact.value ? 3 : 6);
});

const labelMeta = computed(() => {
  const m = new Map<string, { selected: boolean; kind: "stop" | "exit" | "gap" }>();
  for (const node of stopNodes.value.values()) {
    const id = node.exit ? `${node.stop.stop_id}@${node.routes[0]}` : node.stop.stop_id;
    m.set(id, { selected: node.routes.includes(state.selectedRouteId), kind: node.exit ? "exit" : "stop" });
  }
  for (const { n } of neighborhoods.value) m.set(`nb:${n.neighborhood_id}`, { selected: false, kind: "gap" });
  return m;
});

const scaleBar = computed(() => {
  const ppm = projection.value.pxPerMeter;
  const meters = ppm * 1000 > 140 ? 500 : 1000;
  return { meters, px: meters * ppm };
});

const gridLines = computed(() => {
  const step = 1000 * projection.value.pxPerMeter;
  const xs: number[] = [];
  const ys: number[] = [];
  if (step < 12) return { xs, ys };
  for (let x = (size.value.w / 2) % step; x < size.value.w; x += step) xs.push(x);
  for (let y = (size.value.h / 2) % step; y < size.value.h; y += step) ys.push(y);
  return { xs, ys };
});

const routeOptions = computed(() =>
  (state.spatial?.routes ?? []).map((r) => ({ id: r.route_id, color: routeColor(r.route_id), stale: r.data_status === "insufficient_evidence" })),
);

function selectRoute(id: string) {
  if (id !== state.selectedRouteId) void loadProfile(id);
}

function pointerFor(event: PointerEvent | MouseEvent) {
  const rect = wrap.value?.getBoundingClientRect();
  if (!rect) return { x: 0, y: 0 };
  return { x: event.clientX - rect.left, y: event.clientY - rect.top };
}

function hoverStop(event: PointerEvent, node: StopNode) {
  const { x, y } = pointerFor(event);
  const lineList = node.routes.map((r) => `${t.value.profiles.linePrefix} ${r}`).join(" · ");
  hover.value = {
    x,
    y,
    title: stopName(node.stop),
    lines: [
      lineList,
      node.stop.inside_pristina_jurisdiction ? t.value.profiles.inJurisdiction : t.value.profiles.outsideJurisdiction,
      `${node.stop.lat.toFixed(4)}, ${node.stop.lon.toFixed(4)}`,
    ],
  };
}

function hoverNeighborhood(event: PointerEvent, n: CorridorNeighborhood) {
  const { x, y } = pointerFor(event);
  hover.value = {
    x,
    y,
    title: neighborhoodName(n),
    lines: [
      `${ui.value.nearestStop}: ${Math.round(n.nearest_stop_distance_m)} ${ui.value.meters}`,
      `${t.value.profiles.complaints30d}: ${n.complaints_30d_display}`,
      growthNote(n.neighborhood_id, state.locale, n.growth_note),
    ],
  };
}

function hoverRoute(event: PointerEvent, id: string) {
  const { x, y } = pointerFor(event);
  const r = state.routes.find((x) => x.route_id === id);
  hover.value = {
    x,
    y,
    title: `${t.value.profiles.linePrefix} ${id}`,
    lines: r
      ? [
          r.data_status === "insufficient_evidence"
            ? t.value.profiles.insufficientEvidence
            : `${t.value.profiles.headwayVariance}: ${r.headway_variance_pct ?? "—"}% · ${t.value.profiles.peakDelay}: ${r.mean_peak_delay_min ?? "—"} ${ui.value.minutes}`,
        ]
      : [],
  };
}

const tooltipStyle = computed(() => {
  if (!hover.value) return {};
  const left = Math.min(hover.value.x + 14, size.value.w - 250);
  const top = hover.value.y + 14 > size.value.h - 110 ? hover.value.y - 104 : hover.value.y + 14;
  return { left: `${Math.max(8, left)}px`, top: `${Math.max(8, top)}px` };
});
</script>

<template>
  <section class="cmap g-night" :aria-label="t.profiles.mapHeading">
    <header class="cmap-bar">
      <div class="cmap-routes" role="group" :aria-label="ui.lines">
        <button
          v-for="r in routeOptions"
          :key="r.id"
          type="button"
          class="cmap-line"
          :class="{ 'is-on': r.id === state.selectedRouteId, 'is-stale': r.stale }"
          :style="{ '--line': r.color }"
          :aria-pressed="r.id === state.selectedRouteId"
          @click="selectRoute(r.id)"
        >
          <i aria-hidden="true" />{{ r.id }}
        </button>
      </div>
    </header>

    <div ref="wrap" class="cmap-canvas" @pointerleave="hover = null">
      <svg
        :viewBox="`0 0 ${size.w} ${size.h}`"
        :width="size.w"
        :height="size.h"
        role="img"
        :aria-label="t.profiles.mapHeading"
        class="cmap-svg"
      >
        <defs>
          <filter id="cmap-glow" x="-50%" y="-50%" width="200%" height="200%">
            <feGaussianBlur stdDeviation="5" />
          </filter>
          <radialGradient id="cmap-vignette" cx="50%" cy="45%" r="70%">
            <stop offset="60%" stop-color="#000" stop-opacity="0" />
            <stop offset="100%" stop-color="#000" stop-opacity="0.35" />
          </radialGradient>
        </defs>

        <g class="cmap-grid" aria-hidden="true">
          <line v-for="x in gridLines.xs" :key="`gx${x}`" :x1="x" :x2="x" y1="0" :y2="size.h" />
          <line v-for="y in gridLines.ys" :key="`gy${y}`" :y1="y" :y2="y" x1="0" :x2="size.w" />
        </g>

        <g class="cmap-catchments" aria-hidden="true">
          <circle v-for="node in interiorStops" :key="`c${node.stop.stop_id}`" :cx="node.p.x" :cy="node.p.y" :style="{ r: `${catchmentPx}px` }" />
        </g>
        <g aria-hidden="true">
          <circle
            v-for="node in interiorStops.filter((n) => selectedStopIds.has(n.stop.stop_id))"
            :key="`cr${node.stop.stop_id}`"
            class="cmap-ring"
            :cx="node.p.x"
            :cy="node.p.y"
            :stroke="routeColor(state.selectedRouteId)"
            :style="{ r: `${catchmentPx}px` }"
          />
        </g>

        <g v-for="line in orderedLines" :key="line.id" class="cmap-route" :class="{ 'is-dim': line.id !== state.selectedRouteId, 'is-on': line.id === state.selectedRouteId }">
          <path v-if="line.id === state.selectedRouteId" :d="line.d" class="cmap-halo" :stroke="line.color" filter="url(#cmap-glow)" />
          <path v-if="line.exitD" :d="line.exitD" class="cmap-exit-path" :stroke="line.color" />
          <path :d="line.d" class="cmap-path" :class="{ 'is-stale': line.stale }" :stroke="line.color" />
          <path
            :d="line.d"
            class="cmap-hit"
            role="button"
            tabindex="-1"
            :aria-label="`${t.profiles.linePrefix} ${line.id}`"
            @click="selectRoute(line.id)"
            @pointermove="hoverRoute($event, line.id)"
            @pointerleave="hover = null"
          />
        </g>

        <g
          v-for="{ n, p, flagged } in neighborhoods"
          :key="n.neighborhood_id"
          class="cmap-nb"
          :class="{ 'is-gap': n.outside_catchment, 'is-flagged': flagged }"
          :transform="`translate(${p.x} ${p.y})`"
          @pointermove="hoverNeighborhood($event, n)"
          @pointerleave="hover = null"
          @click="flagged && focusFlagFor('neighborhood', n.neighborhood_id)"
        >
          <circle v-if="n.outside_catchment" class="cmap-pulse" r="7" />
          <rect x="-5" y="-5" width="10" height="10" rx="2" transform="rotate(45)" />
        </g>

        <g
          v-for="node in exitStops"
          :key="`x${node.stop.stop_id}${node.routes[0]}`"
          class="cmap-exit"
          :class="{ 'is-dim': !node.routes.includes(state.selectedRouteId) }"
          :transform="`translate(${node.p.x} ${node.p.y})`"
          @pointermove="hoverStop($event, node)"
          @pointerleave="hover = null"
        >
          <circle r="6" :stroke="routeColor(node.routes[0] ?? '')" />
          <path d="M-2.5 2.5 2.5 -2.5 M-0.5 -2.5 H2.5 V0.5" />
        </g>

        <g
          v-for="node in interiorStops"
          :key="`s${node.stop.stop_id}`"
          class="cmap-stop"
          :class="{ 'is-hub': node.routes.length > 1, 'is-dim': !node.routes.includes(state.selectedRouteId) }"
          :transform="`translate(${node.p.x} ${node.p.y})`"
          @pointermove="hoverStop($event, node)"
          @pointerleave="hover = null"
          @click="!node.routes.includes(state.selectedRouteId) && node.routes[0] && selectRoute(node.routes[0])"
        >
          <circle :r="node.routes.length > 1 ? 5.5 : 4" :stroke="node.routes.length > 1 ? '#0b1220' : routeColor(node.routes[0] ?? '')" />
        </g>

        <g class="cmap-labels" aria-hidden="true">
          <g
            v-for="label in labels"
            :key="label.id"
            class="cmap-label"
            :class="[`is-${labelMeta.get(label.id)?.kind}`, { 'is-sel': labelMeta.get(label.id)?.selected }]"
            :transform="`translate(${label.x} ${label.y})`"
          >
            <rect :width="label.w" :height="label.h" rx="10" />
            <circle v-if="labelMeta.get(label.id)?.selected" cx="9" :cy="label.h / 2" r="3" :fill="routeColor(state.selectedRouteId)" />
            <text :x="labelMeta.get(label.id)?.selected ? SELECTED_INSET : LABEL_PAD" :y="label.h / 2 + 3.8">{{ label.text }}</text>
          </g>
        </g>
        <g aria-hidden="true" visibility="hidden">
          <g class="cmap-label"><text ref="measureLabel" /></g>
          <g class="cmap-label is-sel"><text ref="measureSelected" /></g>
        </g>

        <rect :width="size.w" :height="size.h" fill="url(#cmap-vignette)" pointer-events="none" />

        <g class="cmap-scale" :transform="`translate(18 ${size.h - 26})`" aria-hidden="true">
          <rect :width="scaleBar.px" height="4" rx="2" />
          <text x="0" y="-6">{{ scaleBar.meters >= 1000 ? `1 ${ui.kilometers}` : `500 ${ui.meters}` }}</text>
        </g>
        <g class="cmap-north" :transform="`translate(${size.w - 26} 26)`" aria-hidden="true">
          <circle r="13" />
          <path d="M0 -8 L4 4 L0 1.5 L-4 4 Z" />
        </g>
      </svg>

      <Transition name="g-fade">
        <div v-if="hover" class="cmap-tip g-night-glass" :style="tooltipStyle" role="status">
          <strong>{{ hover.title }}</strong>
          <span v-for="(line, i) in hover.lines" :key="i">{{ line }}</span>
        </div>
      </Transition>
    </div>

    <footer class="cmap-foot">
      <label class="cmap-slider">
        <span class="g-eyebrow">{{ t.profiles.catchmentRadiusLabel }}</span>
        <input
          v-model.number="state.catchmentM"
          class="g-range"
          type="range"
          min="200"
          max="1500"
          step="50"
          :style="{ '--range-track': `linear-gradient(90deg, #7dd3fc ${((state.catchmentM - 200) / 1300) * 100}%, rgba(255,255,255,0.14) 0)` }"
        />
        <output class="cmap-slider-val g-num">{{ state.catchmentM }} {{ ui.meters }}</output>
      </label>
      <ul class="cmap-legend">
        <li><i class="lg-hub" />{{ ui.legendInterchange }}</li>
        <li><i class="lg-gap" />{{ ui.legendGap }}</li>
        <li><i class="lg-ok" />{{ ui.legendCovered }}</li>
        <li><i class="lg-exit" />{{ ui.legendExit }}</li>
        <li><i class="lg-stale" />{{ ui.legendStale }}</li>
      </ul>
      <span class="cmap-borders"><GIcon name="shield-check" :size="13" />{{ ui.noBorders }}</span>
    </footer>
  </section>
</template>

<style scoped>
.cmap {
  display: flex;
  flex-direction: column;
}

.cmap-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 10px 12px;
  border-bottom: 1px solid rgba(255, 255, 255, 0.07);
}

.cmap-routes {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  min-width: 0;
}

.cmap-line {
  flex: none;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 28px;
  padding: 0 10px 0 8px;
  border-radius: 8px;
  border: 1px solid rgba(255, 255, 255, 0.1);
  background: rgba(255, 255, 255, 0.04);
  color: var(--g-night-ink-2);
  font-size: 12.5px;
  font-weight: 650;
  font-variant-numeric: tabular-nums;
  cursor: pointer;
  transition: background 0.15s, color 0.15s, border-color 0.15s, box-shadow 0.2s;
}

.cmap-line i {
  width: 14px;
  height: 4px;
  border-radius: 2px;
  background: var(--line);
}

.cmap-line.is-stale i {
  background: repeating-linear-gradient(90deg, var(--line) 0 3px, transparent 3px 5px);
}

.cmap-line:hover {
  color: #fff;
  background: rgba(255, 255, 255, 0.08);
}

.cmap-line.is-on {
  color: #fff;
  border-color: color-mix(in srgb, var(--line) 70%, transparent);
  background: color-mix(in srgb, var(--line) 18%, transparent);
  box-shadow: 0 0 18px -4px var(--line);
}

.cmap-canvas {
  position: relative;
  min-height: 380px;
}

.cmap-svg {
  display: block;
  width: 100%;
  height: auto;
  user-select: none;
}

.cmap-grid line {
  stroke: rgba(148, 163, 184, 0.07);
  stroke-width: 1;
}

.cmap-catchments {
  fill: #7dd3fc;
  opacity: 0.09;
}

.cmap-catchments circle,
.cmap-ring {
  transition: r 0.35s var(--g-ease);
}

.cmap-ring {
  fill: none;
  stroke-width: 1.2;
  stroke-dasharray: 3 4;
  opacity: 0.75;
  animation: cmap-dash 14s linear infinite;
}

@keyframes cmap-dash {
  to {
    stroke-dashoffset: -140;
  }
}

.cmap-route {
  transition: opacity 0.25s;
}

.cmap-route.is-dim {
  opacity: 0.38;
}

.cmap-path {
  fill: none;
  stroke-width: 3.4;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.cmap-route.is-on .cmap-path {
  stroke-width: 5;
}

.cmap-path.is-stale {
  stroke-dasharray: 2 7;
}

.cmap-halo {
  fill: none;
  stroke-width: 14;
  stroke-linecap: round;
  stroke-linejoin: round;
  opacity: 0.55;
  animation: cmap-breathe 3.2s ease-in-out infinite;
}

@keyframes cmap-breathe {
  50% {
    opacity: 0.3;
  }
}

.cmap-exit-path {
  fill: none;
  stroke-width: 2;
  stroke-dasharray: 1 5;
  stroke-linecap: round;
  opacity: 0.85;
}

.cmap-hit {
  fill: none;
  stroke: transparent;
  stroke-width: 18;
  stroke-linecap: round;
  cursor: pointer;
  outline: none;
}

.cmap-stop {
  cursor: pointer;
  transition: opacity 0.2s;
}

.cmap-stop circle {
  fill: #f8fafc;
  stroke-width: 2.2;
}

.cmap-stop.is-hub circle {
  stroke: #0b1220;
  stroke-width: 2.5;
  filter: drop-shadow(0 0 0 #fff);
}

.cmap-stop.is-hub circle {
  paint-order: stroke;
}

.cmap-stop.is-dim {
  opacity: 0.7;
}

.cmap-exit circle {
  fill: rgba(8, 14, 26, 0.9);
  stroke-width: 1.6;
  stroke-dasharray: 2 2.5;
}

.cmap-exit path {
  fill: none;
  stroke: #e2e8f0;
  stroke-width: 1.4;
  stroke-linecap: round;
}

.cmap-exit.is-dim {
  opacity: 0.5;
}

.cmap-nb rect {
  fill: #34d399;
  stroke: rgba(6, 20, 14, 0.9);
  stroke-width: 1.5;
}

.cmap-nb.is-gap rect {
  fill: #fbbf24;
}

.cmap-nb.is-flagged {
  cursor: pointer;
}

.cmap-pulse {
  fill: none;
  stroke: #fbbf24;
  stroke-width: 1.5;
  transform-origin: center;
  transform-box: fill-box;
  animation: cmap-pulse 2.4s var(--g-ease) infinite;
}

@keyframes cmap-pulse {
  0% {
    transform: scale(0.7);
    opacity: 0.9;
  }
  100% {
    transform: scale(2.8);
    opacity: 0;
  }
}

.cmap-label rect {
  fill: rgba(8, 13, 24, 0.82);
  stroke: rgba(255, 255, 255, 0.1);
}

.cmap-label text {
  fill: #cbd5e1;
  font-size: 11px;
  font-weight: 560;
  letter-spacing: 0.005em;
}

.cmap-label.is-sel rect {
  fill: rgba(15, 23, 42, 0.94);
  stroke: rgba(255, 255, 255, 0.22);
}

.cmap-label.is-sel text {
  fill: #fff;
  font-weight: 620;
}

.cmap-label.is-gap rect {
  fill: rgba(66, 42, 6, 0.86);
  stroke: rgba(251, 191, 36, 0.45);
}

.cmap-label.is-gap text {
  fill: #fde68a;
}

.cmap-label.is-exit text {
  fill: #94a3b8;
  font-style: italic;
}

.cmap-scale rect {
  fill: rgba(226, 232, 240, 0.75);
}

.cmap-scale text {
  fill: #94a3b8;
  font-size: 10.5px;
  font-weight: 600;
}

.cmap-north circle {
  fill: rgba(255, 255, 255, 0.05);
  stroke: rgba(255, 255, 255, 0.14);
}

.cmap-north path {
  fill: #e2e8f0;
}

.cmap-tip {
  position: absolute;
  z-index: 3;
  display: flex;
  flex-direction: column;
  gap: 2px;
  max-width: 250px;
  padding: 9px 11px;
  font-size: 11.5px;
  line-height: 1.45;
  color: #cbd5e1;
  pointer-events: none;
}

.cmap-tip strong {
  color: #fff;
  font-size: 12.5px;
  font-weight: 650;
}

.cmap-foot {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px 22px;
  padding: 11px 14px 13px;
  border-top: 1px solid rgba(255, 255, 255, 0.07);
}

.cmap-slider {
  display: flex;
  align-items: center;
  gap: 10px;
  flex: 1 1 260px;
  max-width: 360px;
}

.cmap-slider .g-range {
  flex: 1;
}

.cmap-slider .g-range::-webkit-slider-thumb {
  border-color: #7dd3fc;
  background: #0b1220;
}

.cmap-slider .g-range::-moz-range-thumb {
  border-color: #7dd3fc;
  background: #0b1220;
}

.cmap-slider-val {
  min-width: 58px;
  font-size: 12.5px;
  font-weight: 650;
  color: #fff;
  text-align: right;
}

.cmap-legend {
  display: flex;
  flex-wrap: wrap;
  gap: 6px 14px;
  margin: 0;
  padding: 0;
  list-style: none;
  font-size: 11.5px;
  color: var(--g-night-ink-2);
}

.cmap-legend li {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.cmap-legend i {
  display: inline-block;
  width: 10px;
  height: 10px;
}

.lg-hub {
  border-radius: 50%;
  background: #f8fafc;
  box-shadow: inset 0 0 0 2.5px #0b1220, 0 0 0 1px #f8fafc;
}

.lg-gap,
.lg-ok {
  width: 8px !important;
  height: 8px !important;
  transform: rotate(45deg);
  border-radius: 1.5px;
  background: #fbbf24;
}

.lg-ok {
  background: #34d399;
}

.lg-exit {
  border-radius: 50%;
  border: 1.5px dashed #94a3b8;
}

.lg-stale {
  width: 18px !important;
  height: 3px !important;
  background: repeating-linear-gradient(90deg, #94a3b8 0 3px, transparent 3px 6px);
}

.cmap-borders {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  margin-left: auto;
  font-size: 11.5px;
  font-weight: 600;
  color: #86efac;
}

@media (max-width: 640px) {
  .cmap-bar {
    flex-direction: column;
    align-items: stretch;
  }
  .cmap-borders {
    margin-left: 0;
  }
  .cmap-slider {
    max-width: none;
  }
}
</style>
