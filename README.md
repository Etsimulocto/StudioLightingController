# Studio Lighting Controller v0.2

Six APA106 RGB LEDs, ESP32-S3 GPIO7 RMT (10 MHz, 4/14 tick pulses, RGB), individual local 5V supplies, coax data/common ground. No level shifter in initial bench design; long-run signaling and 3.3V-to-5V logic compatibility must be tested. No mains outputs.

## Windows
```powershell
py -m pip install -r desktop/requirements.txt
py desktop/studio_lighting.py
```
For optional auto-launch run `py desktop/plug_watch.py` in a separate terminal, or configure it to run at Windows login. Watcher only probes native ESP32 USB 303a:1001 and checks SLC identity.

## Flash
```powershell
arduino-cli board list
arduino-cli compile --fqbn "esp32:esp32:esp32s3:CDCOnBoot=cdc" firmware/StudioTouchConsole
arduino-cli upload -p COM5 --fqbn "esp32:esp32:esp32s3:CDCOnBoot=cdc" firmware/StudioTouchConsole
```
Use actual COM port and board flash/PSRAM settings. Stop app/watcher before uploading. Only upload after successful compile. Normal upload replaces Happy Jarz application; does not erase all old NVS.

## Controls
Six independently named lights, RGB, brightness, schedules (24h local), countdown off timers, touch mapping, RGB and touch diagnostics. Apply changes then Save to ESP32. Names stored in PC JSON. Default six pads toggle six respective LEDs. Controller owns lighting even when PC disconnects while ESP32 remains powered. After full power loss, scheduled lights stay off until clock sync; no RTC or Wi-Fi clock yet. Manual override lasts until next schedule boundary. Equal start/end means disabled time window. Timers are volatile. Output indication is commanded state, not physical feedback.

See docs/ARCHITECTURE.md for wiring and commissioning. Build is not yet hardware validated.
