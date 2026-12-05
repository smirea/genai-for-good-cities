# SPDX-License-Identifier: Apache-2.0
"""Non-generative analytical tools for Zindi (PDF, OCR, DOCX, tables/SQL, GeoJSON, CityJSON 3D BAG, BM25, units).

Strictly excludes generative models (no SmolDocling, no TrOCR, no TableFormer) to obey
Zindi's one-generative-model rule. Uses Apache-2.0 pypdfium2 + optional Tesseract CTC OCR.
"""
from __future__ import annotations

import ast
import csv
import json
import math
import operator
import re
import shutil
import sqlite3
import subprocess
import tempfile
import time
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import openpyxl
import pdfplumber
from pyproj import Transformer

GCAL_TO_MWH = 1.163
M2_PER_HECTARE = 10_000.0
IMAGE_SUFFIXES = frozenset({".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".webp"})
_BM25_STOPWORDS = frozenset(
    {
        "the", "and", "for", "with", "from", "that", "this", "what", "when", "where", "which",
        "how", "many", "much", "does", "are", "was", "were", "have", "has", "had", "into",
        "under", "per", "about", "between", "within", "using", "only", "provided", "source",
    }
)


def safe_eval_math(expression: str) -> float:
    """AST-validated deterministic arithmetic evaluator (no exec/eval of arbitrary Python)."""
    allowed_bin = {
        ast.Add: operator.add,
        ast.Sub: operator.sub,
        ast.Mult: operator.mul,
        ast.Div: operator.truediv,
        ast.Pow: operator.pow,
        ast.FloorDiv: operator.floordiv,
        ast.Mod: operator.mod,
    }
    allowed_unary = {ast.UAdd: operator.pos, ast.USub: operator.neg}

    def _eval(node: ast.AST) -> float:
        if isinstance(node, ast.Expression):
            return _eval(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, int | float):
            return float(node.value)
        if isinstance(node, ast.BinOp) and type(node.op) in allowed_bin:
            return float(allowed_bin[type(node.op)](_eval(node.left), _eval(node.right)))
        if isinstance(node, ast.UnaryOp) and type(node.op) in allowed_unary:
            return float(allowed_unary[type(node.op)](_eval(node.operand)))
        if isinstance(node, ast.Name) and node.id == "pi":
            return math.pi
        raise ValueError(f"Disallowed expression node: {type(node).__name__}")

    tree = ast.parse(expression, mode="eval")
    return _eval(tree)


def circumference_to_dbh_cm(circumference_cm: float) -> float:
    return round(circumference_cm / math.pi, 3)


def gcal_to_kwh(gcal: float) -> float:
    return round(gcal * GCAL_TO_MWH * 1000.0, 3)


def gas_m3_to_kwh(m3: float, calorific_kwh_per_m3: float) -> float:
    return round(m3 * calorific_kwh_per_m3, 3)


def m2_to_hectares(area_m2: float) -> float:
    return round(area_m2 / M2_PER_HECTARE, 4)


def parse_hhmm_to_minutes(hhmm: str) -> int:
    parts = hhmm.strip().split(":")
    return int(parts[0]) * 60 + int(parts[1])


def compute_headway_minutes(
    csv_path: Path,
    *,
    route_id: str,
    stop_id: str,
    start_hhmm: str,
    end_hhmm: str,
    inclusive_end: bool = True,
    service_filter: str | None = None,
) -> dict[str, Any]:
    """Compute deterministic transit headway (minutes) with exact row citations and schema guards."""
    t_start = parse_hhmm_to_minutes(start_hhmm)
    t_end = parse_hhmm_to_minutes(end_hhmm)
    matched: list[tuple[int, int]] = []
    with csv_path.open("r", encoding="utf-8", errors="replace", newline="") as fh:
        reader = csv.DictReader(fh)
        fields = set(reader.fieldnames or [])
        time_col = "departure_time" if "departure_time" in fields else ("arrival_time" if "arrival_time" in fields else None)
        if time_col is None or "route_id" not in fields or "stop_id" not in fields:
            return {
                "count": 0,
                "mean_headway_min": None,
                "rows": [],
                "schema_error": f"CSV '{csv_path.name}' missing required headway columns (found: {sorted(fields)})",
            }
        for row_num, row in enumerate(reader, start=2):
            if (row.get("route_id") or "").strip() != route_id or (row.get("stop_id") or "").strip() != stop_id:
                continue
            if service_filter and (row.get("service_id") or "").strip() != service_filter:
                continue
            raw_t = (row.get(time_col) or "").strip()
            if not raw_t or ":" not in raw_t:
                continue
            try:
                dep = parse_hhmm_to_minutes(raw_t)
            except (ValueError, IndexError):
                continue
            in_win = (t_start <= dep <= t_end) if inclusive_end else (t_start <= dep < t_end)
            if in_win:
                matched.append((dep, row_num))

    matched.sort(key=lambda pair: pair[0])
    if len(matched) < 2:
        return {
            "count": len(matched),
            "mean_headway_min": None,
            "rows": [r for _, r in matched],
            "row_range": f"rows {min(r for _, r in matched)}-{max(r for _, r in matched)}" if matched else "no rows",
        }
    gaps = [matched[i + 1][0] - matched[i][0] for i in range(len(matched) - 1)]
    return {
        "count": len(matched),
        "departures_min": [t for t, _ in matched],
        "gaps_min": gaps,
        "mean_headway_min": round(sum(gaps) / len(gaps), 2),
        "rows": [r for _, r in matched],
        "row_range": f"rows {min(r for _, r in matched)}-{max(r for _, r in matched)}",
    }


def _ring_area_2d(pts: list[tuple[float, float]]) -> float:
    if len(pts) < 3:
        return 0.0
    acc = 0.0
    for i in range(len(pts)):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % len(pts)]
        acc += x1 * y2 - x2 * y1
    return abs(acc) * 0.5


def _ring_perimeter_2d(pts: list[tuple[float, float]]) -> float:
    if len(pts) < 2:
        return 0.0
    total = 0.0
    for i in range(len(pts) - 1):
        total += math.hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1])
    if pts[0] != pts[-1]:
        total += math.hypot(pts[0][0] - pts[-1][0], pts[0][1] - pts[-1][1])
    return total


def _polyline_length_2d(pts: list[tuple[float, float]]) -> float:
    if len(pts) < 2:
        return 0.0
    return sum(math.hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]) for i in range(len(pts) - 1))


