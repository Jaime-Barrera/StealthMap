from pathlib import Path

import pytest

from stealthmap.core.route import RoutePoint, build_route, export_gpx, haversine_m


def test_haversine_madrid_barcelona() -> None:
    distance = haversine_m(40.4168, -3.7038, 41.3874, 2.1686)
    assert 480_000 < distance < 530_000


def test_haversine_same_point_is_zero() -> None:
    assert haversine_m(10.0, 20.0, 10.0, 20.0) == 0.0


def test_build_route_endpoints_and_count() -> None:
    start = (40.4168, -3.7038)
    end = (41.3874, 2.1686)
    points = build_route(start, end, speed_kmh=80.0)
    assert points[0].lat == pytest.approx(start[0])
    assert points[0].lon == pytest.approx(start[1])
    assert points[-1].lat == pytest.approx(end[0])
    assert points[-1].lon == pytest.approx(end[1])


def test_build_route_timestamps_monotonic() -> None:
    points = build_route((0.0, 0.0), (0.5, 0.5), speed_kmh=100.0)
    times = [point.timestamp for point in points]
    assert times == sorted(times)
    assert all(isinstance(point, RoutePoint) for point in points)


def test_build_route_invalid_speed_raises() -> None:
    with pytest.raises(ValueError):
        build_route((0.0, 0.0), (1.0, 1.0), speed_kmh=0)


def test_export_gpx_writes_valid_file(tmp_path: Path) -> None:
    import xml.etree.ElementTree as ET

    points = build_route((40.0, -3.0), (41.0, -3.0), speed_kmh=60.0)
    path = export_gpx(points, tmp_path / "ruta.gpx")
    tree = ET.parse(path)
    namespace = {"g": "http://www.topografix.com/GPX/1/1"}
    trkpts = tree.findall(".//g:trkpt", namespace)
    assert len(trkpts) == len(points)
    first = trkpts[0]
    assert float(first.attrib["lat"]) == pytest.approx(points[0].lat, abs=1e-6)
    assert first.find("g:time", namespace) is not None


def test_export_gpx_empty_points_raises(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        export_gpx([], tmp_path / "vacio.gpx")
