#pragma once

// Copy to board_config.h, then define ALL fields from the chosen board schematic.
// CAM_D0 ... CAM_D7 are the parallel sensor data lines (vendor names may use Y2 ... Y9).
// CAM_XCLK, CAM_PCLK, CAM_VSYNC, CAM_HREF, CAM_SIOD, CAM_SIOC, CAM_PWDN, CAM_RESET.
// Use -1 only for documented unconnected PWDN or RESET.
// PAN_GPIO, TILT_GPIO: separate usable PWM outputs, independent of camera wiring.
// WIFI_SSID, WIFI_PASSWORD: local test network. Do not commit board_config.h.
// PAN_MIN_DEG, PAN_MAX_DEG, PAN_NEUTRAL_DEG; TILT_MIN_DEG, TILT_MAX_DEG, TILT_NEUTRAL_DEG.
// PAN_PULSE_MIN_US, PAN_PULSE_MAX_US; TILT_PULSE_MIN_US, TILT_PULSE_MAX_US:
// pulse width at logical 0 and 180 degrees, from servo specs and bench calibration.