def _point_in_ring_2d(x: float, y: float, ring: list[tuple[float, float]]) -> bool:
    inside = False
    n = len(ring)
    j = n - 1
    for i in range(n):
        xi, yi = ring[i]
        xj, yj = ring[j]
        if ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / ((yj - yi) + 1e-15) + xi):
            inside = not inside
        j = i
    return inside


def _point_to_segment_dist_2d(px: float, py: float, ax: float, ay: float, bx: float, by: float) -> float:
    dx, dy = bx - ax, by - ay
    if dx == 0.0 and dy == 0.0:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def select_metric_epsg_for_wgs84(lon: float, lat: float) -> str:
    """Choose an accurate local metric projected CRS for a WGS84 `(lon, lat)` location."""
    if 3.2 <= lon <= 7.3 and 50.7 <= lat <= 53.7:
        return "EPSG:28992"
    zone = max(1, min(60, int(math.floor((lon + 180.0) / 6.0)) + 1))
    return f"EPSG:326{zone:02d}" if lat >= 0.0 else f"EPSG:327{zone:02d}"


def _extract_first_lonlat(coords: Any) -> tuple[float, float] | None:
    if isinstance(coords, list | tuple) and len(coords) >= 2 and isinstance(coords[0], int | float) and isinstance(coords[1], int | float):
        return (float(coords[0]), float(coords[1]))
    if isinstance(coords, list | tuple):
        for item in coords:
            hit = _extract_first_lonlat(item)
            if hit is not None:
                return hit
    return None


def analyze_geojson_features(
    geojson: dict[str, Any],
    *,
    property_filter: dict[str, str] | None = None,
    metric_epsg: str | None = None,
) -> dict[str, Any]:
    """Compute metric LineString lengths and Polygon/MultiPolygon areas/perimeters in a local metric CRS."""
    features = geojson.get("features") or []
    sample_pt: tuple[float, float] | None = None
    for feat in features:
        sample_pt = _extract_first_lonlat((feat.get("geometry") or {}).get("coordinates"))
        if sample_pt is not None:
            break

    if metric_epsg is not None:
        resolved_epsg = metric_epsg
    elif sample_pt is not None:
        lon, lat = sample_pt
        resolved_epsg = select_metric_epsg_for_wgs84(lon, lat) if (-180.0 <= lon <= 180.0 and -90.0 <= lat <= 90.0) else "EPSG:28992"
    else:
        resolved_epsg = "EPSG:3857"

    needs_transform = sample_pt is not None and (-180.0 <= sample_pt[0] <= 180.0 and -90.0 <= sample_pt[1] <= 90.0)
    to_metric = Transformer.from_crs("EPSG:4326", resolved_epsg, always_xy=True) if needs_transform else None

    def _proj(pt: list[float]) -> tuple[float, float]:
        if to_metric is None:
            return (float(pt[0]), float(pt[1]))
        x, y = to_metric.transform(float(pt[0]), float(pt[1]))
        return (float(x), float(y))

    def _poly_metrics(rings: list[list[list[float]]]) -> tuple[float, float]:
        if not rings:
            return (0.0, 0.0)
        outer = [_proj(p) for p in rings[0]]
        area = _ring_area_2d(outer)
        perim = _ring_perimeter_2d(outer)
        for hole in rings[1:]:
            area = max(0.0, area - _ring_area_2d([_proj(p) for p in hole]))
        return (area, perim)

    records: list[dict[str, Any]] = []
    total_length_m = 0.0
    total_area_m2 = 0.0
    geom_counts: dict[str, int] = {}

    for idx, feat in enumerate(features):
        props = feat.get("properties") or {}
        if property_filter:
            matched = True
            for fk, fv in property_filter.items():
                actual = str(props.get(fk, "")).strip().lower()
                if fv.strip().lower() not in actual:
                    matched = False
                    break
            if not matched:
                continue
        geom = feat.get("geometry") or {}
        gtype = str(geom.get("type") or "Unknown")
        coords = geom.get("coordinates") or []
        geom_counts[gtype] = geom_counts.get(gtype, 0) + 1
        fid = str(feat.get("id") or props.get("id") or props.get("route_id") or props.get("name") or f"feat_{idx}")
        rec: dict[str, Any] = {"feature_id": fid, "geometry_type": gtype, "properties": props}
        if gtype == "LineString":
            lm = _polyline_length_2d([_proj(p) for p in coords])
            rec["length_m"] = round(lm, 2)
            rec["length_km"] = round(lm / 1000.0, 4)
            total_length_m += lm
        elif gtype == "MultiLineString":
            lm = sum(_polyline_length_2d([_proj(p) for p in line]) for line in coords)
            rec["length_m"] = round(lm, 2)
            rec["length_km"] = round(lm / 1000.0, 4)
            total_length_m += lm
        elif gtype == "Polygon":
            area, perim = _poly_metrics(coords)
            rec["area_m2"] = round(area, 2)
            rec["area_ha"] = m2_to_hectares(area)
            rec["perimeter_m"] = round(perim, 2)
            total_area_m2 += area
        elif gtype == "MultiPolygon":
            area = 0.0
            perim = 0.0
            for poly_rings in coords:
                a, p = _poly_metrics(poly_rings)
                area += a
                perim += p
            rec["area_m2"] = round(area, 2)
            rec["area_ha"] = m2_to_hectares(area)
            rec["perimeter_m"] = round(perim, 2)
            total_area_m2 += area
        records.append(rec)

    return {
        "metric_crs": resolved_epsg,
        "feature_count": len(records),
        "geometry_counts": geom_counts,
        "total_length_m": round(total_length_m, 2),
        "total_length_km": round(total_length_m / 1000.0, 4),
        "total_area_m2": round(total_area_m2, 2),
        "total_area_ha": m2_to_hectares(total_area_m2),
        "features": records[:50],
    }


