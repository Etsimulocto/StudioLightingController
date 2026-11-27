"""Opt-in USB watcher. Run at Windows login after testing the controller.
Only probes Espressif native USB VID/PID; verifies exact SLM identity.
One mini app at a time. Closing the mini suppresses relaunch until unplug.
"""
import subprocess, sys, time
from pathlib import Path
import serial
from serial.tools import list_ports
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
