"""Opt-in Windows USB watcher for the Solar Light Mini.

Only registered ESP32-S3 USB serial numbers are opened. ESP32-S3 boards
share USB VID/PID 303A:1001, including unrelated HAPPY JARZ devices.
Run `py desktop/plug_watch.py --enroll COMx` with the intended SLM plugged
in to verify its firmware identity and enroll its USB serial number.
"""
import json
import subprocess
import sys
import time
from pathlib import Path

import serial
from serial.tools import list_ports

USB_ID = (0x303A, 0x1001)
CONFIG = Path.home() / ".studio_lighting_controller_devices.json"


def load_allowlist():
    try:
        data = json.loads(CONFIG.read_text(encoding="utf-8"))
        serials = data.get("usb_serial_numbers", [])
        if isinstance(serials, list):
            return {s for s in serials if isinstance(s, str) and s.strip()}
    except (OSError, ValueError, AttributeError):
        pass
    return set()


def probe_slm(port):
    """Only call after explicit enrollment request or hardware allowlist match."""
    try:
        with serial.Serial(port, 115200, timeout=0.25, write_timeout=0.25) as link:
            until = time.monotonic() + 4
            while time.monotonic() < until:
                link.write(b"HELLO\n")
                line = link.readline().decode(errors="replace").strip()
                if line.startswith("SLM|IDENTITY|") and "|lights=1|solar=4" in line:
                    return True
    except (OSError, serial.SerialException):
        return False
    return False


def enroll(port_name):
    match = next((p for p in list_ports.comports() if p.device.upper() == port_name.upper()), None)
    if match is None:
        print(f"Port {port_name} not found.", file=sys.stderr)
        return 1
    if (match.vid, match.pid) != USB_ID or not match.serial_number:
        print("Not a uniquely identifiable native ESP32-S3 USB device; refusing enrollment.", file=sys.stderr)
        return 1
    if not probe_slm(match.device):
        print("SLM firmware identity not verified. Device not enrolled.", file=sys.stderr)
        return 1
    allowed = load_allowlist()
    allowed.add(match.serial_number)
    CONFIG.write_text(
        json.dumps({"usb_serial_numbers": sorted(allowed)}, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Verified Solar Light Mini enrolled: {match.serial_number}")
    print(f"Saved to {CONFIG}")
    return 0


def watch():
    # Prevent duplicate Windows watchers, including repeated installer runs.
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.CreateMutexW.argtypes = (ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR)
        kernel.CreateMutexW.restype = wintypes.HANDLE
        mutex = kernel.CreateMutexW(None, False, "Local\\BloomCoreSolarLightMiniWatcher")
        if not mutex or ctypes.get_last_error() == 183:
            return

    seen = set()
    child = None
    while True:
        allowed = load_allowlist()
        # Never open an unknown serial device merely because it shares VID/PID.
        ports = {
            p.device
            for p in list_ports.comports()
            if (p.vid, p.pid) == USB_ID
            and p.serial_number is not None
            and p.serial_number in allowed
        }
        seen.intersection_update(ports)
        if child is None or child.poll() is not None:
            for port in sorted(ports - seen):
                # Probe once per physical attachment, including failed probes.
                # Do not repeatedly reopen/reset a device every three seconds.
                seen.add(port)
                if probe_slm(port):
                    child = subprocess.Popen(
                        [sys.executable, str(Path(__file__).with_name("studio_lighting.py")), "--connect", port]
                    )
                    break
        time.sleep(3)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--enroll":
        sys.exit(enroll(sys.argv[2]))
    if len(sys.argv) != 1:
        print("Usage: plug_watch.py [--enroll COMx]", file=sys.stderr)
        sys.exit(2)
    watch()
