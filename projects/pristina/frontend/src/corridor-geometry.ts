// SPDX-License-Identifier: Apache-2.0
export interface LonLat {
  lon: number;
  lat: number;
}

export interface Point {
  x: number;
  y: number;
}

export interface Projection {
  project: (p: LonLat) => Point;
  pxPerMeter: number;
}

const METERS_PER_DEG_LAT = 111_132;

export function fitProjection(points: LonLat[], width: number, height: number, pad: number): Projection {
  const lons = points.map((p) => p.lon);
  const lats = points.map((p) => p.lat);
  const minLon = Math.min(...lons);
  const maxLon = Math.max(...lons);
  const minLat = Math.min(...lats);
  const maxLat = Math.max(...lats);
  const midLat = (minLat + maxLat) / 2;
  const mPerDegLon = METERS_PER_DEG_LAT * Math.cos((midLat * Math.PI) / 180);
  const spanX = Math.max(1, (maxLon - minLon) * mPerDegLon);
  const spanY = Math.max(1, (maxLat - minLat) * METERS_PER_DEG_LAT);
  const pxPerMeter = Math.min((width - pad * 2) / spanX, (height - pad * 2) / spanY);
  const offsetX = (width - spanX * pxPerMeter) / 2;
  const offsetY = (height - spanY * pxPerMeter) / 2;
  return {
    pxPerMeter,
    project: ({ lon, lat }) => ({
      x: offsetX + (lon - minLon) * mPerDegLon * pxPerMeter,
      y: height - offsetY - (lat - minLat) * METERS_PER_DEG_LAT * pxPerMeter,
    }),
  };
}

export function clampToFrame(from: Point, to: Point, width: number, height: number, margin: number): { point: Point; clamped: boolean } {
  const minX = margin;
  const maxX = width - margin;
  const minY = margin;
  const maxY = height - margin;
  if (to.x >= minX && to.x <= maxX && to.y >= minY && to.y <= maxY) return { point: to, clamped: false };
  const dx = to.x - from.x;
  const dy = to.y - from.y;
  let tMax = 1;
  if (dx < 0) tMax = Math.min(tMax, (minX - from.x) / dx);
  if (dx > 0) tMax = Math.min(tMax, (maxX - from.x) / dx);
  if (dy < 0) tMax = Math.min(tMax, (minY - from.y) / dy);
  if (dy > 0) tMax = Math.min(tMax, (maxY - from.y) / dy);
  tMax = Math.max(0, tMax);
  return { point: { x: from.x + dx * tMax, y: from.y + dy * tMax }, clamped: true };
}

export interface RouteLine {
  id: string;
  points: Point[];
  keys: string[];
}

function segKey(a: string, b: string): string {
  return a < b ? `${a}|${b}` : `${b}|${a}`;
}

export function bundleOffsets(lines: RouteLine[], gap: number): Map<string, Point[]> {
  const usage = new Map<string, string[]>();
  for (const line of lines) {
    for (let i = 0; i < line.keys.length - 1; i++) {
      const key = segKey(line.keys[i]!, line.keys[i + 1]!);
      const list = usage.get(key) ?? [];
      if (!list.includes(line.id)) list.push(line.id);
      usage.set(key, list);
    }
  }

  const out = new Map<string, Point[]>();
  for (const line of lines) {
    const pts = line.points;
    const segShift: Array<{ nx: number; ny: number; d: number }> = [];
    for (let i = 0; i < pts.length - 1; i++) {
      const a = pts[i]!;
      const b = pts[i + 1]!;
      const len = Math.hypot(b.x - a.x, b.y - a.y) || 1;
      const forward = line.keys[i]! < line.keys[i + 1]!;
      const sx = forward ? 1 : -1;
      const nx = (-(b.y - a.y) / len) * sx;
      const ny = ((b.x - a.x) / len) * sx;
      const users = usage.get(segKey(line.keys[i]!, line.keys[i + 1]!)) ?? [line.id];
      const idx = users.indexOf(line.id);
      const d = (idx - (users.length - 1) / 2) * gap;
      segShift.push({ nx, ny, d });
    }
    const shifted = pts.map((p, i) => {
      const before = segShift[i - 1];
      const after = segShift[i];
      const parts = [before, after].filter((s): s is { nx: number; ny: number; d: number } => Boolean(s));
      if (parts.length === 0) return p;
      const ox = parts.reduce((acc, s) => acc + s.nx * s.d, 0) / parts.length;
      const oy = parts.reduce((acc, s) => acc + s.ny * s.d, 0) / parts.length;
      return { x: p.x + ox, y: p.y + oy };
    });
    out.set(line.id, shifted);
  }
  return out;
}

