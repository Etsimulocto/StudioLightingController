# Studio Lighting Controller — Solar Light Mini v0.3

Standalone ESP32-S3 station, one APA106 and solar panel daylight sensor. Distributed wireless stations are a future extension; v0.2 six-light wired version remains in Git history.

## Windows
```powershell
git pull
py -m pip install -r desktop/requirements.txt
py desktop/studio_lighting.py
```
## Windows automatic USB launch
Run once from repository root:
```powershell
powershell -ExecutionPolicy Bypass -File .\desktop\install_autostart.ps1
```
Creates a per-user Startup shortcut and starts the hidden watcher immediately. No administrator required. **Safety fix:** Many unrelated ESP32-S3 boards (including HAPPY JARZ) share the same native USB VID/PID, so the watcher will **never open unregistered USB ports**. Before automatic launching works, enroll the Solar Light Mini **once** while it is connected and no other app owns its COM port:\n```powershell\npy desktop/plug_watch.py --enroll COM5\n```\nReplace COM5 with the actual Solar Light Mini port. Enrollment verifies the exact `SLM|IDENTITY` firmware response and stores the device USB serial number in `%USERPROFILE%\\.studio_lighting_controller_devices.json`. If enrollment fails, nothing is registered. Thereafter the watcher checks USB serial numbers **without opening unrelated devices**, probes an enrolled device at most once per plug-in, and launches one mini app at a time. Close and unplug/replug to relaunch. To remove the startup shortcut, run the same command with `-Remove`; stop the running watcher separately in Task Manager (pythonw.exe, command line containing plug_watch.py). Stop the app and watcher before flashing. Windows startup installation has not been tested on the target PC.

## Flash
```powershell
arduino-cli board list
arduino-cli compile --fqbn "esp32:esp32:esp32s3:CDCOnBoot=cdc" firmware/StudioTouchConsole
arduino-cli upload -p COM5 --fqbn "esp32:esp32:esp32s3:CDCOnBoot=cdc" firmware/StudioTouchConsole
```
Use actual port and verified flash/PSRAM board options. Upload only after successful compile. No full erase necessary; separate NVS namespace solar03.

## Wiring and operation
GPIO7 -> 220 ohm -> APA106 DIN. GPIO4 ADC: solar+ -> 120k -> junction -> 75k -> GND; 100nF from junction to GND. Solar negative to GND. Verify maximum panel open circuit voltage and divider output before attaching GPIO. See docs/ARCHITECTURE.md.
Default OFF, warm white RGB 255,220,155, brightness 100%, dusk 0.5V, dawn 1.0V, delay 5s. Thresholds are estimated panel volts, not GPIO volts. Apply then save; AUTO runs without PC or clock. No Wi-Fi, schedules or touch input in this first solar prototype. Not yet compiled or physically tested.
