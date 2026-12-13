from __future__ import annotations

import os
import tempfile
from pathlib import Path
from typing import Callable

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Qt, QTimer, Signal, Slot
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from stealthmap.core.device import DeviceManager, DeviceError, DeviceInfo, usbmux_available
from stealthmap.core.geocode import Place, GeocodingError, search_places
from stealthmap.core.location import LocationController
from stealthmap.core.route import build_route, export_gpx
from stealthmap.gui.map_widget import MapWidget

_GPX_SESSION_PATH: str | None = None

DARK_STYLE = """
* { font-family: "Sora", "Segoe UI", sans-serif; font-size: 13px; color: #e0e2e8; }
QMainWindow { background: #101417; }
QWidget#centralRow { background: #101417; }

QWidget#header {
    background: #31353a;
    border-bottom: 1px solid #42474e;
}
QLabel#appTitle {
    font-size: 16px; font-weight: 700; color: #e0e2e8;
}
QLabel#deviceChip {
    font-size: 11px; border-radius: 12px; padding: 4px 12px;
    background: #272a2f; border: 1px solid #42474e; color: #8c9198;
}

QGroupBox {
    background: #1c2024;
    border: 1px solid #42474e;
    border-radius: 14px;
    margin-top: 16px;
    padding: 8px 8px 8px 8px;
    font-weight: 600;
}
QGroupBox::title {
    subcontrol-origin: margin; left: 16px; top: 2px;
    padding: 0 6px;
    font-size: 11px; letter-spacing: 1.5px;
    color: #a6c8ff;
}

QPushButton {
    background: #31353a; border: 1px solid #42474e; border-radius: 16px;
    padding: 9px 14px; color: #e0e2e8; font-weight: 600;
}
QPushButton:hover { background: #3b4046; border-color: #55606a; }
QPushButton:pressed { background: #272a2f; }
QPushButton:disabled { background: #1c2024; color: #565c64; }

QPushButton#refreshBtn, QPushButton#searchBtn {
    background: #004787; color: #d3e3ff; border: none;
}
QPushButton#refreshBtn:hover, QPushButton#searchBtn:hover { background: #0f5697; }
QPushButton#refreshBtn:pressed, QPushButton#searchBtn:pressed { background: #003c72; }

QPushButton#setBtn, QPushButton#routeBtn {
    background: transparent; border: 1px solid rgba(166,200,255,0.35); color: #d3e3ff;
}
QPushButton#setBtn:hover, QPushButton#routeBtn:hover { background: rgba(166,200,255,0.10); }

QPushButton#stopBtn {
    background: #93000a; color: #ffdad6; border: 1px solid rgba(255,180,171,0.35);
    font-weight: 700; padding: 10px 14px;
}
QPushButton#stopBtn:hover { background: #ab1a20; }

QLineEdit, QComboBox, QDoubleSpinBox {
    background: #31353a; border: 1px solid #42474e; border-radius: 15px;
    padding: 7px 14px; color: #e0e2e8; selection-background-color: #004787;
}
QLineEdit:focus, QComboBox:focus, QDoubleSpinBox:focus {
    border: 1px solid #a6c8ff;
}
QLineEdit::placeholder { color: #6a707a; }
QComboBox::drop-down { border: none; width: 24px; }
QComboBox::down-arrow {
    width: 0; height: 0; border-left: 4px solid transparent;
    border-right: 4px solid transparent; border-top: 5px solid #8c9198;
}
QComboBox QAbstractItemView {
    background: #31353a; color: #e0e2e8; border: 1px solid #42474e;
    selection-background-color: #004787; selection-color: #d3e3ff;
    outline: none;
}
QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {
    background: transparent; border-left: 1px solid #42474e; width: 18px;
}
QDoubleSpinBox::up-button:hover, QDoubleSpinBox::down-button:hover { background: #3b4046; }
QDoubleSpinBox::up-arrow {
    width: 0; height: 0; border-left: 4px solid transparent;
    border-right: 4px solid transparent; border-bottom: 5px solid #8c9198;
}
QDoubleSpinBox::down-arrow {
    width: 0; height: 0; border-left: 4px solid transparent;
    border-right: 4px solid transparent; border-top: 5px solid #8c9198;
}

QListWidget {
    background: #181c20; border: 1px solid #33383e; border-radius: 12px;
    padding: 4px;
}
QListWidget::item { border-radius: 8px; padding: 6px; }
QListWidget::item:hover { background: #272a2f; }
QListWidget::item:selected { background: #004787; color: #d3e3ff; }

QLabel#coordsLabel {
    font-size: 13px; color: #80d5b4;
    background: #181c20; border: 1px solid #33383e; border-radius: 10px;
    padding: 8px 10px;
}
QLabel#speedLabel { color: #c2c7ce; }

QStatusBar {
    background: #0b0f12; color: #8c9198;
    border-top: 1px solid #1c2024;
    font-size: 11px;
}

QScrollBar:vertical { background: transparent; width: 8px; margin: 2px; }
QScrollBar::handle:vertical { background: #42474e; border-radius: 4px; min-height: 30px; }
QScrollBar::handle:vertical:hover { background: #565c66; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar:horizontal { background: transparent; height: 8px; margin: 2px; }
QScrollBar::handle:horizontal { background: #42474e; border-radius: 4px; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; }

QMessageBox { background: #1c2024; }
QMessageBox QLabel { color: #e0e2e8; }
"""

