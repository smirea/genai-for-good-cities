<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { MAP_H, MAP_W, PX_PER_M, pointOf, project, ringPoints, unproject } from "../geo.ts";
import { effectiveStatus, munName, setPoint, state, treeFeatures, ui, zoneFeatures } from "../store.ts";

interface Box {
  x: number;
  y: number;
  w: number;
  h: number;
}

const svg = ref<SVGSVGElement | null>(null);

const query = computed(() => project(state.spatial.lon, state.spatial.lat));
const radiusPx = computed(() => state.spatial.radius * PX_PER_M);

const target = computed<Box>(() => {
  if (state.spatial.zoom === "city") return { x: 0, y: 0, w: MAP_W, h: MAP_H };
  const w = Math.max(radiusPx.value * 2.8, 40);
  const h = w * (MAP_H / MAP_W);
  return { x: query.value.x - w / 2, y: query.value.y - h / 2, w, h };
});

const vb = ref<Box>({ ...target.value });
let raf = 0;

watch(target, (to) => {
  cancelAnimationFrame(raf);
  if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
    vb.value = to;
    return;
  }
  const from = { ...vb.value };
  const t0 = performance.now();
  const step = (now: number) => {
    const p = Math.min(1, (now - t0) / 460);
    const e = 1 - (1 - p) ** 3;
    vb.value = {
      x: from.x + (to.x - from.x) * e,
      y: from.y + (to.y - from.y) * e,
      w: from.w + (to.w - from.w) * e,
      h: from.h + (to.h - from.h) * e,
    };
    if (p < 1) raf = requestAnimationFrame(step);
  };
  raf = requestAnimationFrame(step);
});

const renderedW = ref(MAP_W);
let observer: ResizeObserver | null = null;

onMounted(() => {
  observer = new ResizeObserver(([entry]) => {
    if (entry && entry.contentRect.width > 0) renderedW.value = entry.contentRect.width;
  });
  if (svg.value) observer.observe(svg.value);
});

onBeforeUnmount(() => {
  cancelAnimationFrame(raf);
  observer?.disconnect();
});

const k = computed(() => vb.value.w / renderedW.value);
const viewMeters = computed(() => vb.value.w / PX_PER_M);

const gridM = computed(() => {
  const m = viewMeters.value;
  return m > 6000 ? 1000 : m > 2500 ? 500 : m > 1000 ? 200 : 100;
});

function gridLines(start: number, size: number) {
  const step = gridM.value * PX_PER_M;
  const out: number[] = [];
  for (let v = Math.ceil(start / step) * step; v <= start + size; v += step) out.push(v);
  return out;
}

const gridX = computed(() => gridLines(vb.value.x, vb.value.w));
const gridY = computed(() => gridLines(vb.value.y, vb.value.h));

const scale = computed(() => {
  const options = [50, 100, 200, 500, 1000, 2000, 5000];
  const m = [...options].reverse().find((o) => (o * PX_PER_M) / vb.value.w <= 0.2) ?? 50;
  return { pct: ((m * PX_PER_M) / vb.value.w) * 100, label: m >= 1000 ? `${m / 1000} km` : `${m} m` };
});

function inRange(x: number, y: number) {
  return Math.hypot(x - query.value.x, y - query.value.y) <= radiusPx.value;
}

const trees = computed(() =>
  treeFeatures.value.flatMap((f) => {
    const pt = pointOf(f.geometry.coordinates);
    if (!pt) return [];
    const { x, y } = project(pt.lon, pt.lat);
    return [
      {
        id: String(f.properties.tree_id),
        x,
        y,
        pt,
        active: f.properties.status === "active",
        species: String(f.properties.species_canonical ?? ""),
        hit: inRange(x, y),
      },
    ];
  }),
);

const zones = computed(() =>
  zoneFeatures.value.map((f) => ({
    id: String(f.properties.zone_id),
    name: String(f.properties.name ?? ""),
    points: ringPoints(f.geometry.coordinates),
  })),
);

const obligations = computed(() =>
  state.obligations.map((o) => {
    const { x, y } = project(o.lon, o.lat);
    return { o, x, y, overdue: effectiveStatus(o) === "overdue", hit: inRange(x, y) };
  }),
);

const munis = computed(() =>
  (state.impact?.municipalities ?? []).flatMap((m) => {
    if (!m.centroid) return [];
    const { x, y } = project(m.centroid.lon, m.centroid.lat);
    return [{ id: m.municipality_id, name: munName(m), x, y, uhi: m.uhi_delta_c }];
  }),
);