def count_points_within_metric_buffer(
    points_geojson: dict[str, Any],
    polygon_coords_wgs84: list[list[float]],
    *,
    buffer_m: float,
    metric_epsg: str | None = None,
) -> dict[str, Any]:
    """Reprojects WGS84 inputs to a location-appropriate metric CRS before evaluating buffer distance."""
    if metric_epsg is None:
        if polygon_coords_wgs84:
            avg_lon = sum(pt[0] for pt in polygon_coords_wgs84) / len(polygon_coords_wgs84)
            avg_lat = sum(pt[1] for pt in polygon_coords_wgs84) / len(polygon_coords_wgs84)
            resolved_epsg = select_metric_epsg_for_wgs84(avg_lon, avg_lat)
        else:
            resolved_epsg = "EPSG:3857"
    else:
        resolved_epsg = metric_epsg

    to_metric = Transformer.from_crs("EPSG:4326", resolved_epsg, always_xy=True)
    poly_m = [to_metric.transform(lon, lat) for lon, lat in polygon_coords_wgs84]
    matched_ids: list[str] = []
    distances: dict[str, float] = {}

    for feat in points_geojson.get("features", []):
        geom = feat.get("geometry") or {}
        if geom.get("type") != "Point":
            continue
        lon, lat = geom["coordinates"][:2]
        px, py = to_metric.transform(lon, lat)
        fid = str(feat.get("id") or feat.get("properties", {}).get("stop_id") or feat.get("properties", {}).get("id"))
        if _point_in_ring_2d(px, py, poly_m):
            dist = 0.0
        else:
            dist = min(
                _point_to_segment_dist_2d(px, py, poly_m[i][0], poly_m[i][1], poly_m[(i + 1) % len(poly_m)][0], poly_m[(i + 1) % len(poly_m)][1])
                for i in range(len(poly_m))
            )
        if dist <= buffer_m:
            matched_ids.append(fid)
            distances[fid] = round(dist, 2)

    return {
        "metric_crs": resolved_epsg,
        "buffer_m": buffer_m,
        "count": len(matched_ids),
        "feature_ids": matched_ids,
        "distances_m": distances,
    }


def _find_key_value_in_file(path: Path, key: str, *, chunk_size: int = 1_048_576) -> Any | None:
    """Incrementally scan a potentially large JSON file to decode a single keyed value without loading the whole file."""
    needle = f'"{key}"'.encode()
    decoder = json.JSONDecoder()
    file_size = path.stat().st_size
    with path.open("rb") as fh:
        pos = 0
        overlap = len(needle) + 16
        while pos < file_size:
            fh.seek(pos)
            chunk = fh.read(chunk_size)
            if not chunk:
                break
            search_from = 0
            while True:
                idx = chunk.find(needle, search_from)
                if idx == -1:
                    break
                abs_after_key = pos + idx + len(needle)
                fh.seek(abs_after_key)
                tail = fh.read(64)
                colon_idx = tail.find(b":")
                if colon_idx != -1 and tail[:colon_idx].strip() == b"":
                    val_start = abs_after_key + colon_idx + 1
                    win = 65_536
                    while True:
                        fh.seek(val_start)
                        raw_bytes = fh.read(win)
                        text = raw_bytes.decode("utf-8", errors="ignore").lstrip()
                        if not text:
                            break
                        try:
                            val, _ = decoder.raw_decode(text)
                            return val
                        except json.JSONDecodeError:
                            if len(raw_bytes) < win or win > 32 * 1024 * 1024:
                                break
                            win *= 2
                search_from = idx + len(needle)
            if pos + len(chunk) >= file_size:
                break
            pos += chunk_size - overlap
    return None


def _stream_cityjson_vertices(path: Path, needed_indices: set[int], *, chunk_size: int = 1_048_576) -> dict[int, list[float]]:
    """Stream ONLY the required vertex indices from a large CityJSON `"vertices": [[x,y,z], ...]` array."""
    if not needed_indices:
        return {}
    max_idx = max(needed_indices)
    found: dict[int, list[float]] = {}
    needle = b'"vertices"'
    file_size = path.stat().st_size

    arr_start: int | None = None
    with path.open("rb") as fh:
        pos = 0
        overlap = len(needle) + 16
        while pos < file_size and arr_start is None:
            fh.seek(pos)
            chunk = fh.read(chunk_size)
            if not chunk:
                break
            idx = chunk.find(needle)
            if idx != -1:
                fh.seek(pos + idx + len(needle))
                probe = fh.read(128)
                colon = probe.find(b":")
                bracket = probe.find(b"[", colon + 1) if colon != -1 else -1
                if colon != -1 and bracket != -1 and probe[:colon].strip() == b"" and probe[colon + 1 : bracket].strip() == b"":
                    arr_start = pos + idx + len(needle) + bracket + 1
                    break
            if pos + len(chunk) >= file_size:
                break
            pos += chunk_size - overlap

        if arr_start is None:
            return found

        fh.seek(arr_start)
        buf = ""
        v_idx = 0
        while v_idx <= max_idx:
            raw = fh.read(chunk_size)
            if not raw and not buf:
                break
            buf += raw.decode("utf-8", errors="ignore")
            scan = 0
            while v_idx <= max_idx:
                lb = buf.find("[", scan)
                if lb == -1:
                    rb_outer = buf.find("]", scan)
                    if rb_outer != -1:
                        return found
                    buf = buf[scan:]
                    break
                rb = buf.find("]", lb + 1)
                if rb == -1:
                    buf = buf[lb:]
                    break
                if v_idx in needed_indices:
                    triplet = [float(p.strip()) for p in buf[lb + 1 : rb].split(",")]
                    found[v_idx] = triplet
                v_idx += 1
                scan = rb + 1
            else:
                break
            if not raw:
                break
    return found


def _collect_vertex_indices(obj: Any, out: set[int]) -> None:
    if isinstance(obj, int) and not isinstance(obj, bool):
        out.add(obj)
    elif isinstance(obj, list):
        for item in obj:
            _collect_vertex_indices(item, out)


def is_cityjson_file(path: Path) -> bool:
    """Detect CityJSON / CityJSONSeq files by name (`*.city.json`, `3dbag`) OR header peek."""
    low = path.name.lower()
    if low.endswith((".city.json", ".city.jsonl")) or "cityjson" in low or "3dbag" in low:
        return True
    if path.suffix.lower() not in {".json", ".jsonl"}:
        return False
    try:
        with path.open("rb") as fh:
            head = fh.read(512).decode("utf-8", errors="ignore")
        return '"CityJSON"' in head or '"CityObjects"' in head
    except OSError:
        return False


