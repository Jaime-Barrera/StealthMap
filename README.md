<h1 align="center">🗺️ StealthMap</h1>

<p align="center">
  <strong>Your iPhone's GPS, rewritten.</strong><br/>
  Teleport anywhere on Earth, walk fake routes at real speeds, and search any
  place by name — straight from your Windows PC, over a single USB cable,
  <em>with zero jailbreak</em>.
</p>

<p align="center">
  <a href="#license"><img alt="License" src="https://img.shields.io/badge/license-GPL--3.0--or--later-blue"></a>
  <a href="https://www.python.org/"><img alt="Python" src="https://img.shields.io/badge/python-3.10%7C3.11%7C3.12%7C3.13-informational"></a>
  <img alt="Platform" src="https://img.shields.io/badge/platform-Windows%2010%2F11-success">
  <img alt="Jailbreak" src="https://img.shields.io/badge/jailbreak-not%20required-brightgreen">
  <img alt="Admin" src="https://img.shields.io/badge/admin-rights%20not%20required-green">
</p>

---

## ⚠️ Read this first

Faking your GPS **breaks the Terms of Service of many apps and games**
(location-based games are famous for detecting it and banning accounts).
StealthMap is built for **development testing and privacy experiments** on a
device you own. What you do with it is entirely up to you.

## 📖 Table of contents

