# SPDX-License-Identifier: Apache-2.0
"""Pure-Python + pyproj (MIT) geospatial helpers with zero LGPL native libraries."""
from __future__ import annotations

import math
from typing import Any

from pyproj import Transformer

_EARTH_RADIUS_M = 6_371_008.8


def haversine_m(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    return 2.0 * _EARTH_RADIUS_M * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))


def transform_point(x: float, y: float, src_epsg: str, dst_epsg: str = "EPSG:4326") -> tuple[float, float]:
    transformer = Transformer.from_crs(src_epsg, dst_epsg, always_xy=True)
    tx, ty = transformer.transform(x, y)
    return float(tx), float(ty)


def point_in_ring(lon: float, lat: float, ring: list[list[float]]) -> bool:
    inside = False
    n = len(ring)
    if n < 3:
        return False
    j = n - 1
    for i in range(n):
        xi, yi = ring[i][0], ring[i][1]
        xj, yj = ring[j][0], ring[j][1]
        intersects = ((yi > lat) != (yj > lat)) and (
            lon < (xj - xi) * (lat - yi) / ((yj - yi) + 1e-15) + xi
        )
        if intersects:
            inside = not inside
        j = i
    return inside


def point_in_polygon(lon: float, lat: float, coordinates: list[list[list[float]]]) -> bool:
    if not coordinates or not point_in_ring(lon, lat, coordinates[0]):
        return False
    return all(not point_in_ring(lon, lat, hole) for hole in coordinates[1:])


def polygon_area_m2(coordinates: list[list[list[float]]], utm_epsg: str = "EPSG:32634") -> float:
    """Compute polygon area in square meters using MIT-licensed PROJ projection + Shoelace."""
    if not coordinates or len(coordinates[0]) < 3:
        return 0.0
    transformer = Transformer.from_crs("EPSG:4326", utm_epsg, always_xy=True)

    def _ring_area(ring: list[list[float]]) -> float:
        pts = [transformer.transform(p[0], p[1]) for p in ring]
        area = 0.0
        for i in range(len(pts)):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % len(pts)]
            area += x1 * y2 - x2 * y1
        return abs(area) * 0.5

    outer = _ring_area(coordinates[0])
    holes = sum(_ring_area(hole) for hole in coordinates[1:])
    return max(0.0, outer - holes)


def geometry_centroid(geometry: dict[str, Any]) -> tuple[float, float]:
    gtype = geometry.get("type")
    coords = geometry.get("coordinates")
    if gtype == "Point":
        return float(coords[0]), float(coords[1])
    if gtype == "Polygon" and coords and coords[0]:
        ring = coords[0][:-1] if len(coords[0]) > 1 and coords[0][0] == coords[0][-1] else coords[0]
        return (
            sum(p[0] for p in ring) / len(ring),
            sum(p[1] for p in ring) / len(ring),
        )
    if gtype == "MultiPolygon" and coords and coords[0] and coords[0][0]:
        ring = coords[0][0]
        return (
            sum(p[0] for p in ring) / len(ring),
            sum(p[1] for p in ring) / len(ring),
        )
    if gtype == "LineString" and coords:
        return (
            sum(p[0] for p in coords) / len(coords),
            sum(p[1] for p in coords) / len(coords),
        )
    raise ValueError(f"Unsupported GeoJSON geometry type: {gtype}")