def inspect_cityjson_building(cityjson_path: Path, object_id: str) -> dict[str, Any]:
    """Stream-inspect a CityJSON or CityJSONSeq (.jsonl) building without loading the entire file into memory.

    Prefers semantic `GroundSurface` faces for footprint area; when semantics are absent, picks the
    lowest-elevation horizontal faces instead of overhanging roof planes.
    """
    if cityjson_path.suffix.lower() == ".jsonl":
        transform = {"scale": [1.0, 1.0, 1.0], "translate": [0.0, 0.0, 0.0]}
        crs = "EPSG:28992"
        target_obj: dict[str, Any] | None = None
        child_objs: dict[str, dict[str, Any]] = {}
        line_verts: list[list[float]] = []
        with cityjson_path.open("r", encoding="utf-8") as fh:
            for line_num, line in enumerate(fh):
                line = line.strip()
                if not line:
                    continue
                rec = json.loads(line)
                if line_num == 0 and rec.get("type") == "CityJSON":
                    transform = rec.get("transform") or transform
                    crs = rec.get("metadata", {}).get("referenceSystem", crs)
                    continue
                objs = rec.get("CityObjects", {})
                if object_id in objs:
                    target_obj = objs[object_id]
                    child_objs = objs
                    line_verts = rec.get("vertices", [])
                    break
        if target_obj is None:
            raise KeyError(f"CityObject '{object_id}' not found in {cityjson_path.name}")
        vertices_map = {i: v for i, v in enumerate(line_verts)}
    else:
        meta = _find_key_value_in_file(cityjson_path, "metadata") or {}
        transform = _find_key_value_in_file(cityjson_path, "transform") or {
            "scale": [1.0, 1.0, 1.0],
            "translate": [0.0, 0.0, 0.0],
        }
        crs = meta.get("referenceSystem", "EPSG:28992") if isinstance(meta, dict) else "EPSG:28992"
        target_obj = _find_key_value_in_file(cityjson_path, object_id)
        if not isinstance(target_obj, dict):
            raise KeyError(f"CityObject '{object_id}' not found in {cityjson_path.name}")
        child_objs = {}
        for cid in target_obj.get("children", []):
            c_obj = _find_key_value_in_file(cityjson_path, str(cid))
            if isinstance(c_obj, dict):
                child_objs[str(cid)] = c_obj
        needed: set[int] = set()
        for g in target_obj.get("geometry", []):
            _collect_vertex_indices(g.get("boundaries", []), needed)
        for c_obj in child_objs.values():
            for g in c_obj.get("geometry", []):
                _collect_vertex_indices(g.get("boundaries", []), needed)
        vertices_map = _stream_cityjson_vertices(cityjson_path, needed)

    scale = transform.get("scale", [1.0, 1.0, 1.0])
    translate = transform.get("translate", [0.0, 0.0, 0.0])
    attrs = target_obj.get("attributes", {})

    def _decode_vertex(idx: int) -> tuple[float, float, float]:
        vx, vy, vz = vertices_map[idx]
        return (
            vx * scale[0] + translate[0],
            vy * scale[1] + translate[1],
            vz * scale[2] + translate[2],
        )

    geoms = list(target_obj.get("geometry", []))
    for child_id in target_obj.get("children", []):
        child = child_objs.get(child_id)
        if child:
            geoms.extend(child.get("geometry", []))

    all_z: list[float] = []
    ground_surface_areas: list[float] = []
    horizontal_faces: list[tuple[float, float]] = []  # (mean_z, area_m2)

    for geom in geoms:
        boundaries = geom.get("boundaries", [])
        gtype = geom.get("type")
        sem = geom.get("semantics") or {}
        sem_surfaces = sem.get("surfaces") or []
        sem_values = sem.get("values")

        surface_entries: list[tuple[list[list[int]], str | None]] = []
        if gtype == "Solid":
            for s_idx, shell in enumerate(boundaries):
                shell_vals = sem_values[s_idx] if isinstance(sem_values, list) and s_idx < len(sem_values) and isinstance(sem_values[s_idx], list) else None
                for f_idx, surf in enumerate(shell):
                    stype = None
                    if shell_vals is not None and f_idx < len(shell_vals) and isinstance(shell_vals[f_idx], int):
                        sv = shell_vals[f_idx]
                        if 0 <= sv < len(sem_surfaces):
                            stype = str(sem_surfaces[sv].get("type") or "")
                    surface_entries.append((surf, stype))
        elif gtype in {"MultiSurface", "CompositeSurface"}:
            for f_idx, surf in enumerate(boundaries):
                stype = None
                if isinstance(sem_values, list) and f_idx < len(sem_values) and isinstance(sem_values[f_idx], int):
                    sv = sem_values[f_idx]
                    if 0 <= sv < len(sem_surfaces):
                        stype = str(sem_surfaces[sv].get("type") or "")
                surface_entries.append((surf, stype))

        for surface, stype in surface_entries:
            if not surface or not surface[0]:
                continue
            pts3d = [_decode_vertex(i) for i in surface[0]]
            all_z.extend(p[2] for p in pts3d)
            area = _ring_area_2d([(p[0], p[1]) for p in pts3d])
            if len(surface) > 1:
                for hole in surface[1:]:
                    if hole:
                        hole_pts = [_decode_vertex(i) for i in hole]
                        area = max(0.0, area - _ring_area_2d([(p[0], p[1]) for p in hole_pts]))
            if stype == "GroundSurface" and area > 0.0:
                ground_surface_areas.append(area)
            z_span = max(p[2] for p in pts3d) - min(p[2] for p in pts3d)
            if z_span < 0.05 and area > 0.0:
                mean_z = sum(p[2] for p in pts3d) / len(pts3d)
                horizontal_faces.append((mean_z, area))

    footprint_area_m2: float | None = None
    if ground_surface_areas:
        footprint_area_m2 = sum(ground_surface_areas)
    elif horizontal_faces:
        min_z = min(z for z, _ in horizontal_faces)
        lowest = [a for z, a in horizontal_faces if z <= min_z + 0.5]
        footprint_area_m2 = sum(lowest) if len(lowest) > 1 and min(lowest) > 0 else max(lowest)

    h_ground = attrs.get("b3_h_maaiveld")
    h_roof = attrs.get("b3_h_dak_max") or attrs.get("b3_h_dak_70p")
    if h_ground is not None and h_roof is not None:
        height_m = round(float(h_roof) - float(h_ground), 2)
    elif all_z:
        height_m = round(max(all_z) - min(all_z), 2)
    else:
        height_m = None

    return {
        "object_id": object_id,
        "crs": crs,
        "height_m": height_m,
        "footprint_area_m2": round(footprint_area_m2, 2) if footprint_area_m2 is not None else None,
        "footprint_source": "GroundSurface" if ground_surface_areas else "lowest_horizontal_face",
        "attributes": attrs,
        "evidence": f"{cityjson_path.name}#CityObjects.{object_id}",
    }


