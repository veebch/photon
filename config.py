# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Photon contributors
"""Build options of your Photon. Edit, then upload again.

An invalid value falls back to the default shown here and prints a message.
"""

# "auto", or one of "pico", "pico_w", "pico2", "pico2_w", "pico_lipo"
BOARD = "auto"

# I2C address of the BH1745: "auto", 0x38 or 0x39
SENSOR_ADDR = "auto"

# Lumisphere: "none", "fixed" or "removable".
# "fixed" removes the reflected modes. "removable" adds DOME: ON/OFF to the menu and
# starts with ON; the setting must always match what is on the meter.
DOME = "none"

# True if the knob counts the wrong way round
ENCODER_REVERSED = False

# Signal changes per click of the knob: 1, 2 or 4. If one click moves the value
# by two or four, or only every second click counts, change this.
ENCODER_STEPS_PER_DETENT = 4

# "vsys" reads the battery on VSYS, "none" hides the battery
BATTERY = "vsys"

# SPI clock of the OLED in Hz, 1000000 to 20000000
OLED_BAUD = 10000000

# Green counts at the most sensitive step below which a reading is shown as LOW,
# 1 to 999
LOW_GREEN_COUNTS = 50