COUNTRIES = {
    "Mexico": "mx",
    "United States": "us",
    "Spain": "es",
    "Argentina": "ar",
    "Colombia": "co",
    "Chile": "cl",
    "Peru": "pe",
    "Brazil": "br",
    "No filter": "",
}

MX_STATES = [
    "Aguascalientes", "Baja California", "Baja California Sur", "Campeche",
    "Chiapas", "Chihuahua", "Mexico City", "Coahuila", "Colima",
    "Durango", "State of Mexico", "Guanajuato", "Guerrero", "Hidalgo",
    "Jalisco", "Michoacan", "Morelos", "Nayarit", "Nuevo Leon", "Oaxaca",
    "Puebla", "Queretaro", "Quintana Roo", "San Luis Potosi", "Sinaloa",
    "Sonora", "Tabasco", "Tamaulipas", "Tlaxcala", "Veracruz", "Yucatan",
    "Zacatecas",
]


class TaskSignals(QObject):
    done = Signal(object)
    failed = Signal(str)


class FunctionTask(QRunnable):
    def __init__(self, work: Callable[[], object], signals: TaskSignals) -> None:
        super().__init__()
        self._work = work
        self._signals = signals

    def run(self) -> None:
        try:
            result = self._work()
            self._emit(self._signals.done, result)
        except (DeviceError, GeocodingError, ValueError) as exc:
            self._emit(self._signals.failed, str(exc))
        except Exception as exc:
            self._emit(self._signals.failed, f"Unexpected error: {exc}")

    @staticmethod
    def _emit(signal: Signal, value: object) -> None:
        try:
            signal.emit(value)
        except RuntimeError:
            pass