def ocr_image_file(image_path: Path, *, lang: str = "eng") -> dict[str, Any]:
    """Run strictly non-generative Apache-2.0 Tesseract CTC OCR on an image file when available."""
    tess = shutil.which("tesseract")
    if not tess:
        return {
            "text": "",
            "mean_confidence": None,
            "ocr_available": False,
            "note": f"Image file '{image_path.name}' requires OCR (tesseract not installed) or a multimodal VLM profile.",
        }
    try:
        proc = subprocess.run(
            [tess, str(image_path), "stdout", "--oem", "1", "-l", lang, "tsv"],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        if proc.returncode != 0:
            proc_txt = subprocess.run(
                [tess, str(image_path), "stdout", "--oem", "1"],
                capture_output=True,
                text=True,
                timeout=30,
                check=False,
            )
            return {
                "text": (proc_txt.stdout or "").strip(),
                "mean_confidence": None,
                "ocr_available": True,
                "note": "tesseract plain fallback",
            }
        words: list[str] = []
        confs: list[float] = []
        for line in proc.stdout.splitlines()[1:]:
            cols = line.split("\t")
            if len(cols) >= 12:
                word = cols[11].strip()
                if word:
                    words.append(word)
                    try:
                        c = float(cols[10])
                        if c >= 0:
                            confs.append(c / 100.0)
                    except ValueError:
                        pass
        mean_conf = round(sum(confs) / len(confs), 3) if confs else None
        return {
            "text": " ".join(words).strip(),
            "mean_confidence": mean_conf,
            "ocr_available": True,
            "note": "tesseract_ctc_tsv",
        }
    except Exception as exc:
        return {
            "text": "",
            "mean_confidence": None,
            "ocr_available": False,
            "note": f"OCR failed cleanly: {exc}",
        }


def render_pdf_pages_to_images(pdf_path: Path, page_numbers: list[int], out_dir: Path, *, scale: float = 2.0) -> list[Path]:
    """Render selected 1-based PDF pages to PNGs via Apache-2.0 pypdfium2 (zero GPL rasterizers)."""
    import pypdfium2 as pdfium

    rendered: list[Path] = []
    doc = pdfium.PdfDocument(str(pdf_path))
    try:
        for pno in page_numbers:
            idx = pno - 1
            if 0 <= idx < len(doc):
                page = doc[idx]
                pil_img = page.render(scale=scale).to_pil()
                out_file = out_dir / f"{pdf_path.stem}_p{pno}.png"
                pil_img.save(out_file)
                rendered.append(out_file)
    finally:
        doc.close()
    return rendered


def extract_pdf_tables_and_text(
    pdf_path: Path,
    *,
    ocr_sparse_pages: bool = True,
    ocr_min_chars: int = 25,
) -> list[dict[str, Any]]:
    """Extract PDF text + tables per page; apply Apache-2.0 pypdfium2 + Tesseract OCR on sparse scanned pages."""
    pages: list[dict[str, Any]] = []
    sparse_indices: list[int] = []
    with pdfplumber.open(pdf_path) as pdf:
        for idx, page in enumerate(pdf.pages, start=1):
            tables = page.extract_tables() or []
            if not tables:
                tables = (
                    page.extract_tables(
                        table_settings={"vertical_strategy": "text", "horizontal_strategy": "text"}
                    )
                    or []
                )
            txt = (page.extract_text() or "").strip()
            is_sparse = len(txt) < ocr_min_chars and not tables
            if is_sparse:
                sparse_indices.append(idx)
            pages.append(
                {
                    "page": idx,
                    "text": txt,
                    "tables": tables,
                    "ocr_used": False,
                    "needs_vision": is_sparse,
                }
            )

    if ocr_sparse_pages and sparse_indices:
        try:
            with tempfile.TemporaryDirectory() as td:
                rendered = render_pdf_pages_to_images(pdf_path, sparse_indices, Path(td), scale=2.0)
                for pno, img_path in zip(sparse_indices, rendered, strict=False):
                    ocr_res = ocr_image_file(img_path)
                    if ocr_res["text"]:
                        pages[pno - 1]["text"] = ocr_res["text"]
                        pages[pno - 1]["ocr_used"] = True
                        pages[pno - 1]["needs_vision"] = False
                        pages[pno - 1]["ocr_confidence"] = ocr_res["mean_confidence"]
        except Exception:
            pass

    return pages


def read_all_xlsx_sheets(xlsx_path: Path) -> list[dict[str, Any]]:
    """Read EVERY sheet of an Excel workbook (never silently dropping Sheet 2+)."""
    wb = openpyxl.load_workbook(xlsx_path, data_only=True, read_only=True)
    sheets: list[dict[str, Any]] = []
    try:
        for name in wb.sheetnames:
            ws = wb[name]
            rows = [list(r) for r in ws.iter_rows(values_only=True)]
            sheets.append({"sheet": name, "rows": rows})
    finally:
        wb.close()
    return sheets


def read_xlsx_table(xlsx_path: Path, sheet_name: str | None = None) -> dict[str, Any]:
    wb = openpyxl.load_workbook(xlsx_path, data_only=True, read_only=True)
    try:
        target = sheet_name or wb.sheetnames[0]
        ws = wb[target]
        rows = [list(r) for r in ws.iter_rows(values_only=True)]
        return {"sheet": target, "rows": rows}
    finally:
        wb.close()


def extract_docx_text_and_tables(docx_path: Path) -> dict[str, Any]:
    """Extract all paragraphs and tables from a Word (.docx) document using MIT python-docx."""
    import docx

    document = docx.Document(str(docx_path))
    paragraphs = [p.text.strip() for p in document.paragraphs if p.text and p.text.strip()]
    tables: list[list[list[str]]] = []
    for tbl in document.tables:
        t_rows: list[list[str]] = []
        for row in tbl.rows:
            cells = [c.text.strip().replace("\n", " ") for c in row.cells]
            if any(cells):
                t_rows.append(cells)
        if t_rows:
            tables.append(t_rows)
    return {"paragraphs": paragraphs, "tables": tables}


def _sanitize_sql_ident(name: str, fallback: str = "col") -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_]+", "_", name.strip().lower()).strip("_")
    if not cleaned:
        cleaned = fallback
    if cleaned[0].isdigit():
        cleaned = f"c_{cleaned}"
    return cleaned[:60]


