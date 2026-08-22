# Contributing to StealthMap

Thanks for your interest in improving StealthMap! 🎉

## Development setup

```powershell
git clone https://github.com/Jaime-Barrera/StealthMap.git
cd StealthMap
powershell -ExecutionPolicy Bypass -File scripts\setup-windows.ps1
.venv\Scripts\python -m pytest -q
.venv\Scripts\python main.py
```

The setup script installs all dependencies into `.venv` (including the Windows
workaround for `lzfse`).

## Project layout

```
stealthmap/
├── core/
│   ├── device.py     # USB device detection, Developer Mode, DDI mounting
│   ├── location.py   # Qt controller for the persistent simulation worker
│   ├── worker.py     # Long-lived process that holds the tunnel + simulation
│   ├── geocode.py    # Nominatim place search
│   ├── route.py      # Route interpolation + GPX export
│   └── cli.py        # Frozen-mode / worker invocation helpers
├── gui/
│   ├── main_window.py
│   ├── map_widget.py # Leaflet map inside QWebEngineView
│   └── assets/       # map.html, Leaflet, fonts
└── app.py            # Entry point
```

## Ground rules

- **Never break existing functionality.** If you touch the simulation flow,
  test it end-to-end with a real device before opening a PR.
- Keep the UI strings in English.
- Add or update tests for anything in `stealthmap/core/` (pure logic is fully
  testable without a device).
- Run `python -m pytest -q` before pushing — CI runs the same suite on Windows.

## Submitting changes

1. Fork the repo and create a branch: `git checkout -b feat/my-feature`
2. Commit with a clear message (`feat:`, `fix:`, `docs:`, `refactor:`…)
3. Open a Pull Request describing **what** and **why**.
4. Link any related issue (`Closes #123`).

## Reporting bugs

Use the [bug report template](.github/ISSUE_TEMPLATE/bug_report.yml) and always
include:

- Windows version and Python version
- iPhone model + iOS version
- The exact status-bar message or traceback

Thanks for helping make StealthMap better!
