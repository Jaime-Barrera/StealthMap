from __future__ import annotations

import asyncio
import json
import random
import sys
from datetime import datetime, timezone

MAX_GAP_S = 30.0
MIN_STEP_S = 0.05


def _ack(payload: dict) -> None:
    sys.stdout.write(json.dumps(payload) + "\n")
    sys.stdout.flush()


def _friendly(exc: Exception) -> str:
    text = str(exc) or exc.__class__.__name__
    lowered = text.lower()
    if "developer mode" in lowered:
        return "Developer Mode is off on the iPhone."
    if "tunnel" in lowered or "coredevice" in lowered or "usbmux" in lowered:
        return "Could not establish the tunnel. Check the USB cable and unlock the phone."
    if "paired" in lowered or "pairing" in lowered:
        return "The iPhone is not paired. Tap 'Trust' on its screen."
    return text


def _load_gpx_points(path: str) -> list[tuple[float, float, datetime | None]]:
    import gpxpy

    with open(path, encoding="utf-8") as handle:
        gpx = gpxpy.parse(handle)
    points: list[tuple[float, float, datetime | None]] = []
    for track in gpx.tracks:
        for segment in track.segments:
            for point in segment.points:
                time = point.time
                if time is not None and time.tzinfo is None:
                    time = time.replace(tzinfo=timezone.utc)
                points.append((point.latitude, point.longitude, time))
    return points


async def _play_route(sim, gpx_path: str, jitter_ms: int) -> None:
    points = _load_gpx_points(gpx_path)
    if not points:
        raise ValueError("The GPX file has no points.")
    previous_time: datetime | None = None
    jitter_s = jitter_ms / 1000.0
    for lat, lon, time in points:
        delay = 0.0
        if previous_time is not None and time is not None:
            delay = (time - previous_time).total_seconds()
        delay = min(max(delay, 0.0), MAX_GAP_S)
        if jitter_s > 0:
            delay += random.uniform(-jitter_s, jitter_s)
        delay = max(delay, MIN_STEP_S)
        await asyncio.sleep(delay)
        await sim.set(lat, lon)
        previous_time = time if time is not None else previous_time


async def _command_loop(sim) -> None:
    loop = asyncio.get_running_loop()
    play_task: asyncio.Task | None = None
    while True:
        line = await loop.run_in_executor(None, sys.stdin.readline)
        if not line:
            break
        line = line.strip()
        if not line:
            continue
        try:
            message = json.loads(line)
        except json.JSONDecodeError:
            continue
        if play_task is not None and not play_task.done():
            play_task.cancel()
            try:
                await play_task
            except (asyncio.CancelledError, Exception):
                pass
            play_task = None
        command = message.get("cmd")
        try:
            if command == "quit":
                await sim.clear()
                _ack({"ok": True, "cmd": "clear"})
                break
            if command == "set":
                await sim.set(float(message["lat"]), float(message["lon"]))
                _ack({"ok": True, "cmd": "set"})
            elif command == "clear":
                await sim.clear()
                _ack({"ok": True, "cmd": "clear"})
            elif command == "play":
                play_task = asyncio.create_task(
                    _play_route(sim, str(message["gpx"]), int(message.get("jitter", 500)))
                )

                def _on_done(task: asyncio.Task) -> None:
                    if task.cancelled():
                        return
                    error = task.exception()
                    if error is None:
                        _ack({"ok": True, "cmd": "play"})
                    else:
                        _ack({"ok": False, "cmd": "play", "error": _friendly(error)})

                play_task.add_done_callback(_on_done)
            else:
                _ack({"ok": False, "cmd": str(command), "error": "Comando desconocido."})
        except Exception as exc:
            _ack({"ok": False, "cmd": str(command), "error": _friendly(exc)})


async def main() -> int:
    serial = sys.argv[1] if len(sys.argv) > 1 else None
    from pymobiledevice3.remote.userspace_tunnel import UserspaceRsdTunnel
    from pymobiledevice3.services.dvt.instruments.dvt_provider import DvtProvider
    from pymobiledevice3.services.dvt.instruments.location_simulation import (
        LocationSimulation,
    )

    tunnel = UserspaceRsdTunnel(serial=serial, autopair=True)
    rsd = await tunnel.aopen()
    try:
        async with DvtProvider(rsd) as dvt:
            async with LocationSimulation(dvt) as sim:
                await _command_loop(sim)
    finally:
        try:
            await tunnel.aclose()
        except Exception:
            pass
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(asyncio.run(main()))
    except KeyboardInterrupt:
        raise SystemExit(0)
    except Exception as exc:
        _ack({"ok": False, "cmd": "startup", "error": _friendly(exc)})
        raise SystemExit(1)
