# Studio Lighting Controller

Expandable BloomCore studio/shed lighting-control platform.

## V0.1 — USB control surface and PC simulator
- ESP32-S3 firmware: six capacitive touch pads (GPIO 1, 2, 4, 5, 9, 10).
- PC mini app: three separately toggled **simulated** outdoor zones.
- Editable GPIO action mapping, USB device identity check, diagnostics and event log.
- Configuration and independent architecture notes for future wireless lights, sensors, and safety-rated devices.

Current zones:
1. Bellota Door (north, far-left)
2. Main Door (west, center)
3. Southwest Corner

**No real lights are controlled in V0.1.** A single USB-connected ESP32 is the touch panel; distributed lights will need separately powered receiver hardware and a suitable network protocol.

## Run the PC app

Python 3.10+ with Tkinter installed:

```powershell
py -m pip install -r desktop/requirements.txt
py desktop/studio_lighting.py
```

App works without hardware in SIMULATION mode. With firmware flashed, select USB COM port and Connect, then test the touch pads. On Linux use `python3` instead of `py`.

## ESP32 firmware

```powershell
arduino-cli compile --fqbn "esp32:esp32:esp32s3:CDCOnBoot=cdc" firmware/StudioTouchConsole
arduino-cli upload --port COM5 --fqbn "esp32:esp32:esp32s3:CDCOnBoot=cdc" firmware/StudioTouchConsole
```

Replace COM5 with your board's actual COM port and adjust board options to match its flash/PSRAM hardware. A normal upload replaces the running Happy Jarz firmware but does not necessarily erase stored preferences; do not chip-erase without a separate reason. Existing Happy Jarz repositories remain unchanged.

## Design and safety

Read [architecture and commissioning](docs/ARCHITECTURE.md). The ESP32 has a reported damaged battery-charge circuit: do not attach a battery; meter-test for short circuits and unsafe heating before powering the USB controller. A USB charger is only a low-voltage supply, not an outdoor weatherproof enclosure. Any later heated-floor or 120V switching must use code-compliant, listed control hardware with independent protective controls and qualified installation.

## Project files
- `firmware/StudioTouchConsole/StudioTouchConsole.ino`
- `desktop/studio_lighting.py`
- `desktop/requirements.txt`
- `config/studio.json`
- `docs/ARCHITECTURE.md`
