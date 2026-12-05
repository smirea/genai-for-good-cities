// SPDX-License-Identifier: Apache-2.0
// Local equirectangular frame scaled for ~42°N so that one pixel is the same
// number of metres on both axes; close enough to EPSG:32634 at city scale.
export const BOUNDS = { minLon: 21.3, maxLon: 21.5, minLat: 41.955, maxLat: 42.06 };

const M_PER_DEG_LAT = 111_132;
const M_PER_DEG_LON = 111_320 * Math.cos((42 * Math.PI) / 180);

export const MAP_W = 760;
export const WIDTH_M = (BOUNDS.maxLon - BOUNDS.minLon) * M_PER_DEG_LON;
export const HEIGHT_M = (BOUNDS.maxLat - BOUNDS.minLat) * M_PER_DEG_LAT;
export const PX_PER_M = MAP_W / WIDTH_M;
export const MAP_H = Math.round(HEIGHT_M * PX_PER_M);

export function project(lon: number, lat: number): { x: number; y: number } {
  return {
    x: (lon - BOUNDS.minLon) * M_PER_DEG_LON * PX_PER_M,
    y: (BOUNDS.maxLat - lat) * M_PER_DEG_LAT * PX_PER_M,
  };
}

export function unproject(x: number, y: number): { lon: number; lat: number } {
  return {
    lon: BOUNDS.minLon + x / PX_PER_M / M_PER_DEG_LON,
    lat: BOUNDS.maxLat - y / PX_PER_M / M_PER_DEG_LAT,
  };
}

export function ringPoints(coords: unknown): string {
  const rings = coords as number[][][];
  const ring = Array.isArray(rings) ? rings[0] : undefined;
  if (!ring) return "";
  return ring
    .map((pt) => {
      const p = project(pt[0] ?? 0, pt[1] ?? 0);
      return `${p.x.toFixed(1)},${p.y.toFixed(1)}`;
    })
    .join(" ");
}

export function pointOf(coords: unknown): { lon: number; lat: number } | null {
  const c = coords as number[];
  if (!Array.isArray(c) || typeof c[0] !== "number" || typeof c[1] !== "number") return null;
  return { lon: c[0], lat: c[1] };
}

export function round(value: number, digits = 4): number {
  const f = 10 ** digits;
  return Math.round(value * f) / f;
}
