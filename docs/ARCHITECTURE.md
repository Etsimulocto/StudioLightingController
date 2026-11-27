# Studio Lighting — Architecture and commissioning

This is a modular BloomCore project with diagnostics at each layer.

**Initial room:** 12 x 24 ft studio, Bellota door on north wall far left, main door center of west wall, desk centered east wall. Desired southwest exterior light.

**V0.1:** USB ESP32-S3 capacitive input controller, desktop light-zone simulator, diagnostics and editable GPIO-to-action map. No physical lamp wiring or Wi-Fi lamp nodes yet.

**Touch pins:** GPIO1,2,4,5,9,10. Reserve GPIO6/8 for optional I2C OLED and GPIO7 for optional APA106 indicator. At startup leave all pads untouched for approximately 1.5 seconds. Check live values with GET TOUCH; long wires and wet copper surfaces can cause false touches.

**Host protocol:** USB CDC 115200 baud, SLC|IDENTITY|fw=0.1.0|hw=ESP32-S3|touch=6. Commands: HELLO, PING, GET STATUS, GET TOUCH, RECALIBRATE. Touch events: SLC|TOUCH|gpio=N|event=press|raw=VALUE. Host refuses touch commands until matching identity arrives.

**Planned future modules:** each remote light is a separately powered receiver with authenticated Wi-Fi commands, acknowledgements, offline status, and defined power-on defaults. Sensors/automations must not bypass local manual controls. Keep physical output status distinct from UI desired state.

**Safety:** This ESP32 has a reported damaged battery charging circuit. With LiPo disconnected, inspect/measure shorts and supply rails before applying USB power; discard if it overheats. Phone chargers should be quality, appropriately rated supplies indoors or in outdoor-rated protected enclosures. Never feed GPIO from 120V or directly energize a relay coil from GPIO. For heated-floor or other mains loads, use certified thermostats and switching devices installed with appropriate electrical protection by a qualified electrician, not generic DIY relay modules. Keep manual override and overtemperature limits.

**Validation:** meter-test board power -> flash firmware -> verify SLC USB identity -> check each touch pad and calibration -> verify app maps presses to simulated zones -> disconnect/reconnect and check error handling -> design actual remote lighting receivers separately.
