from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtCore import QObject, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QResizeEvent
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtWebEngineCore import QWebEngineProfile, QWebEngineSettings, QWebEnginePage
from PySide6.QtWebEngineWidgets import QWebEngineView

ASSETS_DIR = Path(__file__).resolve().parent / "assets"
_PROFILE: QWebEngineProfile | None = None


def _web_profile() -> QWebEngineProfile:
    global _PROFILE
    if _PROFILE is None:
        storage = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "stealthmap" / "webdata"
        storage.mkdir(parents=True, exist_ok=True)
        profile = QWebEngineProfile("stealthmap", None)
        profile.setPersistentStoragePath(str(storage / "storage"))
        profile.setCachePath(str(storage / "cache"))
        profile.setHttpCacheMaximumSize(256 * 1024 * 1024)
        _PROFILE = profile
    return _PROFILE


class MapBridge(QObject):
    locationPicked = Signal(float, float)

    @Slot(float, float)
    def pickLocation(self, lat: float, lon: float) -> None:
        self.locationPicked.emit(lat, lon)


class MapWidget(QWebEngineView):
    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._bridge = MapBridge()
        self._ready = False
        page = QWebEnginePage(_web_profile(), self)
        self.setPage(page)
        page.loadFinished.connect(self._on_load_finished)
        self._channel = QWebChannel(self)
        self._channel.registerObject("bridge", self._bridge)
        page.setWebChannel(self._channel)
        settings: QWebEngineSettings = self.settings()
        settings.setAttribute(QWebEngineSettings.LocalContentCanAccessRemoteUrls, True)
        settings.setAttribute(QWebEngineSettings.LocalContentCanAccessFileUrls, True)
        settings.setAttribute(QWebEngineSettings.ShowScrollBars, False)
        self._resize_timer = QTimer(self)
        self._resize_timer.setSingleShot(True)
        self._resize_timer.timeout.connect(self.invalidate_size)
        self.load(QUrl.fromLocalFile(str(ASSETS_DIR / "map.html")))

    def _on_load_finished(self, ok: bool) -> None:
        self._ready = ok
        if ok:
            QTimer.singleShot(150, self.invalidate_size)

    def bridge(self) -> MapBridge:
        return self._bridge

    def set_center(self, lat: float, lon: float, zoom: int = 13) -> None:
        if self._ready:
            self.page().runJavaScript(f"window.mapApi.setCenter({lat!r}, {lon!r}, {zoom});")

    def place_marker(self, lat: float, lon: float) -> None:
        if self._ready:
            self.page().runJavaScript(f"window.mapApi.setMarker({lat!r}, {lon!r});")

    def clear_marker(self) -> None:
        if self._ready:
            self.page().runJavaScript("window.mapApi.clearMarker();")

    def invalidate_size(self) -> None:
        if self._ready:
            self.page().runJavaScript("if(window.mapApi)window.mapApi.invalidateSize();")

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        if hasattr(self, "_resize_timer"):
            self._resize_timer.start(180)
