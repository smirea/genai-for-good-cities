<!-- SPDX-License-Identifier: Apache-2.0 -->
<script setup lang="ts">
import { GIcon } from "@genai-cities/genie-ui";
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { MAP_H, MAP_W, PX_PER_M, pointOf, project, ringPoints, smoothPath, unproject } from "../geo.ts";
import { effectiveStatus, fmt, fmtDate, munName, setPoint, state, statusLabel, t, treeFeatures, ui, zoneFeatures } from "../store.ts";
import type { Obligation } from "../types.ts";
import { fill } from "../ui-copy.ts";

interface Box {
  x: number;
  y: number;
  w: number;
  h: number;
}

interface Marker {
  key: string;
  kind: "tree" | "obl";
  x: number;
  y: number;
  dx: number;
  dy: number;
  spread: boolean;
}

// Stylized, not surveyed: enough of the Vardar and the valley rim to read as Skopje at city zoom.
const VARDAR: Array<[number, number]> = [
  [21.3, 41.994],
  [21.325, 41.9962],
  [21.353, 42.0003],
  [21.385, 42.0045],
  [21.409, 42.0066],
  [21.421, 42.0056],
  [21.4314, 42.0005],
  [21.441, 41.9986],
  [21.455, 41.9962],
  [21.468, 41.9946],
  [21.485, 41.9916],
  [21.5, 41.988],
];
const VALLEY_RIM: Array<[number, number]> = [
  [21.305, 42.0205],
  [21.36, 42.031],
  [21.42, 42.051],
  [21.47, 42.048],
  [21.496, 42.024],
  [21.494, 41.973],
  [21.45, 41.9655],
  [21.41, 41.976],
  [21.36, 41.9805],
  [21.31, 41.9845],
];
const VODNO = { lon: 21.392, lat: 41.9625 };
const VODNO_RINGS = [
  { rx: 0.036, ry: 0.0125 },
  { rx: 0.024, ry: 0.0082 },
  { rx: 0.012, ry: 0.0042 },
];

// Screen-pixel nudges keep the tight central labels (Centar / Karpoš / Čair / Gazi Baba) apart at every width.
const LABEL_NUDGE: Record<string, { dx: number; dy: number }> = {
  "SKP-MUN-CENTAR": { dx: 0, dy: 19 },
  "SKP-MUN-GAZI_BABA": { dx: 12, dy: -12 },
  "SKP-MUN-KARPOS": { dx: -6, dy: -12 },
};

const svg = ref<SVGSVGElement | null>(null);
const wrap = ref<HTMLElement | null>(null);
const rendered = ref({ w: MAP_W, h: MAP_H });
const aspect = computed(() => rendered.value.h / rendered.value.w);

const query = computed(() => project(state.spatial.lon, state.spatial.lat));
const radiusPx = computed(() => state.spatial.radius * PX_PER_M);

