from __future__ import annotations

import asyncio
import subprocess
import sys
from dataclasses import dataclass

CREATE_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0


class DeviceError(Exception):
    pass


@dataclass(frozen=True)
class DeviceInfo:
    serial: str
    name: str
    ios_version: str
    connection_type: str


def _friendly_error(detail: str) -> str:
    lowered = detail.lower()
    if "usbmuxd" in lowered or "usbmux" in lowered:
        return (
            "Apple's USB service was not detected. Install iTunes from the "
            "Microsoft Store, plug the iPhone via cable and unlock it."
        )
    if "developer mode" in lowered or "developermode" in lowered:
        return (
            "Developer Mode is off on the iPhone. Use the 'Enable Developer Mode' "
            "button and confirm under Settings › Privacy & Security › Developer Mode."
        )
    if "not paired" in lowered or "pairing" in lowered or "password" in lowered:
        return (
            "The iPhone is not paired with this computer. Unlock it and tap "
            "'Trust' when the prompt appears."
        )
    if "mounted" in lowered or "ddi" in lowered or "disk image" in lowered:
        return (
            "The developer disk image (DDI) is missing. Press 'Prepare device' "
            "and wait for it to finish."
        )
    if "no device" in lowered or "no connected" in lowered:
        return (
            "No iPhone detected. Plug the USB cable, unlock the phone and try again."
        )
    return detail


def _run_cli(args: list[str], timeout_s: float = 1800.0) -> str:
    from stealthmap.core.cli import cli_command

    command = cli_command(args)
    try:
        completed = subprocess.run(
            command,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_s,
            creationflags=CREATE_NO_WINDOW,
            check=False,
        )
    except FileNotFoundError as exc:
        raise DeviceError("Python interpreter was not found.") from exc
    except subprocess.TimeoutExpired as exc:
        raise DeviceError(
            "The command timed out. Make sure the iPhone is unlocked and plugged "
            "in via cable."
        ) from exc
    if completed.returncode != 0:
        detail = (completed.stderr or completed.stdout or "").strip()
        if detail:
            raise DeviceError(_friendly_error(detail.splitlines()[-1].strip()))
        raise DeviceError("Unknown error while talking to the device.")
    return completed.stdout


async def _collect_device_infos() -> list[DeviceInfo]:
    from pymobiledevice3.exceptions import (
        ConnectionFailedToUsbmuxdError,
        NotPairedError,
        PairingDialogResponsePendingError,
        PasswordRequiredError,
    )
    from pymobiledevice3.lockdown import create_using_usbmux
    from pymobiledevice3.usbmux import list_devices as usbmux_list_devices

    try:
        mux_devices = await usbmux_list_devices()
    except ConnectionFailedToUsbmuxdError:
        return []
    devices: list[DeviceInfo] = []
    for mux_device in mux_devices:
        serial = getattr(mux_device, "serial", "")
        if not serial:
            continue
        connection = str(getattr(mux_device, "connection_type", "USB") or "USB")
        try:
            lockdown = await create_using_usbmux(serial=serial, autopair=True)
        except PairingDialogResponsePendingError:
            devices.append(
                DeviceInfo(
                    serial=serial,
                    name="iPhone (tap Trust on its screen)",
                    ios_version="?",
                    connection_type=connection,
                )
            )
            continue
        except (NotPairedError, PasswordRequiredError):
            devices.append(
                DeviceInfo(
                    serial=serial,
                    name="iPhone (unlock it and reconnect)",
                    ios_version="?",
                    connection_type=connection,
                )
            )
            continue
        except Exception:
            devices.append(
                DeviceInfo(
                    serial=serial,
                    name="iPhone (not paired)",
                    ios_version="?",
                    connection_type=connection,
                )
            )
            continue
        try:
            values = lockdown.all_values
            name = str(
                values.get("DeviceName", "iPhone") if isinstance(values, dict) else "iPhone"
            )
            version = str(
                values.get("ProductVersion", "?") if isinstance(values, dict) else "?"
            )
        finally:
            close = getattr(lockdown, "close", None)
            if close is not None:
                result = close()
                if asyncio.iscoroutine(result):
                    await result
        devices.append(
            DeviceInfo(
                serial=serial,
                name=name,
                ios_version=version,
                connection_type=connection,
            )
        )
    return devices


def usbmux_available(timeout_s: float = 1.5) -> bool:
    import socket

    try:
        with socket.create_connection(("127.0.0.1", 27015), timeout=timeout_s):
            return True
    except OSError:
        return False


class DeviceManager:
    def list_devices(self) -> list[DeviceInfo]:
        try:
            return asyncio.run(_collect_device_infos())
        except DeviceError:
            raise
        except Exception as exc:
            message = str(exc) or exc.__class__.__name__
            raise DeviceError(_friendly_error(message)) from exc

    def enable_developer_mode(self) -> str:
        return _run_cli(["amfi", "enable-developer-mode"], timeout_s=300.0)

    def mount_developer_image(self) -> str:
        return _run_cli(["mounter", "auto-mount"], timeout_s=1800.0)
