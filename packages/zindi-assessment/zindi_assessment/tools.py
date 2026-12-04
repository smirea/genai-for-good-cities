# SPDX-License-Identifier: Apache-2.0
"""Non-generative analytical tools for Zindi (PDF, tables, GeoJSON, CityJSON 3D BAG, units).

Strictly excludes generative models (no SmolDocling, no TrOCR, no TableFormer) to obey
Zindi's one-generative-model rule.
"""
from __future__ import annotations

import ast
import csv
import json
import math
import operator
from pathlib import Path
from typing import Any

import openpyxl
import pdfplumber
from pyproj import Transformer

GCAL_TO_MWH = 1.163
M2_PER_HECTARE = 10_000.0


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
    """Compute deterministic transit headway (minutes) with exact row citations."""
    t_start = parse_hhmm_to_minutes(start_hhmm)
    t_end = parse_hhmm_to_minutes(end_hhmm)
    matched: list[tuple[int, int]] = []
    with csv_path.open("r", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        for row_num, row in enumerate(reader, start=2):
            if row.get("route_id") != route_id or row.get("stop_id") != stop_id:
                continue
            if service_filter and row.get("service_id") != service_filter:
                continue
            dep = parse_hhmm_to_minutes(row["departure_time"])
            in_win = (t_start <= dep <= t_end) if inclusive_end else (t_start <= dep < t_end)
            if in_win:
                matched.append((dep, row_num))

    matched.sort(key=lambda pair: pair[0])
    if len(matched) < 2:
        return {
            "count": len(matched),
            "mean_headway_min": None,
            "rows": [r for _, r in matched],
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
                    # Read growing window until raw_decode succeeds (handles objects of arbitrary size).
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

        # Stream vertex triplets `[x, y, z]` sequentially and stop immediately once max_idx is reached.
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
                    # Check if outer array ended before another vertex.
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


def inspect_cityjson_building(cityjson_path: Path, object_id: str) -> dict[str, Any]:
    """Stream-inspect a CityJSON or CityJSONSeq (.jsonl) building without loading the entire file into memory.

    Reads `transform` (scale/translate), `metadata.referenceSystem`, the target `CityObject` (and children),
    and ONLY its referenced vertices to compute footprint area in its metric CRS and height.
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
    footprint_area_m2: float | None = None
    for geom in geoms:
        boundaries = geom.get("boundaries", [])
        gtype = geom.get("type")
        surfaces: list[list[list[int]]] = []
        if gtype == "Solid":
            for shell in boundaries:
                surfaces.extend(shell)
        elif gtype in {"MultiSurface", "CompositeSurface"}:
            surfaces.extend(boundaries)

        for surface in surfaces:
            if not surface or not surface[0]:
                continue
            pts3d = [_decode_vertex(i) for i in surface[0]]
            all_z.extend(p[2] for p in pts3d)
            z_span = max(p[2] for p in pts3d) - min(p[2] for p in pts3d)
            if z_span < 0.05:
                area = _ring_area_2d([(p[0], p[1]) for p in pts3d])
                if footprint_area_m2 is None or area > footprint_area_m2:
                    footprint_area_m2 = area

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
        "attributes": attrs,
        "evidence": f"{cityjson_path.name}#CityObjects.{object_id}",
    }


def extract_pdf_tables_and_text(pdf_path: Path) -> list[dict[str, Any]]:
    pages: list[dict[str, Any]] = []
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
            pages.append(
                {
                    "page": idx,
                    "text": (page.extract_text() or "").strip(),
                    "tables": tables,
                }
            )
    return pages


def read_xlsx_table(xlsx_path: Path, sheet_name: str | None = None) -> dict[str, Any]:
    wb = openpyxl.load_workbook(xlsx_path, data_only=True, read_only=True)
    target = sheet_name or wb.sheetnames[0]
    ws = wb[target]
    rows = [list(r) for r in ws.iter_rows(values_only=True)]
    wb.close()
    return {"sheet": target, "rows": rows}
