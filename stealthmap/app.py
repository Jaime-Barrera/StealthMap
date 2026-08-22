import sys
from pathlib import Path

from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import QApplication

from stealthmap.core.cli import is_worker_invocation, run_worker

FONTS_DIR = Path(__file__).resolve().parent / "gui" / "assets" / "fonts"


def _load_fonts() -> None:
    try:
        for font_file in FONTS_DIR.glob("*.ttf"):
            QFontDatabase.addApplicationFont(str(font_file))
    except Exception:
        pass


def main() -> int:
    if is_worker_invocation():
        return run_worker()
    app = QApplication(sys.argv)
    _load_fonts()
    app.setApplicationName("StealthMap")
    app.setOrganizationName("StealthMap")
    from stealthmap.gui.main_window import MainWindow

    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