def _run_task(work: Callable[[], object], on_done: Callable[[object], None],
              on_fail: Callable[[str], None]) -> None:
    signals = TaskSignals()
    signals.done.connect(on_done)
    signals.failed.connect(on_fail)
    QThreadPool.globalInstance().start(FunctionTask(work, signals))


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("StealthMap")
        self.resize(1320, 820)
        self.setStyleSheet(DARK_STYLE)

        self._device_manager = DeviceManager()
        self._location_controller = LocationController(self)
        self._devices: list[DeviceInfo] = []
        self._picked: tuple[float, float] | None = None
        self._last_applied: tuple[float, float] | None = None

        central = QWidget(self)
        outer = QVBoxLayout(central)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        outer.addWidget(self._build_header())

        row = QWidget(central)
        row.setObjectName("centralRow")
        layout = QHBoxLayout(row)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(12)

        layout.addWidget(self._build_side_panel())

        self.map_widget = MapWidget(self)
        self.map_widget.bridge().locationPicked.connect(self._on_location_picked)
        layout.addWidget(self.map_widget, stretch=1)

        outer.addWidget(row, stretch=1)

        self.setCentralWidget(central)
        self.statusBar().showMessage(
            "No device connected. Press Refresh once your iPhone is plugged in."
        )

        self._location_controller.operationStarted.connect(
            lambda text: self.statusBar().showMessage(text)
        )
        self._location_controller.operationFinished.connect(self._on_operation_finished)

        self._refresh_devices()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        QTimer.singleShot(400, self.map_widget.invalidate_size)
        QTimer.singleShot(1200, self.map_widget.invalidate_size)

    def closeEvent(self, event) -> None:
        self._location_controller.shutdown()
        super().closeEvent(event)

    def _build_header(self) -> QWidget:
        header = QWidget(self)
        header.setObjectName("header")
        header.setFixedHeight(48)
        row = QHBoxLayout(header)
        row.setContentsMargins(16, 0, 16, 0)
        title = QLabel("StealthMap", header)
        title.setObjectName("appTitle")
        self.device_chip = QLabel("No device", header)
        self.device_chip.setObjectName("deviceChip")
        self.device_chip.setAlignment(Qt.AlignCenter)
        self.device_chip.setTextFormat(Qt.PlainText)
        row.addWidget(title)
        row.addStretch(stretch=1)
        row.addWidget(self.device_chip)
        return header

    def _update_chip(self, text: str, color: str) -> None:
        self.device_chip.setText(text)
        self.device_chip.setStyleSheet(
            f"QLabel#deviceChip {{ color: {color}; border: 1px solid {color}88; }}"
        )

    def _build_side_panel(self) -> QWidget:
        panel = QWidget(self)
        panel.setFixedWidth(360)
        column = QVBoxLayout(panel)
        column.setSpacing(10)

        device_group = QGroupBox("Device", panel)
        device_layout = QVBoxLayout(device_group)
        self.device_combo = QComboBox(device_group)
        refresh_button = QPushButton("⟳  Refresh", device_group)
        refresh_button.setObjectName("refreshBtn")
        refresh_button.clicked.connect(self._refresh_devices)
        device_layout.addWidget(self.device_combo)
        device_layout.addWidget(refresh_button)

        devmode_button = QPushButton("Enable Developer Mode", device_group)
        devmode_button.clicked.connect(self._enable_developer_mode)
        prepare_button = QPushButton("Prepare device (mount DDI)", device_group)
        prepare_button.clicked.connect(self._mount_ddi)
        device_layout.addWidget(devmode_button)
        device_layout.addWidget(prepare_button)

        search_group = QGroupBox("Search place", panel)
        search_layout = QVBoxLayout(search_group)
        search_row = QHBoxLayout()
        self.search_input = QLineEdit(search_group)
        self.search_input.setPlaceholderText("Address or place…")
        search_button = QPushButton("Search", search_group)
        search_button.setObjectName("searchBtn")
        search_button.clicked.connect(self._on_search_clicked)
        self.search_input.returnPressed.connect(self._on_search_clicked)
        search_row.addWidget(self.search_input, stretch=1)
        search_row.addWidget(search_button)

        filter_row = QHBoxLayout()
        self.country_combo = QComboBox(search_group)
        self.country_combo.addItems(list(COUNTRIES.keys()))
        self.country_combo.currentTextChanged.connect(self._on_country_changed)
        self.state_combo = QComboBox(search_group)
        self.state_combo.setEditable(True)
        self.state_combo.addItems(MX_STATES)
        self.state_combo.setCurrentIndex(-1)
        self.state_combo.lineEdit().setPlaceholderText("State (optional)")
        self.municipality_combo = QComboBox(search_group)
        self.municipality_combo.setEditable(True)
        self.municipality_combo.lineEdit().setPlaceholderText("Municipality (optional)")
        filter_row.addWidget(self.country_combo)
        filter_row.addWidget(self.state_combo, stretch=1)
        filter_row.addWidget(self.municipality_combo, stretch=1)

        self.results_list = QListWidget(search_group)
        self.results_list.itemClicked.connect(self._on_result_selected)
        search_layout.addLayout(search_row)
        search_layout.addLayout(filter_row)
        search_layout.addWidget(self.results_list)

        actions_group = QGroupBox("Actions", panel)
        actions_layout = QVBoxLayout(actions_group)
        self.coords_label = QLabel("Selected location: —", actions_group)
        self.coords_label.setObjectName("coordsLabel")
        self.coords_label.setWordWrap(True)
        set_button = QPushButton("◎  Set location here", actions_group)
        set_button.setObjectName("setBtn")
        set_button.clicked.connect(self._set_location)
        route_button = QPushButton("➤  Simulate route to here", actions_group)
        route_button.setObjectName("routeBtn")
        route_button.clicked.connect(self._simulate_route)
        stop_button = QPushButton("■  Stop simulation / restore", actions_group)
        stop_button.setObjectName("stopBtn")
        stop_button.clicked.connect(self._stop_simulation)
        speed_label = QLabel("Speed (km/h):", actions_group)
        speed_label.setObjectName("speedLabel")
        route_row = QHBoxLayout()
        route_row.addWidget(speed_label)
        self.speed_spin = QDoubleSpinBox(actions_group)
        self.speed_spin.setRange(1.0, 300.0)
        self.speed_spin.setValue(60.0)
        route_row.addWidget(self.speed_spin)
        actions_layout.addWidget(self.coords_label)
        actions_layout.addWidget(set_button)
        actions_layout.addWidget(route_button)
        actions_layout.addLayout(route_row)
        actions_layout.addWidget(stop_button)

        column.addWidget(device_group)
        column.addWidget(search_group, stretch=1)
        column.addWidget(actions_group)
        return panel

    def _selected_serial(self) -> str | None:
        index = self.device_combo.currentIndex()
        if 0 <= index < len(self._devices):
            return self._devices[index].serial
        return None

    def _refresh_devices(self) -> None:
        self.statusBar().showMessage("Looking for devices…")
        _run_task(
            self._device_manager.list_devices,
            self._on_devices_ready,
            self._on_task_failed,
        )

    def _on_devices_ready(self, devices: object) -> None:
        assert isinstance(devices, list)
        self._devices = devices
        self.device_combo.clear()
        for device in devices:
            label = f"{device.name} ({device.serial[:12]}…) iOS {device.ios_version}"
            self.device_combo.addItem(label)
        if devices:
            device = devices[self.device_combo.currentIndex()]
            self._update_chip(f"● {device.name} · iOS {device.ios_version}", "#4edea3")
            self.statusBar().showMessage(
                f"Connected: {device.name} · iOS {device.ios_version} · "
                f"{device.connection_type}"
            )
        elif usbmux_available():
            self._update_chip("● No iPhone connected", "#ffb95f")
            self.statusBar().showMessage(
                "No iPhone detected. Plug the USB cable, unlock the phone and press "
                "Refresh."
            )
        else:
            self._update_chip("● Missing Apple USB driver", "#ffb4ab")
            self.statusBar().showMessage(
                "Apple USB drivers are missing: install iTunes from the Microsoft "
                "Store, reboot the PC and try again."
            )

    def _on_country_changed(self, country: str) -> None:
        self.state_combo.clear()
        if country == "Mexico":
            self.state_combo.addItems(MX_STATES)
            self.state_combo.setCurrentIndex(-1)
        self.state_combo.lineEdit().setPlaceholderText("State (optional)")

    def _effective_query(self) -> tuple[str, str | None]:
        parts = [self.search_input.text().strip()]
        municipality = self.municipality_combo.currentText().strip()
        state = self.state_combo.currentText().strip()
        if municipality:
            parts.append(municipality)
        if state:
            parts.append(state)
        code = COUNTRIES.get(self.country_combo.currentText(), "")
        return ", ".join(part for part in parts if part), (code or None)

    def _on_search_clicked(self) -> None:
        query, code = self._effective_query()
        if not query.strip():
            self.statusBar().showMessage("Type what you want to search for.")
            return
        self.statusBar().showMessage("Searching places…")
        _run_task(
            lambda: search_places(query, country_codes=code),
            self._on_search_done,
            self._on_task_failed,
        )

    def _on_search_done(self, places: object) -> None:
        assert isinstance(places, list)
        self.results_list.clear()
        for place in places:
            item = QListWidgetItem(place.name)
            item.setData(Qt.UserRole, place)
            self.results_list.addItem(item)
        if places:
            self.statusBar().showMessage(f"{len(places)} result(s).")
        else:
            self.statusBar().showMessage("No results for that search.")

    def _on_result_selected(self, item: QListWidgetItem) -> None:
        place: Place = item.data(Qt.UserRole)
        self.map_widget.place_marker(place.lat, place.lon)
        self.map_widget.set_center(place.lat, place.lon)
        self._set_picked(place.lat, place.lon)

    def _on_location_picked(self, lat: float, lon: float) -> None:
        self._set_picked(lat, lon)

    def _set_picked(self, lat: float, lon: float) -> None:
        self._picked = (lat, lon)
        self.coords_label.setText(f"Selected location: {lat:.6f}, {lon:.6f}")

    def _set_location(self) -> None:
        serial = self._selected_serial()
        if serial is None or self._picked is None:
            self.statusBar().showMessage(
                "Pick a device and click on the map first."
            )
            return
        lat, lon = self._picked
        self._location_controller.set_location(serial, lat, lon)
        self._last_applied = self._picked

    def _stop_simulation(self) -> None:
        serial = self._selected_serial()
        if serial is None:
            self.statusBar().showMessage("Pick a device first.")
            return
        self._location_controller.stop_everything(serial)

    def _simulate_route(self) -> None:
        serial = self._selected_serial()
        if serial is None or self._picked is None:
            self.statusBar().showMessage(
                "Pick a device and click on the map first."
            )
            return
        if self._last_applied is None:
            self.statusBar().showMessage(
                "First set an origin with 'Set location here'."
            )
            return
        try:
            points = build_route(self._last_applied, self._picked, self.speed_spin.value())
            gpx_path = export_gpx(points, _temp_gpx_path())
        except ValueError as exc:
            _warn(self, str(exc))
            return
        self._location_controller.play_gpx(serial, gpx_path, jitter_ms=500)

    def _enable_developer_mode(self) -> None:
        serial = self._selected_serial()
        if serial is None:
            self.statusBar().showMessage("Pick a device first.")
            return
        self.statusBar().showMessage("Requesting Developer Mode activation…")
        _run_task(
            self._device_manager.enable_developer_mode,
            self._on_developer_mode_done,
            self._on_task_failed,
        )

    def _on_developer_mode_done(self, _result: object) -> None:
        _info(
            self,
            "Developer Mode",
            "Request sent.\n\nOn the iPhone go to Settings › Privacy & Security › "
            "Developer Mode, turn it on and reboot when asked.",
        )
        self.statusBar().showMessage("Confirm Developer Mode on the iPhone.")

    def _mount_ddi(self) -> None:
        serial = self._selected_serial()
        if serial is None:
            self.statusBar().showMessage("Pick a device first.")
            return
        self.statusBar().showMessage(
            "Mounting the developer image (first time may take several minutes "
            "while it downloads)…"
        )
        _run_task(
            self._device_manager.mount_developer_image,
            self._on_mount_done,
            self._on_task_failed,
        )

    def _on_mount_done(self, _result: object) -> None:
        _info(
            self,
            "StealthMap",
            "Developer disk image mounted. You can now set your location.",
        )
        self.statusBar().showMessage("Device ready.")

    def _on_operation_finished(self, ok: bool, message: str) -> None:
        if ok:
            self.statusBar().showMessage(message)
        else:
            self.statusBar().showMessage(f"Error: {message}")
            _error(self, message)

    def _on_task_failed(self, message: str) -> None:
        self.statusBar().showMessage(f"Error: {message}")
        _error(self, message)



def _plain(icon, title: str, text: str, parent: QWidget) -> None:
    box = QMessageBox(parent)
    box.setIcon(icon)
    box.setWindowTitle(title)
    box.setText(text)
    box.setTextFormat(Qt.PlainText)
    box.exec()


def _info(parent: QWidget, title: str, text: str) -> None:
    _plain(QMessageBox.Information, title, text, parent)


def _warn(parent: QWidget, text: str) -> None:
    _plain(QMessageBox.Warning, "StealthMap", text, parent)


def _error(parent: QWidget, text: str) -> None:
    _plain(QMessageBox.Critical, "StealthMap", text, parent)

def _temp_gpx_path() -> str:
    global _GPX_SESSION_PATH
    if _GPX_SESSION_PATH is None:
        directory = Path(tempfile.gettempdir()) / "stealthmap"
        directory.mkdir(exist_ok=True)
        handle, path = tempfile.mkstemp(prefix="route_", suffix=".gpx", dir=directory)
        os.close(handle)
        _GPX_SESSION_PATH = path
    return _GPX_SESSION_PATH