function onClick(e: MouseEvent) {
  const ctm = svg.value?.getScreenCTM();
  if (!ctm) return;
  const p = new DOMPoint(e.clientX, e.clientY).matrixTransform(ctm.inverse());
  const { lon, lat } = unproject(p.x, p.y);
  setPoint(lon, lat);
}
</script>

<template>
  <div class="map-wrap" :style="{ aspectRatio: `${MAP_W} / ${MAP_H}` }">
    <svg
      ref="svg"
      class="map"
      :viewBox="`${vb.x} ${vb.y} ${vb.w} ${vb.h}`"
      preserveAspectRatio="xMidYMid slice"
      role="img"
      :aria-label="ui.mapAria"
      @click="onClick"
    >
      <defs>
        <pattern id="sk-hatch" width="6" height="6" patternUnits="userSpaceOnUse" :patternTransform="`rotate(45) scale(${k})`">
          <rect width="6" height="6" fill="rgba(31, 157, 95, 0.16)" />
          <line x1="0" y1="0" x2="0" y2="6" stroke="rgba(23, 120, 74, 0.35)" stroke-width="2" />
        </pattern>
        <radialGradient id="sk-heat">
          <stop offset="0" stop-color="#f97316" stop-opacity="0.42" />
          <stop offset="1" stop-color="#f97316" stop-opacity="0" />
        </radialGradient>
      </defs>

      <rect :x="vb.x" :y="vb.y" :width="vb.w" :height="vb.h" class="map-bg" />
      <g class="grid">
        <line v-for="x in gridX" :key="`x${x}`" :x1="x" :x2="x" :y1="vb.y" :y2="vb.y + vb.h" />
        <line v-for="y in gridY" :key="`y${y}`" :y1="y" :y2="y" :x1="vb.x" :x2="vb.x + vb.w" />
      </g>

      <g v-if="state.spatial.heat" class="heat">
        <circle v-for="m in munis" :key="`h${m.id}`" :cx="m.x" :cy="m.y" :r="18 + m.uhi * 16" fill="url(#sk-heat)" />
      </g>

      <g class="zones">
        <polygon v-for="z in zones" :key="z.id" :points="z.points" fill="url(#sk-hatch)" class="zone">
          <title>{{ z.name }}</title>
        </polygon>
      </g>

      <g v-if="viewMeters > 2500" class="munis" aria-hidden="true">
        <text
          v-for="m in munis"
          :key="m.id"
          :x="m.x"
          :y="m.y"
          :font-size="10.5 * k"
          :stroke-width="3 * k"
          class="muni-label"
        >
          {{ m.name }}
        </text>
      </g>

      <circle :cx="query.x" :cy="query.y" :r="radiusPx" class="radius-fill" />
      <circle :cx="query.x" :cy="query.y" :r="radiusPx" class="radius-ring" />

      <g class="query" :transform="`translate(${query.x} ${query.y}) scale(${k})`" aria-hidden="true">
        <circle r="9" class="query-halo" />
        <circle r="4.5" class="query-dot" />
        <path d="M-15 0h-6M15 0h6M0 -15v-6M0 15v6" class="query-tick" />
      </g>

      <g class="trees">
        <g
          v-for="tr in trees"
          :key="tr.id"
          class="tree"
          :class="{ 'is-removed': !tr.active, 'is-hit': tr.hit }"
          :transform="`translate(${tr.x} ${tr.y}) scale(${k})`"
          @click.stop="setPoint(tr.pt.lon, tr.pt.lat)"
        >
          <circle :r="tr.hit ? 5.5 : 4.5" />
          <path v-if="!tr.active" d="M-2.4 -2.4l4.8 4.8M2.4 -2.4l-4.8 4.8" class="tree-x" />
          <title>{{ tr.id }} · {{ tr.species }} · {{ tr.active ? ui.legend.active : ui.legend.removed }}</title>
        </g>
      </g>

      <g class="obls">
        <g
          v-for="ob in obligations"
          :key="ob.o.obligation_id"
          class="obl"
          :class="{ 'is-counted': ob.o.counted_in_official_cadastre, 'is-overdue': ob.overdue, 'is-hit': ob.hit }"
          :transform="`translate(${ob.x} ${ob.y}) scale(${k})`"
          @click.stop="setPoint(ob.o.lon, ob.o.lat)"
        >
          <circle v-if="ob.overdue" r="11" class="obl-pulse" />
          <rect x="-6" y="-6" width="12" height="12" transform="rotate(45)" rx="2" />
          <title>{{ ob.o.permit_no }} · {{ ob.o.required_trees }} × {{ ob.o.species_canonical }} · {{ effectiveStatus(ob.o) }}</title>
        </g>
      </g>

    </svg>

    <div class="overlay ov-scale" :style="{ width: `calc(${scale.pct}% + 62px)` }" aria-hidden="true">
      <span class="scale-bar" />
      <span class="scale-label">{{ scale.label }}</span>
    </div>
    <div class="overlay ov-north" aria-hidden="true">
      <svg width="14" height="16" viewBox="-7 -9 14 16"><path d="M0 -9 5 5 0 2.4-5 5z" /></svg>
      N
    </div>
    <div class="ov-crs g-mono" aria-hidden="true">EPSG:32634 · {{ gridM >= 1000 ? `${gridM / 1000} km` : `${gridM} m` }} grid</div>
  </div>
