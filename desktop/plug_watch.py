"""Opt-in USB watcher. Run at Windows login after testing the controller.
Only probes Espressif native USB VID/PID; verifies exact SLM identity.
One mini app at a time. Closing the mini suppresses relaunch until unplug.
"""
import subprocess, sys, time
from pathlib import Path
import serial
from serial.tools import list_ports
# Prevent duplicate Windows watchers (including repeated installer runs).
if sys.platform == "win32":
    import ctypes
    from ctypes import wintypes
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateMutexW.argtypes = (ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR)
    kernel.CreateMutexW.restype = wintypes.HANDLE
    mutex = kernel.CreateMutexW(None, False, "Local\\BloomCoreSolarLightMiniWatcher")
    if not mutex or ctypes.get_last_error() == 183:
        sys.exit(0)
seen=set()
child=None
while True:
    ports={p.device for p in list_ports.comports() if (p.vid,p.pid)==(0x303a,0x1001)}
    seen.intersection_update(ports)
    if child is None or child.poll() is not None:
        for port in sorted(ports-seen):
            try:
                with serial.Serial(port,115200,timeout=.25,write_timeout=.25) as link:
                    valid=False
                    until=time.monotonic()+4
                    while time.monotonic()<until:
                        link.write(b"HELLO\n")
                        line=link.readline().decode(errors="replace").strip()
                        if line.startswith("SLM|IDENTITY|") and "|lights=1|solar=4" in line:
                            valid=True;break
                if valid:
                    seen.add(port)
                    child=subprocess.Popen([sys.executable,str(Path(__file__).with_name("studio_lighting.py")),"--connect",port])
                    break
            except (OSError,serial.SerialException):pass
    time.sleep(3)