_IDENTIFIER_COL_RE = re.compile(
    r"(?:^|_)(?:id|ids|code|codes|no|nr|name|names|zip|zipcode|postal|postcode|phone|tel|key|ref|sku|iban|isin)$",
    re.IGNORECASE,
)
_NUMERIC_METRIC_COL_RE = re.compile(
    r"(?:^|_)(?:count|cnt|num|total|sum|avg|mean|min|max|qty|quantity|seq|sequence|ridership|km|m|m2|ha|pct|percent|rate|cost|price|fee|kwh|mwh|gcal|minutes|seconds|hours|year|age|dbh|height|area|length|lat|lon|latitude|longitude)(?:$|_)",
    re.IGNORECASE,
)


def _is_identifier_column(col_name: str) -> bool:
    if _NUMERIC_METRIC_COL_RE.search(col_name):
        return False
    return bool(_IDENTIFIER_COL_RE.search(col_name))


def _coerce_sql_value(raw: Any, *, force_text: bool = False) -> int | float | str | None:
    if raw is None:
        return None
    if force_text:
        s = str(raw).strip()
        return s if s != "" else None
    if isinstance(raw, bool):
        return int(raw)
    if isinstance(raw, int | float):
        return raw
    s = str(raw).strip()
    if s == "":
        return None
    # Preserve leading-zero numeric identifiers (e.g. GTFS stop/route IDs like "00123") as TEXT.
    if re.fullmatch(r"0\d+", s):
        return s
    if re.fullmatch(r"-?\d+", s):
        try:
            return int(s)
        except ValueError:
            return s
    if re.fullmatch(r"-?\d+\.\d+", s):
        try:
            return float(s)
        except ValueError:
            return s
    return s


def _looks_like_csv_or_gtfs(path: Path) -> bool:
    suf = path.suffix.lower()
    if suf == ".csv":
        return True
    if suf == ".txt":
        try:
            with path.open("r", encoding="utf-8", errors="replace") as fh:
                first = fh.readline().strip()
                second = fh.readline().strip()
            if "," in first and "," in second:
                h_cols = [c.strip() for c in first.split(",")]
                if len(h_cols) >= 2 and all(re.fullmatch(r"[A-Za-z0-9_ .-]+", c) for c in h_cols if c):
                    return True
        except OSError:
            return False
    return False


