from __future__ import annotations

import json
import sys

from PySide6.QtCore import QObject, QProcess, Signal

ACK_MESSAGES = {
    "set": (True, "Location set and held."),
    "clear": (True, "Real GPS restored."),
    "play": (True, "Route finished."),
    "startup": (True, "Connected to the iPhone."),
}


def _friendly(detail: str) -> str:
    lowered = detail.lower()
    if "developer mode" in lowered:
        return (
            "Developer Mode is off. Use the 'Enable Developer Mode' button and "
            "confirm on the iPhone."
        )
    if "paired" in lowered or "pairing" in lowered:
        return (
            "The iPhone is not paired. Unlock it and tap 'Trust' on the on-screen "
            "prompt."
        )
    if "tunnel" in lowered or "coredevice" in lowered or "usbmux" in lowered:
        return (
            "Could not establish the tunnel with the iPhone. Check the USB cable, "
            "unlock the phone and try again."
        )
    return detail


class LocationController(QObject):
    operationStarted = Signal(str)
    operationFinished = Signal(bool, str)
    playbackStopped = Signal()

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._workers: dict[str, QProcess] = {}
        self._buffers: dict[str, bytes] = {}

    def busy(self) -> bool:
        return bool(self._workers)

    def set_location(self, serial: str, lat: float, lon: float) -> None:
        self._send(
            serial,
            {"cmd": "set", "lat": f"{lat:.7f}", "lon": f"{lon:.7f}"},
            f"Setting location ({lat:.5f}, {lon:.5f})…",
        )

    def clear_location(self, serial: str) -> None:
        self._send(serial, {"cmd": "clear"}, "Restoring the real location…")

    def play_gpx(self, serial: str, gpx_path, jitter_ms: int = 500) -> None:
        self._send(
            serial,
            {"cmd": "play", "gpx": str(gpx_path), "jitter": jitter_ms},
            "Simulating route…",
        )

    def stop_everything(self, serial: str) -> None:
        self._send(serial, {"cmd": "clear"}, None)
        self.playbackStopped.emit()

    def shutdown(self) -> None:
        for serial in list(self._workers):
            self._write(serial, {"cmd": "quit"})

    def _write(self, serial: str, payload: dict) -> None:
        process = self._workers.get(serial)
        if process is None or process.state() == QProcess.NotRunning:
            return
        process.write((json.dumps(payload) + "\n").encode("utf-8"))

    def _ensure_worker(self, serial: str) -> QProcess:
        process = self._workers.get(serial)
        if process is not None and process.state() != QProcess.NotRunning:
            return process
        process = QProcess(self)
        process.setProcessChannelMode(QProcess.SeparateChannels)
        process.readyReadStandardOutput.connect(
            lambda serial=serial: self._on_stdout(serial)
        )
        process.finished.connect(
            lambda code, status, serial=serial: self._on_worker_exit(serial, code)
        )
        process.errorOccurred.connect(self._on_error)
        self._workers[serial] = process
        self._buffers[serial] = b""
        process.start(sys.executable, ["-m", "stealthmap.core.worker", serial])
        return process

    def _send(self, serial: str, payload: dict, description: str | None) -> None:
        process = self._ensure_worker(serial)
        self._write(serial, payload)
        if description:
            self.operationStarted.emit(description)

    def _on_stdout(self, serial: str) -> None:
        process = self._workers.get(serial)
        if process is None:
            return
        buffer: bytes = self._buffers.get(serial, b"") + bytes(
            process.readAllStandardOutput()
        )
        while b"\n" in buffer:
            line, buffer = buffer.split(b"\n", 1)
            text = line.decode("utf-8", errors="replace").strip()
            if not text:
                continue
            try:
                message = json.loads(text)
            except json.JSONDecodeError:
                continue
            command = str(message.get("cmd", ""))
            ok = bool(message.get("ok", False))
            if ok:
                default = (True, "Operation completed.")
                good, text_out = ACK_MESSAGES.get(command, default)
                self.operationFinished.emit(good, text_out)
            else:
                error = str(message.get("error", "Unknown error."))
                self.operationFinished.emit(False, _friendly(error))
        self._buffers[serial] = buffer

    def _on_worker_exit(self, serial: str, exit_code: int) -> None:
        process = self._workers.pop(serial, None)
        self._buffers.pop(serial, None)
        if process is None:
            return
        stderr = str(process.readAllStandardError(), "utf-8", errors="replace").strip()
        if exit_code != 0:
            detail = stderr.splitlines()[-1] if stderr else "The worker exited."
            self.operationFinished.emit(False, _friendly(detail))

    def _on_error(self, error: QProcess.ProcessError) -> None:
        if error == QProcess.Crashed:
            self.operationFinished.emit(False, "The connection with the iPhone was lost.")