1. [What is StealthMap?](#what-is-stealthmap)
2. [How it works under the hood](#how-it-works-under-the-hood)
3. [Requirements](#requirements)
4. [Installation](#installation)
5. [One-time phone setup](#one-time-phone-setup)
6. [Daily usage](#daily-usage)
7. [Good-to-know behaviors](#good-to-know-behaviors)
8. [Troubleshooting](#troubleshooting)
9. [For developers](#for-developers)
10. [Roadmap](#roadmap)
11. [Contributing](#contributing)
12. [Security](#security)
13. [License & credits](#license--credits)

## What is StealthMap?

StealthMap is a desktop application that replaces the GPS position reported by
an iPhone with coordinates you choose on an interactive map. Think of it as the
open-source take on commercial tools like iAnyGo or iSpoofer — except it:

- needs **no jailbreak**,
- needs **no admin privileges** on Windows,
- needs **no paid Apple Developer account**, and
- keeps the fake location **alive indefinitely** while the app runs, thanks to
  a persistent connection instead of the fire-and-forget approach most free
  scripts use.

Everything happens over USB. The phone screen can be locked after the initial
setup; the simulation keeps running.

## How it works under the hood

iOS ships an official **location simulation service** (`LocationSimulation`
inside Apple's *DVT Instruments* daemon). It's the same mechanism Xcode uses
when you pick *"Simulate Location"* — Apple simply never exposed it outside
Xcode. StealthMap drives it directly:

```
┌─────────────────────────── Windows ───────────────────────────┐
│                                                               │
│  StealthMap GUI (PySide6 + Leaflet map)                       │
│        │  JSON commands over stdin/stdout                     │
│        ▼                                                      │
│  Persistent worker process                                    │
│    ├── UserspaceRsdTunnel                                     │
│    │     └─ CoreDeviceProxy service (lockdown over USB)       │
│    │     └─ pure-Python TCP/IP stack (PyTCP) — NO TUN driver, │
│    │        NO root, works even inside VMs                    │
│    ├── DvtProvider ──► com.apple.instruments.dtservicehub     │
│    └── LocationSimulation.set(lat, lon) ──────────────────────┼──►  📱 iPhone
│                                                               │      GPS = fake ✔
└───────────────────────────────────────────────────────────────┘
```

Key design decisions — and *why* they matter to you:

| Decision | Consequence |
|---|---|
| **Persistent worker process** | The simulation only lasts while a DVT connection is open. Tools that spawn a command, set the pin and exit see the location revert within seconds. StealthMap keeps the channel open for the whole session, so **the pin stays put**. |
| **Userspace tunnel** | Since iOS 17, developer services live behind Apple's CoreDevice/RSD stack that normally requires a kernel TUN interface and admin rights. `pymobiledevice3` implements the whole network stack in pure Python, so StealthMap runs unprivileged on any Windows box. |
| **Command protocol** | The GUI sends one JSON line per action (`set`, `play`, `clear`, `quit`) to the worker's stdin. Because the tunnel is already up, every teleport **after the first** applies almost instantly (~10 s only when the worker cold-starts). |
| **Route playback** | A route is interpolated between two points at your chosen speed, exported as a timed GPX file, and replayed with ±500 ms random timing noise so movement doesn't look machine-perfect. Starting any new command cancels the current playback instantly. |
| **Tile cache** | Map tiles are cached on disk (`%LOCALAPPDATA%\stealthmap\webdata`), so revisited areas render instantly and data usage drops. |

## Requirements

| | Details |
|---|---|
| 💻 OS | Windows 10 or 11 (64-bit) |
| 🐍 Python | 3.10, 3.11, 3.12 or 3.13 — [python.org](https://www.python.org/downloads/) |
| 🎵 iTunes | **From the Microsoft Store only** — it ships Apple's USB drivers. [Direct link](https://apps.microsoft.com/detail/9pb2mz1zmb1s) |
| 📱 iPhone | iOS 16+ (tested up to iOS 26.6). Any model. USB cable required. |
| 🌐 Internet | For map tiles and place search only — spoofing itself works offline |

> Wi-Fi-only connections are listed by the app but the simulation tunnel runs
> over **USB**: keep the cable plugged in.

## Installation

### Option A — automated (recommended)

```powershell
git clone https://github.com/Jaime-Barrera/StealthMap.git
cd StealthMap
powershell -ExecutionPolicy Bypass -File scripts\setup-windows.ps1
.venv\Scripts\python main.py
```

`scripts/setup-windows.ps1` creates the `.venv`, installs every dependency and
applies one workaround automatically. If it finishes with *"Setup complete."*
you're done — skip to [One-time phone setup](#one-time-phone-setup).

### Option B — manual, step by step

<details>
<summary><strong>Show manual steps</strong></summary>

```powershell
# 1. Create an isolated environment
py -3.13 -m venv .venv          # any Python 3.10–3.13 works

# 2. Upgrade pip
.venv\Scripts\python -m pip install -U pip

# 3. Install pymobiledevice3 and its three native-dependency packages
#    WITHOUT pip dependency resolution (this skips `lzfse`, which has no
#    prebuilt Windows wheel and would demand Visual Studio Build Tools)
.venv\Scripts\pip install --no-deps pymobiledevice3 pyiosbackup pyimg4 ipsw_parser

# 4. Install everything else pymobiledevice3 normally pulls in
.venv\Scripts\pip install construct construct-typing asn1 coloredlogs IPython "bpylist2>=4.0.1" pygments hexdump daemonize "gpxpy!=1.6.0,<1.7" "pykdebugparser>=1.2.7" pyusb tqdm requests xonsh parameter_decorators packaging "typing_extensions>=4.1" "pygnuutils>=0.0.7" "cryptography>=41" "pycrashreport>=2" "fastapi>=0.93" uvicorn wsproto Pillow "questionary>=2" ifaddr hyperframe srptools "qh3<2" "developer_disk_image>=0.3" opack2 psutil pytun-pmd3 prompt_toolkit python-pcapng plumbum typer typer-injector defusedxml pywin32 av pmd-pytcp asgiwebdav backports.zstd remotezip2 "asn1>=2.7,<3" click pycryptodome "pylzss==0.3.4"

# 5. GUI + tests
.venv\Scripts\pip install "PySide6>=6.8,<7" pytest

# 6. Drop-in stub so optional backup code imports cleanly.
#    StealthMap never compresses backups; the stub just satisfies imports.
$site = .venv\Scripts\python.exe -c "import site; print(site.getsitepackages()[0])"
Set-Content "$site\lzfse.py" 'def compress(d):`ndef decompress(d):`n    raise NotImplementedError("lzfse stub")`n'
```

</details>

## One-time phone setup

These steps happen **once** (steps 3–4 repeat after every iPhone reboot):

1. **Pair** — plug the iPhone into USB and tap **Trust** on its screen.
   In StealthMap press **⟳ Refresh**: your device should appear in the
   dropdown with its name and iOS version.

2. Nothing else… seriously, the rest is two buttons:

3. **Enable Developer Mode** — click the button. Then on the iPhone:
   *Settings › Privacy & Security › Developer Mode* → toggle ON → allow the
   reboot → confirm after restart.

   > If iOS refuses because a **passcode is set**, temporarily remove it
   > (*Settings › Face ID & Passcode › Turn Passcode Off*), activate Developer
   > Mode, then set the passcode back. This is an Apple restriction only during
   > activation.

4. **Prepare device (mount DDI)** — downloads Apple's Developer Disk Image
   (personalized for your device, cached under `%USERPROFILE%\.pymobiledevice3`)
   and mounts it. First time takes several minutes depending on your
   connection; after that it mounts in seconds. **Repeat after every phone
   reboot** — the mount doesn't survive restarts.

5. You'll see a green chip in the header: `● Your iPhone · iOS xx.x`. Ready!

## Daily usage

| UI element | What it does |
|---|---|
| 🗺️ **Click on the map** | Drops/moves the pin and stores the target coordinates |
| 🔎 **Search bar** | Searches places via OpenStreetMap/Nominatim. Results appear below; clicking one flies the map there |
| 🌎 **Country / State / Municipality** | Optional geo filters that make searches precise. Defaults tuned for Mexico; switch country to drop them |
| ◎ **Set location here** | Teleports the iPhone to the pinned coordinates. First call starts the worker (~10 s); subsequent calls apply in ~1 s |
| ➤ **Simulate route to here** | Walks the GPS from the **last fixed point** to the selected point, at the speed chosen in the spin-box (km/h), with ±500 ms timing jitter |
| ■ **Stop simulation / restore** | Cancels route playback and clears the simulated location immediately |
| ✕ **Closing the window** | Always restores the real GPS automatically before exiting |

Example flow: search *"Chapultepec Castle"* → click the result →
**Set location here** → verify in any maps app → then search *"Angel de la
Independencia"* → type `7` km/h in the speed box → **Simulate route to here**
→ watch Find My move your dot down Reforma avenue in real time. 🚶

## Good-to-know behaviors

- **Screen lock** — unlocking is only needed for pairing and for establishing
  the very first tunnel after connecting the cable. Once connected, teleports
  work fine with the phone locked and the screen off.
- **Find My latency** — Find My reports location periodically. After a
  teleport, give iCloud a moment (or force-refresh the iPad/iCloud web map);
  a stale dot there doesn't mean the spoof failed. Check with Apple Maps or
  Google Maps on the phone itself for instant confirmation.
- **Phone reboot** — wipes both Developer-Mounted DDI and the tunnel. Re-plug,
  press *Prepare device*, fix a location again. The app walks you through it
  with status messages.
- **Closing the app restores your real GPS** — intentional safety net.
- **One device at a time** — select which iPhone to control from the dropdown.

## Troubleshooting

<details open>
<summary><b>No device appears after pressing Refresh</b></summary>

99% of the time this is missing USB drivers:

1. Install **iTunes from the Microsoft Store** (the standalone installer from
   apple.com does NOT register the modern service properly).
2. Reboot the PC.
3. Open the **Apple Devices** app once with the phone connected — first launch
   registers Apple's USB service.
4. Verify the service port:
   ```powershell
   Test-NetConnection 127.0.0.1 -Port 27015   # want TcpTestSucceeded: True
   ```
</details>

<details>
<summary><b>"Developer Mode is off"</b></summary>

Follow [step 3](#one-time-phone-setup) exactly. The toggle only appears in
Settings after a developer tool requests it — StealthMap does that request for
you; close and reopen Settings if it hasn't shown up yet.
</details>

<details>
<summary><b>"Could not establish the tunnel"</b></summary>

Check the cable (data-capable, not charge-only), unlock the phone once, and try
again. Closing background heavy consumers of the phone (e.g. the *Apple
Devices* app syncing) also helps.
</details>

<details>
<summary><b>The fake location reverts after seconds</b></summary>

That means the simulation channel died mid-session (cable glitch, phone
reboot). Restart StealthMap — the whole point of its persistent worker is to
prevent exactly this.
</details>

<details>
<summary><b>Pip fails building <code>lzfse</code></b></summary>

Known Windows issue — no prebuilt wheel exists and source builds demand MSVC.
Use `scripts/setup-windows.ps1`, which installs around it (StealthMap doesn't
need LZFSE at all).
</details>

## For developers

```
stealthmap/
├── core/
│   ├── device.py     # usbmux listing, Developer Mode, DDI mounting (CLI wrappers)
│   ├── location.py   # Qt controller: spawns/reuses the worker, parses ACK lines
│   ├── worker.py     # THE persistent process: tunnel + LocationSimulation loop
│   ├── geocode.py    # Nominatim client with country filtering
│   ├── route.py      # haversine interpolation + GPX export
│   └── cli.py        # worker invocation helpers
├── gui/
│   ├── main_window.py  # all widgets, filters, background tasks
│   ├── map_widget.py   # QWebEngineView + QWebChannel bridge to Leaflet
│   └── assets/         # map.html, vendored Leaflet, Sora font
├── app.py              # QApplication bootstrap
└── __main__.py         # python -m stealthmap
```

**Worker protocol** (stdin → worker, one JSON per line · acks on stdout):

```
→ {"cmd": "set",   "lat": "19.4326", "lon": "-99.1332"}
→ {"cmd": "clear"}
→ {"cmd": "play",  "gpx": "C:/path/route.gpx", "jitter": 500}
→ {"cmd": "quit"}                     # clears simulation, closes tunnel
← {"ok": true,  "cmd": "set"}
← {"ok": false, "cmd": "set", "error": "..."}
```

Run the test suite (no device needed — core logic is fully unit-testable):

```powershell
.venv\Scripts\python -m pytest -q
```

## Roadmap

**There are no fixed plans — on purpose.**

StealthMap is intentionally community-steered: the features that get built next
are the ones users actually ask for. Want a favorites panel? GPX import? A
joystick walking mode? Multi-language UI?

👉 [Open a feature request](.github/ISSUE_TEMPLATE/feature_request.yml) or
👍 upvote existing ones — the most wanted ideas become the next milestones.

## Contributing

PRs, bug reports and wild ideas are all welcome — see
[CONTRIBUTING.md](CONTRIBUTING.md).

This is a hobby project maintained by **one person**, worked on when time
allows: don't expect same-day answers, but be sure every issue and pull request
gets read. Thank you for being here! 🙌

## Security

Please report vulnerabilities privately — see
[SECURITY.md](SECURITY.md). Do not open public issues for security matters.

## License & credits

Distributed under the **GPL-3.0-or-later** license — see [LICENSE](LICENSE).
(StealthMap links against GPL-licensed libraries, so the whole project shares
that license.)

Standing on the shoulders of giants:

- 🧠 [pymobiledevice3](https://github.com/doronz88/pymobiledevice3) by @doronz88 — the engine making all of this possible (GPL-3.0)
- 🍃 [Leaflet](https://leafletjs.com/) — BSD-2-Clause
- 🗺️ Map tiles © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors
- 🔤 [Sora font](https://fonts.google.com/specimen/Sora) — SIL OFL 1.1

> StealthMap is an independent project, not affiliated with or endorsed by
> Apple Inc. *iPhone* and *iOS* are trademarks of Apple Inc.