class TabularSQLWorkspace:
    """In-memory read-only SQLite engine over CSV, GTFS .txt, and all XLSX sheets with exact row numbers."""

    def __init__(self) -> None:
        self._conn = sqlite3.connect(":memory:")
        self._conn.row_factory = sqlite3.Row
        self.tables: dict[str, dict[str, Any]] = {}

    def close(self) -> None:
        self._conn.close()

    def _register_rows(
        self,
        table_base: str,
        raw_headers: list[Any],
        data_rows: list[tuple[int, list[Any]]],
        *,
        source_id: str,
        origin_label: str,
    ) -> str | None:
        if not raw_headers or not data_rows:
            return None
        table_name = _sanitize_sql_ident(table_base, "tbl")
        suffix = 2
        while table_name in self.tables:
            table_name = f"{_sanitize_sql_ident(table_base, 'tbl')}_{suffix}"
            suffix += 1

        seen_cols: set[str] = {"__row_num__"}
        col_names: list[str] = []
        for idx, h in enumerate(raw_headers):
            base = _sanitize_sql_ident(str(h or f"col_{idx + 1}"), f"col_{idx + 1}")
            cand = base
            n = 2
            while cand in seen_cols:
                cand = f"{base}_{n}"
                n += 1
            seen_cols.add(cand)
            col_names.append(cand)

        col_types: list[str] = []
        for c_idx, cname in enumerate(col_names):
            if _is_identifier_column(cname):
                col_types.append("TEXT")
                continue
            saw_int = False
            saw_float = False
            saw_text = False
            for _, r in data_rows:
                val = _coerce_sql_value(r[c_idx]) if c_idx < len(r) else None
                if val is None:
                    continue
                if isinstance(val, int) and not isinstance(val, bool):
                    saw_int = True
                elif isinstance(val, float):
                    saw_float = True
                else:
                    saw_text = True
                    break
            if saw_text or (not saw_int and not saw_float):
                col_types.append("TEXT")
            elif saw_float:
                col_types.append("REAL")
            else:
                col_types.append("INTEGER")

        col_defs = ['"__row_num__" INTEGER'] + [
            f'"{cname}" {ctype}' for cname, ctype in zip(col_names, col_types, strict=True)
        ]
        self._conn.execute(f'CREATE TABLE "{table_name}" ({", ".join(col_defs)})')
        placeholders = ", ".join(["?"] * (len(col_names) + 1))
        insert_sql = f'INSERT INTO "{table_name}" VALUES ({placeholders})'

        batch: list[tuple[Any, ...]] = []
        for row_num, vals in data_rows:
            row_tuple: list[Any] = [row_num]
            for c_idx, ctype in enumerate(col_types):
                raw_val = vals[c_idx] if c_idx < len(vals) else None
                coerced = _coerce_sql_value(raw_val, force_text=(ctype == "TEXT"))
                if ctype == "TEXT" and coerced is not None:
                    coerced = str(coerced)
                elif ctype in {"INTEGER", "REAL"} and isinstance(coerced, str):
                    coerced = None
                row_tuple.append(coerced)
            batch.append(tuple(row_tuple))
        self._conn.executemany(insert_sql, batch)
        self._conn.commit()

        self.tables[table_name] = {
            "source_id": source_id,
            "origin": origin_label,
            "columns": list(zip(col_names, col_types, strict=True)),
            "row_count": len(batch),
            "sample_rows": [dict(zip(["__row_num__", *col_names], row, strict=True)) for row in batch[:2]],
        }
        return table_name

    def load_file(self, source_id: str, path: Path, *, max_rows: int = 200_000) -> list[str]:
        loaded: list[str] = []
        suf = path.suffix.lower()
        if _looks_like_csv_or_gtfs(path):
            with path.open("r", encoding="utf-8", errors="replace", newline="") as fh:
                reader = csv.reader(fh)
                headers = next(reader, None)
                if headers:
                    rows: list[tuple[int, list[Any]]] = []
                    for r_num, row in enumerate(reader, start=2):
                        if len(rows) >= max_rows:
                            break
                        if any(c.strip() for c in row):
                            rows.append((r_num, row))
                    tname = self._register_rows(path.stem, headers, rows, source_id=source_id, origin_label=path.name)
                    if tname:
                        loaded.append(tname)
        elif suf == ".xlsx":
            for sh in read_all_xlsx_sheets(path):
                all_rows = [r for r in sh["rows"] if any(c is not None and str(c).strip() != "" for c in r)]
                if len(all_rows) < 2:
                    continue
                headers = list(all_rows[0])
                data_rows: list[tuple[int, list[Any]]] = []
                header_seen = False
                for r_num, row in enumerate(sh["rows"], start=1):
                    if not any(c is not None and str(c).strip() != "" for c in row):
                        continue
                    if not header_seen:
                        header_seen = True
                        continue
                    data_rows.append((r_num, list(row)))
                    if len(data_rows) >= max_rows:
                        break
                tname = self._register_rows(
                    f"{path.stem}__{sh['sheet']}",
                    headers,
                    data_rows,
                    source_id=source_id,
                    origin_label=f"{path.name}!{sh['sheet']}",
                )
                if tname:
                    loaded.append(tname)
        return loaded

    def schema_summary(self, *, max_chars: int = 6000) -> str:
        if not self.tables:
            return ""
        parts: list[str] = []
        for tname, meta in self.tables.items():
            cols = ", ".join(f"{c}:{t}" for c, t in meta["columns"])
            sample = json.dumps(meta["sample_rows"][:1], ensure_ascii=False) if meta["sample_rows"] else "[]"
            parts.append(
                f"TABLE {tname} (source={meta['source_id']} {meta['origin']}, rows={meta['row_count']}): "
                f"cols=[__row_num__:INTEGER, {cols}] sample={sample[:280]}"
            )
        return "\n".join(parts)[:max_chars]

    def execute_readonly_sql(self, sql: str, *, max_rows: int = 50, timeout_seconds: float = 2.0) -> dict[str, Any]:
        """Run a strictly read-only SELECT query guarded by SQLite's C-level authorizer and a wall-clock timeout."""
        cleaned = sql.strip().rstrip(";")
        if not cleaned or not re.match(r"^(?:SELECT|WITH)\b", cleaned, flags=re.IGNORECASE):
            raise ValueError("Only read-only SELECT / WITH SQL queries are allowed.")
        if ";" in cleaned:
            raise ValueError("Multiple SQL statements are not allowed.")

        allowed_actions = {
            sqlite3.SQLITE_SELECT,
            sqlite3.SQLITE_READ,
            sqlite3.SQLITE_FUNCTION,
        }
        if hasattr(sqlite3, "SQLITE_RECURSIVE"):
            allowed_actions.add(sqlite3.SQLITE_RECURSIVE)

        def _authorizer(action: int, _arg1: Any, _arg2: Any, _db: Any, _trigger: Any) -> int:
            return sqlite3.SQLITE_OK if action in allowed_actions else sqlite3.SQLITE_DENY

        deadline = time.monotonic() + max(0.05, float(timeout_seconds))

        def _progress() -> int:
            return 1 if time.monotonic() > deadline else 0

        self._conn.set_authorizer(_authorizer)
        self._conn.set_progress_handler(_progress, 10_000)
        try:
            cur = self._conn.execute(cleaned)
            cols = [d[0] for d in (cur.description or [])]
            fetched = cur.fetchmany(max_rows + 1)
            truncated = len(fetched) > max_rows
            rows = [dict(zip(cols, r, strict=True)) for r in fetched[:max_rows]]
            return {
                "columns": cols,
                "rows": rows,
                "returned_count": len(rows),
                "truncated": truncated,
            }
        except sqlite3.OperationalError as exc:
            if "interrupted" in str(exc).lower():
                raise TimeoutError(f"SQL query exceeded {timeout_seconds:.1f}s execution limit.") from exc
            raise
        finally:
            self._conn.set_progress_handler(None, 0)
            self._conn.set_authorizer(None)


@dataclass(frozen=True)
class IndexedChunk:
    source_id: str
    filename: str
    path: Path
    locator: str
    text: str
    tokens: tuple[str, ...]


def _tokenize_bm25(text: str) -> list[str]:
    """Unicode-aware BM25 tokenizer preserving Cyrillic/diacritics plus ASCII-folded forms."""
    out: list[str] = []
    for raw_tok in re.findall(r"[^\W_]{2,}", text.casefold(), flags=re.UNICODE):
        if raw_tok in _BM25_STOPWORDS:
            continue
        out.append(raw_tok)
        folded = "".join(
            ch for ch in unicodedata.normalize("NFKD", raw_tok) if not unicodedata.combining(ch)
        )
        if folded and folded != raw_tok and len(folded) >= 2 and folded not in _BM25_STOPWORDS:
            out.append(folded)
    return out