</template>

<style scoped>
.map-wrap {
  position: relative;
  border-radius: 12px;
  overflow: hidden;
  background: #f3f1e9;
  box-shadow: inset 0 0 0 1px var(--g-line);
}

.map {
  display: block;
  width: 100%;
  height: 100%;
  cursor: crosshair;
  user-select: none;
}

.map-bg {
  fill: #f3f1e9;
}

.grid line {
  stroke: rgba(56, 74, 64, 0.1);
  stroke-width: 1;
  vector-effect: non-scaling-stroke;
}

.zone {
  stroke: #1f8a55;
  stroke-width: 1.4;
  stroke-linejoin: round;
  vector-effect: non-scaling-stroke;
}

.muni-label {
  fill: rgba(40, 56, 48, 0.55);
  font-weight: 650;
  letter-spacing: 0.08em;
  text-anchor: middle;
  text-transform: uppercase;
  paint-order: stroke;
  stroke: #f3f1e9;
  pointer-events: none;
}

.radius-fill {
  fill: rgba(23, 120, 74, 0.07);
  pointer-events: none;
}

.radius-ring {
  fill: none;
  stroke: var(--g-accent);
  stroke-width: 1.6;
  stroke-dasharray: 6 4;
  vector-effect: non-scaling-stroke;
  pointer-events: none;
}

.tree {
  cursor: pointer;
}

.tree circle {
  fill: #18a058;
  stroke: #fff;
  stroke-width: 1.5;
}

.tree.is-hit circle {
  stroke: #0b4f33;
  stroke-width: 1.8;
}

.tree.is-removed circle {
  fill: #8e9a93;
}

.tree-x {
  stroke: #fff;
  stroke-width: 1.4;
  stroke-linecap: round;
  pointer-events: none;
}

.obl {
  cursor: pointer;
}

.obl rect {
  fill: #e09a2d;
  stroke: #fff;
  stroke-width: 1.6;
}

.obl.is-counted rect {
  fill: #12a39a;
}

.obl.is-hit rect {
  stroke: #5b3a07;
  stroke-width: 1.8;
}

.obl-pulse {
  fill: none;
  stroke: var(--g-danger);
  stroke-width: 1.6;
  transform-box: fill-box;
  transform-origin: center;
  animation: pulse 2s var(--g-ease) infinite;
}

@keyframes pulse {
  0% {
    transform: scale(0.6);
    opacity: 0.9;
  }
  100% {
    transform: scale(1.5);
    opacity: 0;
  }
}

@media (prefers-reduced-motion: reduce) {
  .obl-pulse {
    animation: none;
  }
}

.query-halo {
  fill: rgba(23, 120, 74, 0.18);
}

.query-dot {
  fill: var(--g-accent);
  stroke: #fff;
  stroke-width: 2;
}

.query-tick {
  stroke: var(--g-accent);
  stroke-width: 1.6;
  stroke-linecap: round;
}

.overlay {
  position: absolute;
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 4px 8px;
  border-radius: 7px;
  background: rgba(255, 255, 255, 0.86);
  box-shadow: 0 0 0 1px rgba(40, 56, 48, 0.12);
  font-size: 10.5px;
  font-weight: 700;
  color: #24332b;
  pointer-events: none;
}

.ov-scale {
  bottom: 10px;
  left: 10px;
}

.scale-label {
  flex: none;
  width: 40px;
}

.scale-bar {
  flex: 1;
  height: 6px;
  border: 1.5px solid #24332b;
  border-top: 0;
}

.ov-north {
  top: 10px;
  right: 10px;
  flex-direction: column;
  gap: 0;
  padding: 4px 6px 3px;
  font-size: 9px;
}

.ov-north path {
  fill: #24332b;
}

.ov-crs {
  position: absolute;
  right: 10px;
  bottom: 10px;
  font-size: 9.5px;
  color: rgba(40, 56, 48, 0.6);
  pointer-events: none;
}
</style>