const target = computed<Box>(() => {
  if (state.spatial.zoom === "city") {
    const w = Math.max(MAP_W * 0.9, (MAP_H * 0.82) / aspect.value);
    const h = w * aspect.value;
    return { x: MAP_W * 0.5 - w / 2, y: MAP_H * 0.43 - h / 2, w, h };
  }
  const w = Math.max(radiusPx.value * 2.8, (radiusPx.value * 2.5) / aspect.value, 40);
  const h = w * aspect.value;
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

let observer: ResizeObserver | null = null;

onMounted(() => {
  observer = new ResizeObserver(([entry]) => {
    if (entry && entry.contentRect.width > 0 && entry.contentRect.height > 0) {
      rendered.value = { w: entry.contentRect.width, h: entry.contentRect.height };
    }
  });
  if (svg.value) observer.observe(svg.value);
});

onBeforeUnmount(() => {
  cancelAnimationFrame(raf);
  observer?.disconnect();
});

const scaleS = computed(() => Math.max(rendered.value.w / vb.value.w, rendered.value.h / vb.value.h));
const k = computed(() => 1 / scaleS.value);
const viewMeters = computed(() => vb.value.w / PX_PER_M);
const narrow = computed(() => rendered.value.w < 480);

function toScreen(x: number, y: number) {
  const s = scaleS.value;
  return {
    x: (x - vb.value.x) * s + (rendered.value.w - vb.value.w * s) / 2,
    y: (y - vb.value.y) * s + (rendered.value.h - vb.value.h * s) / 2,
  };
}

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

const riverPath = smoothPath(VARDAR.map(([lon, lat]) => project(lon, lat)));
const rimPath = smoothPath(VALLEY_RIM.map(([lon, lat]) => project(lon, lat)), true);
const vodno = (() => {
  const c = project(VODNO.lon, VODNO.lat);
  return {
    ...c,
    rings: VODNO_RINGS.map((r) => {
      const edge = project(VODNO.lon + r.rx, VODNO.lat + r.ry);
      return { rx: edge.x - c.x, ry: c.y - edge.y };
    }),
  };
})();
const riverLabel = project(21.367, 42.0055);
const vodnoLabel = project(VODNO.lon, 41.9738);
const riverWidth = computed(() => Math.max(45 * PX_PER_M, 3.2 * k.value));

function inRange(x: number, y: number) {
  return Math.hypot(x - query.value.x, y - query.value.y) <= radiusPx.value;
}

const treeRows = computed(() =>
  treeFeatures.value.flatMap((f) => {
    const pt = pointOf(f.geometry.coordinates);
    if (!pt) return [];
    const { x, y } = project(pt.lon, pt.lat);
    const p = f.properties;
    return [
      {
        key: `t:${String(p.tree_id)}`,
        id: String(p.tree_id),
        x,
        y,
        pt,
        active: p.status === "active",
        species: String(p.species_canonical ?? ""),
        dbh: typeof p.dbh_cm === "number" ? p.dbh_cm : null,
        place: [p.cadastral_municipality_ko, p.parcel_kp ? `KP ${String(p.parcel_kp)}` : ""].filter(Boolean).join(" · "),
        hit: inRange(x, y),
      },
    ];
  }),
);

const oblRows = computed(() =>
  state.obligations.map((o) => {
    const { x, y } = project(o.lon, o.lat);
    return { key: `o:${o.obligation_id}`, o, x, y, overdue: effectiveStatus(o) === "overdue", hit: inRange(x, y) };
  }),
);

// Coincident records (a 0 m obligation on top of its trees) are fanned out radially with leader lines in site zoom.
const placed = computed(() => {
  const out = new Map<string, Marker>();
  const items: Marker[] = [
    ...treeRows.value.map((r) => ({ key: r.key, kind: "tree" as const, x: r.x, y: r.y, dx: r.x, dy: r.y, spread: false })),
    ...oblRows.value.map((r) => ({ key: r.key, kind: "obl" as const, x: r.x, y: r.y, dx: r.x, dy: r.y, spread: false })),
  ];
  for (const m of items) out.set(m.key, m);
  if (state.spatial.zoom !== "site") return out;

  const px = k.value;
  const threshold = 13 * px;
  const q = query.value;
  const anchor = { x: q.x, y: q.y, members: [] as Marker[], isQuery: true };
  const clusters: Array<typeof anchor> = [anchor];
  const sorted = [...items].sort((a, b) => Math.hypot(a.x - q.x, a.y - q.y) - Math.hypot(b.x - q.x, b.y - q.y));
  for (const m of sorted) {
    const home = clusters.find((c) => Math.hypot(m.x - c.x, m.y - c.y) <= threshold);
    if (home) home.members.push(m);
    else clusters.push({ x: m.x, y: m.y, members: [m], isQuery: false });
  }
  for (const c of clusters) {
    const n = c.members.length;
    if (n === 0 || (n === 1 && !c.isQuery)) continue;
    const r = (n <= 6 ? 32 : 32 + (n - 6) * 4) * px;
    c.members.forEach((m, i) => {
      const angle = -Math.PI / 2 + (i * 2 * Math.PI) / Math.max(n, c.isQuery ? 5 : n);
      m.dx = c.x + Math.cos(angle) * r;
      m.dy = c.y + Math.sin(angle) * r;
      m.spread = true;
    });
  }
  return out;
});

const leaders = computed(() => [...placed.value.values()].filter((m) => m.spread));

const zones = computed(() =>
  zoneFeatures.value.map((f) => ({
    id: String(f.properties.zone_id),
    name: String(f.properties.name ?? ""),
    points: ringPoints(f.geometry.coordinates),
  })),
);

function at(key: string) {
  return placed.value.get(key);
}

const munis = computed(() =>
  (state.impact?.municipalities ?? []).flatMap((m) => {
    if (!m.centroid) return [];
    const { x, y } = project(m.centroid.lon, m.centroid.lat);
    return [{ id: m.municipality_id, name: munName(m), x, y, uhi: m.uhi_delta_c }];
  }),
);

const labelSize = computed(() => (narrow.value ? 9 : 10.5));

type MapLabel = { key: string; text: string; cls: string; fs: number; stroke: number; x: number; y: number };

// Every label tries a few slots around its anchor and is dropped rather than drawn off-map or on top of a
// marker, the query crosshair, the map chrome or another label. The river and Vodno are placed first.
const mapLabels = computed<MapLabel[]>(() => {
  if (viewMeters.value <= 2500) return [];
  const { w: W, h: H } = rendered.value;
  const overdue = new Set(oblRows.value.filter((r) => r.overdue).map((r) => r.key));
  const obstacles = [...placed.value.values()].map((m) => ({ ...toScreen(m.dx, m.dy), r: overdue.has(m.key) ? 13 : 8 }));
  obstacles.push({ ...toScreen(query.value.x, query.value.y), r: 22 });
  // Map chrome: north arrow, scale bar, CRS note and (wide screens) the click hint pill.
  const taken: Box[] = [
    { x: W - 52, y: 0, w: 52, h: 54 },
    { x: 0, y: H - 40, w: 170, h: 40 },
    ...(narrow.value ? [] : [{ x: W - 150, y: H - 26, w: 150, h: 26 }, { x: W / 2 - 150, y: 0, w: 300, h: 40 }]),
  ];
  const gap = 4;
  const hits = (a: Box, b: Box) => a.x < b.x + b.w + gap && b.x < a.x + a.w + gap && a.y < b.y + b.h + gap && b.y < a.y + a.h + gap;
  const fits = (box: Box) =>
    box.x >= 4 &&
    box.y >= 4 &&
    box.x + box.w <= W - 4 &&
    box.y + box.h <= H - 4 &&
    !obstacles.some((o) => o.x > box.x - o.r && o.x < box.x + box.w + o.r && o.y > box.y - o.r && o.y < box.y + box.h + o.r) &&
    !taken.some((b) => hits(b, box));

  const muniFs = labelSize.value;
  const fixed = () => [{ dx: 0, dy: 0 }];
  const candidates = [
    { key: "river", text: ui.value.riverName, cls: "river-label", fs: narrow.value ? 9 : 10, stroke: 3, at: riverLabel, widthPerChar: 0.62, slots: fixed },
    { key: "vodno", text: ui.value.mountainName, cls: "terrain-label", fs: narrow.value ? 8.5 : 9.5, stroke: 3, at: vodnoLabel, widthPerChar: 0.62, slots: fixed },
    ...munis.value.map((m) => ({
      key: m.id,
      text: m.name,
      cls: "muni-label",
      fs: muniFs,
      stroke: 3.6,
      at: m,
      widthPerChar: 0.78,
      slots: (w: number) => [
        LABEL_NUDGE[m.id] ?? { dx: 0, dy: -12 },
        { dx: 0, dy: -12 },
        { dx: 0, dy: 20 },
        { dx: w / 2 + 10, dy: 4 },
        { dx: -w / 2 - 10, dy: 4 },
        { dx: 0, dy: -46 },
        { dx: 0, dy: 52 },
      ],
    })),
  ];
  return candidates.flatMap((l) => {
    const c = toScreen(l.at.x, l.at.y);
    const w = l.text.length * l.fs * l.widthPerChar + 4;
    for (const slot of l.slots(w)) {
      const box = { x: c.x + slot.dx - w / 2, y: c.y + slot.dy - l.fs, w, h: l.fs + 3 };
      if (!fits(box)) continue;
      taken.push(box);
      return [{ key: l.key, text: l.text, cls: l.cls, fs: l.fs, stroke: l.stroke, x: l.at.x + slot.dx * k.value, y: l.at.y + slot.dy * k.value }];
    }
    return [];
  });
});

const active = ref<{ key: string; pinned: boolean } | null>(null);

function hover(key: string) {
  if (!active.value?.pinned) active.value = { key, pinned: false };
}

function leave(key: string) {
  if (active.value && !active.value.pinned && active.value.key === key) active.value = null;
}

function pin(key: string) {
  active.value = active.value?.pinned && active.value.key === key ? null : { key, pinned: true };
}

watch(
  () => state.spatial.zoom,
  () => {
    active.value = null;
  },
);

const card = computed(() => {
  const a = active.value;
  if (!a) return null;
  const m = placed.value.get(a.key);
  if (!m) return null;
  const pos = toScreen(m.dx, m.dy);
  if (pos.x < 0 || pos.y < 0 || pos.x > rendered.value.w || pos.y > rendered.value.h) return null;
  const width = Math.min(240, rendered.value.w - 16);
  const left = Math.min(Math.max(8, pos.x - width / 2), rendered.value.w - width - 8);
  const below = pos.y < 150;
  const style = below
    ? { left: `${left}px`, top: `${pos.y + 14}px`, width: `${width}px` }
    : { left: `${left}px`, bottom: `${rendered.value.h - pos.y + 14}px`, width: `${width}px` };
  if (m.kind === "tree") {
    const tr = treeRows.value.find((r) => r.key === a.key);
    return tr ? { kind: "tree" as const, style, pinned: a.pinned, tree: tr } : null;
  }
  const ob = oblRows.value.find((r) => r.key === a.key);
  return ob ? { kind: "obl" as const, style, pinned: a.pinned, obl: ob.o } : null;
});

function oblTitle(o: Obligation) {
  return `${o.permit_no} · ${o.required_trees} × ${o.species_canonical} · ${statusLabel(effectiveStatus(o))}`;
}

function queryAt(lon: number, lat: number) {
  active.value = null;
  setPoint(lon, lat);
}

function onClick(e: MouseEvent) {
  const ctm = svg.value?.getScreenCTM();
  if (!ctm) return;
  const p = new DOMPoint(e.clientX, e.clientY).matrixTransform(ctm.inverse());
  const { lon, lat } = unproject(p.x, p.y);
  queryAt(lon, lat);
}
</script>

<template>
  <div ref="wrap" class="map-wrap">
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
          <rect width="6" height="6" style="fill: var(--g-map-zone-fill)" />
          <line x1="0" y1="0" x2="0" y2="6" style="stroke: var(--g-map-zone-hatch)" stroke-width="2" />
        </pattern>
        <radialGradient id="sk-heat">
          <stop offset="0" stop-color="#f97316" stop-opacity="0.38" />
          <stop offset="1" stop-color="#f97316" stop-opacity="0" />
        </radialGradient>
      </defs>

      <rect :x="vb.x" :y="vb.y" :width="vb.w" :height="vb.h" class="map-bg" />

      <g class="terrain" aria-hidden="true">
        <path :d="rimPath" class="valley-floor" />
        <path :d="rimPath" class="valley-rim" />
        <ellipse v-for="(r, i) in vodno.rings" :key="`v${i}`" :cx="vodno.x" :cy="vodno.y" :rx="r.rx" :ry="r.ry" class="contour" />
      </g>

      <g class="grid">
        <line v-for="x in gridX" :key="`x${x}`" :x1="x" :x2="x" :y1="vb.y" :y2="vb.y + vb.h" />
        <line v-for="y in gridY" :key="`y${y}`" :y1="y" :y2="y" :x1="vb.x" :x2="vb.x + vb.w" />
      </g>

      <g class="river" aria-hidden="true">
        <path :d="riverPath" class="river-bank" :stroke-width="riverWidth + 2.4 * k" />
        <path :d="riverPath" class="river-water" :stroke-width="riverWidth" />
      </g>

      <g v-if="state.spatial.heat" class="heat">
        <circle v-for="m in munis" :key="`h${m.id}`" :cx="m.x" :cy="m.y" :r="18 + m.uhi * 16" fill="url(#sk-heat)" />
      </g>

      <g class="zones">
        <polygon v-for="z in zones" :key="z.id" :points="z.points" fill="url(#sk-hatch)" class="zone">
          <title>{{ z.name }}</title>
        </polygon>
      </g>

      <circle :cx="query.x" :cy="query.y" :r="radiusPx" class="radius-fill" />
      <circle :cx="query.x" :cy="query.y" :r="radiusPx" class="radius-ring" />

      <g class="query" :transform="`translate(${query.x} ${query.y}) scale(${k})`" aria-hidden="true">
        <circle r="9" class="query-halo" />
        <circle r="4.5" class="query-dot" />
        <path d="M-15 0h-6M15 0h6M0 -15v-6M0 15v6" class="query-tick" />
      </g>

      <g class="leaders" aria-hidden="true">
        <g v-for="m in leaders" :key="`l${m.key}`">
          <line :x1="m.x" :y1="m.y" :x2="m.dx" :y2="m.dy" class="leader" />
          <circle :cx="m.x" :cy="m.y" :r="1.8 * k" class="leader-dot" />
        </g>
      </g>

      <g class="trees">
        <g
          v-for="tr in treeRows"
          :key="tr.key"
          class="tree"
          :class="{ 'is-removed': !tr.active, 'is-hit': tr.hit, 'is-active': active?.key === tr.key }"
          :transform="`translate(${at(tr.key)?.dx ?? tr.x} ${at(tr.key)?.dy ?? tr.y}) scale(${k})`"
          tabindex="0"
          role="button"
          :aria-label="`${tr.species} · ${tr.id}`"
          @click.stop="pin(tr.key)"
          @keydown.enter.prevent="pin(tr.key)"
          @mouseenter="hover(tr.key)"
          @mouseleave="leave(tr.key)"
          @focus="hover(tr.key)"
          @blur="leave(tr.key)"
        >
          <circle :r="tr.hit ? 5.5 : 4.5" />
          <path v-if="!tr.active" d="M-2.4 -2.4l4.8 4.8M2.4 -2.4l-4.8 4.8" class="tree-x" />
        </g>
      </g>

      <g class="obls">
        <g
          v-for="ob in oblRows"
          :key="ob.key"
          class="obl"
          :class="{ 'is-counted': ob.o.counted_in_official_cadastre, 'is-overdue': ob.overdue, 'is-hit': ob.hit, 'is-active': active?.key === ob.key }"
          :transform="`translate(${at(ob.key)?.dx ?? ob.x} ${at(ob.key)?.dy ?? ob.y}) scale(${k})`"
          tabindex="0"
          role="button"
          :aria-label="oblTitle(ob.o)"
          @click.stop="pin(ob.key)"
          @keydown.enter.prevent="pin(ob.key)"
          @mouseenter="hover(ob.key)"
          @mouseleave="leave(ob.key)"
          @focus="hover(ob.key)"
          @blur="leave(ob.key)"
        >
          <circle v-if="ob.overdue" r="11" class="obl-pulse" />
          <rect x="-6" y="-6" width="12" height="12" transform="rotate(45)" rx="2" />
        </g>
      </g>

      <g v-if="mapLabels.length" class="labels" aria-hidden="true">
        <text v-for="l in mapLabels" :key="l.key" :x="l.x" :y="l.y" :font-size="l.fs * k" :stroke-width="l.stroke * k" :class="l.cls">{{ l.text }}</text>
      </g>
    </svg>

    <div v-if="card" class="card" :class="{ 'is-pinned': card.pinned }" :style="card.style" @click.stop>
      <template v-if="card.kind === 'tree'">
        <div class="card-head">
          <span class="card-dot" :class="card.tree.active ? 'is-tree' : 'is-removed'" />
          <strong><em>{{ card.tree.species }}</em></strong>
          <button v-if="card.pinned" type="button" class="card-x" :aria-label="ui.close" @click="active = null"><GIcon name="x" :size="12" /></button>
        </div>
        <div class="card-meta g-mono">{{ card.tree.id }}<template v-if="card.tree.dbh"> · {{ ui.dbh }} {{ fmt(card.tree.dbh) }} cm</template></div>
        <div class="card-meta">{{ card.tree.active ? ui.legend.active : ui.legend.removed }}<template v-if="card.tree.place"> · {{ card.tree.place }}</template></div>
        <button type="button" class="g-btn g-btn--sm g-btn--block card-go" @click="queryAt(card.tree.pt.lon, card.tree.pt.lat)">
          <GIcon name="crosshair" :size="12" />{{ ui.queryHere }}
        </button>
      </template>
      <template v-else>
        <div class="card-head">
          <span class="card-dot is-obl" :class="{ 'is-counted': card.obl.counted_in_official_cadastre }" />
          <strong>{{ card.obl.required_trees }} × <em>{{ card.obl.species_canonical }}</em></strong>
          <button v-if="card.pinned" type="button" class="card-x" :aria-label="ui.close" @click="active = null"><GIcon name="x" :size="12" /></button>
        </div>
        <div class="card-meta g-mono">{{ card.obl.permit_no }}</div>
        <div class="card-meta">
          <span :class="{ 'is-late': effectiveStatus(card.obl) === 'overdue' }">{{ statusLabel(effectiveStatus(card.obl)) }}</span>
          · {{ fill(ui.verifiedOf, { v: card.obl.verified_trees, r: card.obl.required_trees }) }}
        </div>
        <div class="card-meta"><GIcon name="calendar" :size="11" />{{ card.obl.due_date ? `${ui.due} ${fmtDate(card.obl.due_date)}` : ui.noDue }}</div>
        <span class="g-tag card-tag" :class="card.obl.counted_in_official_cadastre ? 'g-tag--ok' : 'g-tag--warn'">
          {{ card.obl.counted_in_official_cadastre ? t.obligations.countedTag : t.obligations.excludedTag }}
        </span>
        <button type="button" class="g-btn g-btn--sm g-btn--block card-go" @click="queryAt(card.obl.lon, card.obl.lat)">
          <GIcon name="crosshair" :size="12" />{{ ui.queryHere }}
        </button>
      </template>
    </div>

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
  width: 100%;
  aspect-ratio: 760 / 536;
  max-height: 340px;
  border-radius: 12px;
  overflow: hidden;
  background: var(--g-map-bg);
  box-shadow: inset 0 0 0 1px var(--g-line);
}

.map {
  display: block;
  width: 100%;
  height: 100%;
  cursor: crosshair;
  user-select: none;
  touch-action: pan-y;
}

.map-bg {
  fill: var(--g-map-bg);
}

.valley-floor {
  fill: var(--g-map-floor);
}

.valley-rim {
  fill: none;
  stroke: var(--g-map-rim);
  stroke-width: 1.2;
  stroke-dasharray: 5 4;
  vector-effect: non-scaling-stroke;
}

.contour {
  fill: none;
  stroke: var(--g-map-contour);
  stroke-width: 1;
  vector-effect: non-scaling-stroke;
}

.grid line {
  stroke: var(--g-map-grid);
  stroke-width: 1;
  vector-effect: non-scaling-stroke;
}

.river path {
  fill: none;
  stroke-linecap: round;
  stroke-linejoin: round;
  pointer-events: none;
}

.river-bank {
  stroke: var(--g-map-river-bank);
}

.river-water {
  stroke: var(--g-map-river);
}

.zone {
  stroke: var(--g-map-zone-stroke);
  stroke-width: 1.4;
  stroke-linejoin: round;
  vector-effect: non-scaling-stroke;
}

.labels text {
  paint-order: stroke;
  stroke: var(--g-map-halo);
  stroke-linejoin: round;
  text-anchor: middle;
  pointer-events: none;
}

.muni-label {
  fill: var(--g-map-label);
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase;
}

.river-label {
  fill: var(--g-map-river-label);
  font-style: italic;
  font-weight: 600;
  letter-spacing: 0.04em;
}

.terrain-label {
  fill: var(--g-map-terrain-label);
  font-style: italic;
  font-weight: 600;
}

.radius-fill {
  fill: color-mix(in srgb, var(--g-accent) 9%, transparent);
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

.leader {
  stroke: var(--g-map-leader);
  stroke-width: 1;
  vector-effect: non-scaling-stroke;
}

.leader-dot {
  fill: var(--g-map-leader);
}

.tree,
.obl {
  cursor: pointer;
  outline: none;
}

.tree circle {
  fill: var(--g-map-tree);
  stroke: var(--g-map-marker-stroke);
  stroke-width: 1.5;
}

.tree.is-hit circle {
  stroke: var(--g-map-hit-stroke);
  stroke-width: 1.8;
}

.tree.is-removed circle {
  fill: var(--g-map-removed);
}

.tree.is-active circle,
.tree:focus-visible circle {
  stroke: var(--g-map-active-stroke);
  stroke-width: 2.4;
}

.tree-x {
  stroke: var(--g-map-marker-stroke);
  stroke-width: 1.4;
  stroke-linecap: round;
  pointer-events: none;
}

.obl rect {
  fill: var(--g-map-obl);
  stroke: var(--g-map-marker-stroke);
  stroke-width: 1.6;
}

.obl.is-counted rect {
  fill: var(--g-map-counted);
}

.obl.is-hit rect {
  stroke: var(--g-map-obl-hit);
  stroke-width: 1.8;
}

.obl.is-active rect,
.obl:focus-visible rect {
  stroke: var(--g-map-obl-active);
  stroke-width: 2.4;
}

.obl-pulse {
  fill: none;
  stroke: var(--g-danger);
  stroke-width: 1.8;
  stroke-dasharray: 3 2;
  opacity: 0.9;
}

.query-halo {
  fill: color-mix(in srgb, var(--g-accent) 18%, transparent);
}

.query-dot {
  fill: var(--g-accent);
  stroke: var(--g-map-marker-stroke);
  stroke-width: 2;
}

.query-tick {
  stroke: var(--g-accent);
  stroke-width: 1.6;
  stroke-linecap: round;
}

.card {
  position: absolute;
  z-index: 3;
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 10px 11px;
  border-radius: 10px;
  background: var(--g-sheet);
  box-shadow:
    0 0 0 1px var(--g-line-2),
    var(--g-shadow-md);
  font-size: 12px;
  color: var(--g-ink-2);
  pointer-events: none;
}

.card.is-pinned {
  pointer-events: auto;
}

.card-head {
  display: flex;
  align-items: center;
  gap: 7px;
  min-width: 0;
  font-size: 13px;
  color: var(--g-ink);
}

.card-head strong {
  flex: 1;
  min-width: 0;
  font-weight: 650;
  overflow-wrap: anywhere;
}

.card-dot {
  flex: none;
  width: 9px;
  height: 9px;
  border-radius: 50%;
}

.card-dot.is-tree {
  background: var(--g-map-tree);
}

.card-dot.is-removed {
  background: var(--g-map-removed);
}

.card-dot.is-obl {
  border-radius: 2px;
  background: var(--g-map-obl);
  transform: rotate(45deg) scale(0.9);
}

.card-dot.is-obl.is-counted {
  background: var(--g-map-counted);
}

.card-x {
  display: grid;
  flex: none;
  place-items: center;
  width: 22px;
  height: 22px;
  border: 0;
  border-radius: 6px;
  background: var(--g-inset);
  color: var(--g-ink-3);
  cursor: pointer;
}

.card-meta {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 4px;
  font-size: 11.5px;
}

.card-meta .is-late {
  color: var(--g-danger);
  font-weight: 650;
}

.card-tag {
  align-self: flex-start;
  margin-top: 2px;
}

.card-go {
  display: none;
  margin-top: 4px;
}

.card.is-pinned .card-go {
  display: inline-flex;
}

.overlay {
  position: absolute;
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 4px 8px;
  border-radius: 7px;
  background: var(--g-map-overlay-bg);
  box-shadow: 0 0 0 1px var(--g-map-overlay-line);
  font-size: 10.5px;
  font-weight: 700;
  color: var(--g-map-overlay-ink);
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
  border: 1.5px solid var(--g-map-overlay-ink);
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
  fill: var(--g-map-overlay-ink);
}

.ov-crs {
  position: absolute;
  right: 10px;
  bottom: 10px;
  font-size: 9.5px;
  color: var(--g-map-overlay-muted);
  pointer-events: none;
}

@media (max-width: 640px) {
  .ov-crs {
    display: none;
  }
}
</style>