class ManifestBM25Index:
    """Zero-dependency Okapi BM25 retriever across all source formats for manifest-wide lookup."""

    def __init__(self, chunks: list[IndexedChunk]) -> None:
        self.chunks = chunks
        self._n = len(chunks)
        self._avgdl = sum(len(c.tokens) for c in chunks) / max(1, self._n)
        self._df: dict[str, int] = {}
        self._tf: list[dict[str, int]] = []
        for c in chunks:
            counts: dict[str, int] = {}
            for t in c.tokens:
                counts[t] = counts.get(t, 0) + 1
            self._tf.append(counts)
            for t in counts:
                self._df[t] = self._df.get(t, 0) + 1

    def search(self, query: str, *, top_k: int = 5, allowed_source_ids: set[str] | None = None) -> list[tuple[float, IndexedChunk]]:
        q_toks = _tokenize_bm25(query)
        if not q_toks or not self.chunks:
            return []
        k1, b = 1.5, 0.75
        scored: list[tuple[float, IndexedChunk]] = []
        for idx, chunk in enumerate(self.chunks):
            if allowed_source_ids is not None and chunk.source_id not in allowed_source_ids:
                continue
            tf_map = self._tf[idx]
            dl = len(chunk.tokens)
            score = 0.0
            for qt in q_toks:
                tf = tf_map.get(qt, 0)
                if tf == 0:
                    continue
                df = self._df.get(qt, 0)
                idf = math.log(1.0 + (self._n - df + 0.5) / (df + 0.5))
                score += idf * ((tf * (k1 + 1.0)) / (tf + k1 * (1.0 - b + b * dl / max(1.0, self._avgdl))))
            if score > 0.0:
                scored.append((score, chunk))
        scored.sort(key=lambda item: item[0], reverse=True)
        return scored[:top_k]

    @classmethod
    def build_from_files(cls, files: list[tuple[str, Path]], *, max_chunks_per_file: int = 40) -> ManifestBM25Index:
        chunks: list[IndexedChunk] = []
        for sid, path in files:
            if not path.exists() or not path.is_file():
                continue
            suf = path.suffix.lower()
            try:
                if suf == ".pdf":
                    for page in extract_pdf_tables_and_text(path)[:max_chunks_per_file]:
                        lines = [str(page["text"])] if page["text"] else []
                        for tbl in page["tables"]:
                            for row in tbl:
                                cells = [str(c).strip() if c is not None else "" for c in row]
                                if any(cells):
                                    lines.append(" | ".join(cells))
                        txt = "\n".join(lines).strip()
                        if txt:
                            chunks.append(IndexedChunk(sid, path.name, path, f"page {page['page']}", txt[:2500], tuple(_tokenize_bm25(f"{path.name} {txt}"))))
                elif suf == ".docx":
                    doc = extract_docx_text_and_tables(path)
                    blocks = list(doc["paragraphs"])
                    for t_i, tbl in enumerate(doc["tables"], start=1):
                        blocks.append(f"[Table {t_i}] " + " ; ".join(" | ".join(r) for r in tbl[:30]))
                    joined = "\n".join(blocks)
                    for part_i in range(0, len(joined), 1800):
                        seg = joined[part_i : part_i + 1800]
                        if seg.strip():
                            chunks.append(IndexedChunk(sid, path.name, path, f"chars {part_i}-{part_i + len(seg)}", seg, tuple(_tokenize_bm25(f"{path.name} {seg}"))))
                elif suf == ".xlsx":
                    for sh in read_all_xlsx_sheets(path):
                        rows = [r for r in sh["rows"] if any(c is not None and str(c).strip() != "" for c in r)]
                        if not rows:
                            continue
                        header_str = " | ".join(str(c).strip() if c is not None else "" for c in rows[0])
                        body_lines = [f"Sheet {sh['sheet']} headers: {header_str}"]
                        for r_i, r in enumerate(rows[1:80], start=2):
                            body_lines.append(f"Row {r_i}: " + " | ".join(str(c).strip() if c is not None else "" for c in r))
                        txt = "\n".join(body_lines)[:2500]
                        chunks.append(IndexedChunk(sid, path.name, path, f"sheet {sh['sheet']} ({len(rows)} rows)", txt, tuple(_tokenize_bm25(f"{path.name} {sh['sheet']} {txt}"))))
                elif _looks_like_csv_or_gtfs(path):
                    with path.open("r", encoding="utf-8", errors="replace", newline="") as fh:
                        reader = csv.reader(fh)
                        header = next(reader, [])
                        preview: list[str] = ["Header: " + " | ".join(c.strip() for c in header)]
                        total_rows = 0
                        for idx_r, row in enumerate(reader, start=2):
                            total_rows += 1
                            if idx_r <= 40:
                                preview.append(f"Row {idx_r}: " + " | ".join(c.strip() for c in row))
                        txt = "\n".join(preview)[:2500]
                        chunks.append(IndexedChunk(sid, path.name, path, f"CSV ({total_rows} data rows)", txt, tuple(_tokenize_bm25(f"{path.name} {txt}"))))
                elif suf in IMAGE_SUFFIXES:
                    res = ocr_image_file(path)
                    txt = res["text"] or res["note"]
                    chunks.append(IndexedChunk(sid, path.name, path, "image OCR", txt[:2500], tuple(_tokenize_bm25(f"{path.name} {txt}"))))
                elif is_cityjson_file(path):
                    with path.open("rb") as fh:
                        head = fh.read(16_384).decode("utf-8", errors="ignore")
                    obj_ids = re.findall(r'"(NL\.IMBAG\.Pand\.[A-Za-z0-9._-]+|BLDG_[A-Za-z0-9._-]+)"', head)[:30]
                    txt = f"CityJSON 3D buildings file {path.name}. Sample CityObjects: {', '.join(obj_ids)}"
                    chunks.append(IndexedChunk(sid, path.name, path, "CityJSON header", txt, tuple(_tokenize_bm25(f"{path.name} {txt}"))))
                elif suf == ".geojson":
                    if path.stat().st_size > 50 * 1024 * 1024:
                        txt = f"GeoJSON {path.name}: exceeds 50 MB BM25 summary cap ({path.stat().st_size} bytes)."
                    else:
                        geo = json.loads(path.read_text(encoding="utf-8", errors="replace"))
                        summary = analyze_geojson_features(geo)
                        prop_keys = sorted({k for f in (geo.get("features") or [])[:25] for k in (f.get("properties") or {})})
                        txt = (
                            f"GeoJSON {path.name}: features={summary['feature_count']} geometries={summary['geometry_counts']} "
                            f"crs={summary['metric_crs']} total_length_m={summary['total_length_m']} total_area_m2={summary['total_area_m2']} "
                            f"property_keys={prop_keys}"
                        )
                    chunks.append(IndexedChunk(sid, path.name, path, "GeoJSON summary", txt, tuple(_tokenize_bm25(f"{path.name} {txt}"))))
                else:
                    with path.open("rb") as fh:
                        raw = fh.read(32_768)
                    if b"\x00" in raw[:1024]:
                        continue
                    decoded = raw.decode("utf-8", errors="replace").strip()
                    if decoded:
                        chunks.append(IndexedChunk(sid, path.name, path, f"chars 0-{min(len(decoded), 2500)}", decoded[:2500], tuple(_tokenize_bm25(f"{path.name} {decoded[:4000]}"))))
            except Exception:
                continue
        return cls(chunks)