export function smoothPath(points: Point[], radius = 10): string {
  if (points.length === 0) return "";
  const first = points[0]!;
  if (points.length === 1) return `M${first.x.toFixed(1)},${first.y.toFixed(1)}`;
  let d = `M${first.x.toFixed(1)},${first.y.toFixed(1)}`;
  for (let i = 1; i < points.length - 1; i++) {
    const prev = points[i - 1]!;
    const cur = points[i]!;
    const next = points[i + 1]!;
    const inLen = Math.hypot(cur.x - prev.x, cur.y - prev.y);
    const outLen = Math.hypot(next.x - cur.x, next.y - cur.y);
    const r = Math.min(radius, inLen / 2, outLen / 2);
    const p1 = { x: cur.x - ((cur.x - prev.x) / (inLen || 1)) * r, y: cur.y - ((cur.y - prev.y) / (inLen || 1)) * r };
    const p2 = { x: cur.x + ((next.x - cur.x) / (outLen || 1)) * r, y: cur.y + ((next.y - cur.y) / (outLen || 1)) * r };
    d += ` L${p1.x.toFixed(1)},${p1.y.toFixed(1)} Q${cur.x.toFixed(1)},${cur.y.toFixed(1)} ${p2.x.toFixed(1)},${p2.y.toFixed(1)}`;
  }
  const last = points[points.length - 1]!;
  d += ` L${last.x.toFixed(1)},${last.y.toFixed(1)}`;
  return d;
}

export interface LabelRequest {
  id: string;
  x: number;
  y: number;
  w: number;
  text: string;
  priority: number;
  gap: number;
}

export interface PlacedLabel {
  id: string;
  x: number;
  y: number;
  w: number;
  h: number;
  text: string;
}

interface Rect {
  x: number;
  y: number;
  w: number;
  h: number;
}

const overlaps = (a: Rect, b: Rect) => a.x < b.x + b.w && a.x + a.w > b.x && a.y < b.y + b.h && a.y + a.h > b.y;

export function placeLabels(
  requests: LabelRequest[],
  obstacles: Point[],
  width: number,
  height: number,
  labelHeight = 20,
  edge = 6,
): PlacedLabel[] {
  const placed: PlacedLabel[] = [];
  const blockers: Rect[] = obstacles.map((p) => ({ x: p.x - 5, y: p.y - 5, w: 10, h: 10 }));
  const sorted = [...requests].sort((a, b) => b.priority - a.priority);
  for (const req of sorted) {
    const w = Math.ceil(req.w);
    const h = labelHeight;
    const candidates: Array<[number, number]> = [];
    // Second ring lets crowded hubs push a label one step further out instead of dropping it.
    for (const g of [req.gap, req.gap * 2.2]) {
      candidates.push(
        [req.x + g, req.y - h / 2],
        [req.x - g - w, req.y - h / 2],
        [req.x - w / 2, req.y - g - h],
        [req.x - w / 2, req.y + g],
        [req.x + g * 0.7, req.y - g * 0.7 - h],
        [req.x - g * 0.7 - w, req.y - g * 0.7 - h],
        [req.x + g * 0.7, req.y + g * 0.7],
        [req.x - g * 0.7 - w, req.y + g * 0.7],
      );
    }
    for (const [rawX, rawY] of candidates) {
      // Near the frame edge, slide the label back inside rather than dropping it, as long as it stays
      // within half its width of the spot it was aimed at.
      const cx = Math.min(Math.max(rawX, edge), width - edge - w);
      const cy = Math.min(Math.max(rawY, edge), height - edge - h);
      if (Math.abs(cx - rawX) > w / 2 || Math.abs(cy - rawY) > h / 2) continue;
      const rect = { x: cx, y: cy, w, h };
      if (overlaps(rect, { x: req.x - 4, y: req.y - 4, w: 8, h: 8 })) continue;
      if (placed.some((p) => overlaps(rect, { x: p.x - 3, y: p.y - 3, w: p.w + 6, h: p.h + 6 }))) continue;
      if (blockers.some((b) => overlaps(rect, b))) continue;
      placed.push({ id: req.id, x: cx, y: cy, w, h, text: req.text });
      break;
    }
  }
  return placed;
}
