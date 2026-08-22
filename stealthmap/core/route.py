from __future__ import annotations

import math
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

EARTH_RADIUS_M = 6_371_000.0
MAX_ROUTE_POINTS = 500_000


@dataclass(frozen=True)
class RoutePoint:
    lat: float
    lon: float
    timestamp: datetime


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlmb = math.radians(lon2 - lon1)
    a = (
        math.sin(dphi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(dlmb / 2) ** 2
    )
    return 2 * EARTH_RADIUS_M * math.asin(math.sqrt(a))


def build_route(
    start: tuple[float, float],
    end: tuple[float, float],
    speed_kmh: float,
    interval_s: float = 1.0,
) -> list[RoutePoint]:
    if speed_kmh <= 0:
        raise ValueError("Speed must be greater than zero.")
    if interval_s <= 0:
        raise ValueError("The interval must be greater than zero.")
    total_m = haversine_m(start[0], start[1], end[0], end[1])
    step_m = speed_kmh / 3.6 * interval_s
    segments = max(int(total_m / step_m), 1)
    if segments + 1 > MAX_ROUTE_POINTS:
        raise ValueError(
            "The route is too long for the given speed. Increase the speed or "
            "choose closer points."
        )
    base = datetime.now(timezone.utc).replace(microsecond=0)
    points: list[RoutePoint] = [RoutePoint(start[0], start[1], base)]
    for index in range(1, segments):
        fraction = index / segments
        lat = start[0] + (end[0] - start[0]) * fraction
        lon = start[1] + (end[1] - start[1]) * fraction
        points.append(
            RoutePoint(lat, lon, base + timedelta(seconds=index * interval_s))
        )
    points.append(
        RoutePoint(end[0], end[1], base + timedelta(seconds=segments * interval_s))
    )
    return points


def export_gpx(points: list[RoutePoint], path: str | Path) -> Path:
    if not points:
        raise ValueError("The route has no points.")
    root = ET.Element(
        "gpx",
        {
            "version": "1.1",
            "creator": "StealthMap",
            "xmlns": "http://www.topografix.com/GPX/1/1",
        },
    )
    track = ET.SubElement(root, "trk")
    ET.SubElement(track, "name").text = "StealthMap Route"
    segment = ET.SubElement(track, "trkseg")
    for point in points:
        trkpt = ET.SubElement(
            segment,
            "trkpt",
            {"lat": f"{point.lat:.7f}", "lon": f"{point.lon:.7f}"},
        )
        ET.SubElement(trkpt, "time").text = point.timestamp.strftime(
            "%Y-%m-%dT%H:%M:%SZ"
        )
    tree = ET.ElementTree(root)
    ET.indent(tree, space="  ")
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    tree.write(target, encoding="utf-8", xml_declaration=True)
    return target
