# StealthMap — Windows setup script
# Creates a virtual environment and installs every dependency, including the
# workaround for the `lzfse` package (no prebuilt wheel on Windows).

$ErrorActionPreference = "Stop"

Write-Host "==> StealthMap setup" -ForegroundColor Cyan

# 1) Locate Python
$python = $null
foreach ($candidate in @(@("py", "-3.13"), @("py", "-3.12"), @("py", "-3.11"), @("py", "-3.10"))) {
    try {
        $null = & $candidate[0] $candidate[1] --version 2>$null
        if ($LASTEXITCODE -eq 0) { $python = @(& $candidate[0], $candidate[1]); break }
    } catch {}
}
if (-not $python) {
    foreach ($exe in @("python")) {
        try {
            $null = & $exe --version 2>$null
            if ($LASTEXITCODE -eq 0) { $python = @($exe); break }
        } catch {}
    }
}
if (-not $python) {
    Write-Error "Python 3.10-3.13 was not found. Install it from https://www.python.org/downloads/"
    exit 1
}
& $python[0] ($python | Select-Object -Skip 1) --version
& $python[0] ($python | Select-Object -Skip 1) -m venv .venv

$vp = ".venv\Scripts\python.exe"
if (-not (Test-Path $vp)) { Write-Error "Virtual environment creation failed."; exit 1 }

& $vp -m pip install --quiet --disable-pip-version-check --upgrade pip

Write-Host "==> Installing core packages without deps (lzfse workaround)"
& $vp -m pip install --quiet --disable-pip-version-check --no-deps pymobiledevice3 pyiosbackup pyimg4 ipsw_parser
if ($LASTEXITCODE -ne 0) { Write-Error "pip failed (--no-deps step)."; exit 1 }

Write-Host "==> Installing remaining dependencies"
$deps = @(
    "construct", "construct-typing>=0.8.0", "asn1>=2.7,<3", "coloredlogs",
    "IPython", "bpylist2>=4.0.1", "pygments", "hexdump", "daemonize",
    "gpxpy!=1.6.0,<1.7", "pykdebugparser>=1.2.7", "pyusb", "tqdm", "requests",
    "xonsh", "parameter_decorators", "packaging", "typing_extensions>=4.1",
    "pygnuutils>=0.0.7", "cryptography>=41", "pycrashreport>=2.0.0",
    "fastapi>=0.93", "uvicorn>=0.15", "wsproto", "Pillow", "questionary>=2",
    "ifaddr", "hyperframe", "srptools", "qh3<2,>=1.0.0",
    "developer_disk_image>=0.3.0", "opack2", "psutil", "pytun-pmd3>=3.0.3",
    "prompt_toolkit", "python-pcapng>=2.1.1", "plumbum", "typer",
    "typer-injector", "defusedxml", "pywin32; platform_system=='Windows'",
    "av>=14; platform_system!='Darwin'", "pmd-pytcp>=0.3.7",
    "asgiwebdav>=2.0.1", "backports.zstd", "remotezip2", "click>=8.1.7",
    "pycryptodome>=18", "pylzss==0.3.4"
)
& $vp -m pip install --quiet --disable-pip-version-check @deps
if ($LASTEXITCODE -ne 0) { Write-Error "pip failed (dependencies step)."; exit 1 }

Write-Host "==> Installing GUI + tests"
& $vp -m pip install --quiet --disable-pip-version-check "PySide6>=6.8,<7" pytest
if ($LASTEXITCODE -ne 0) { Write-Error "pip failed (GUI step)."; exit 1 }

Write-Host "==> Writing lzfse compatibility stub"
$site = & $vp -c "import site; print(site.getsitepackages()[0])"
Set-Content -Path (Join-Path $site "lzfse.py") -Encoding UTF8 -Value @'
class LzfseUnavailable(RuntimeError):
    pass


def compress(data):
    raise LzfseUnavailable("LZFSE compression is not available on this machine.")


def decompress(data):
    raise LzfseUnavailable("LZFSE compression is not available on this machine.")


def compress_raw(data):
    raise LzfseUnavailable("LZFSE is not available on this machine.")


def decompress_raw(data):
    raise LzfseUnavailable("LZFSE is not available on this machine.")
'@

Write-Host ""
Write-Host "Setup complete." -ForegroundColor Green
Write-Host "Run the app with:  .venv\Scripts\python main.py"
