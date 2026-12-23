# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Photon contributors
"""Photon light meter: connects the hardware to the logic in photon/.

Based on Photon, copyright (C) 2023 Veeb Projects https://veeb.ch
Fonts and display classes by Peter Hinch (MIT licence).

This program is free software: you can redistribute it and/or modify it under the
terms of the GNU General Public License as published by the Free Software
Foundation, either version 3 of the License, or (at your option) any later version.
It comes without any warranty. See <https://www.gnu.org/licenses/>.
"""

import gc
import sys
import time

import micropython

micropython.alloc_emergency_exception_buf(100)

from photon import board
from photon.options import Options

try:
    import config
except Exception as e:  # a typing error in config.py must not stop the meter
    print("config.py:", e)
    config = None
options = Options(config)

# The display comes before the other modules: its buffer needs 32 KB in one piece.
# The logic follows while the heap is still in one piece, because compiling needs it.
ssd = board.display(options.OLED_BAUD)
gc.collect()

screens = None
BATTERY_EVERY = 10000


def run():
    address = None if options.SENSOR_ADDR == "auto" else options.SENSOR_ADDR
    meter = Meter(BH1745(board.sensor_bus(), address), options.LOW_GREEN_COUNTS)
    battery = board.Battery(options.BATTERY, options.BOARD)
    pins = board.button_pins()
    controls = Controls(board.start_encoder(
        lambda state: Encoder(options.ENCODER_STEPS_PER_DETENT, options.ENCODER_REVERSED, state)))

    now = 0
    ticks = time.ticks_ms()
    app = App(options, Store(), meter, now)
    app.battery(battery.volts())
    battery_at = now
    drawn = None
    lit = True

    while True:
        t = time.ticks_ms()
        now += time.ticks_diff(t, ticks)  # never wraps, unlike ticks_ms()
        ticks = t

        controls.poll(app, now, tuple(p.value() for p in pins))
        app.tick(now)
        if now - battery_at >= BATTERY_EVERY:
            battery_at = now
            app.battery(battery.volts())

        if app.asleep:
            if lit:
                board.screen(ssd, False)
                lit = False
            time.sleep_ms(40)
            continue
        if app.dirty:
            app.dirty = False
            view = app.view()
            if view != drawn:
                screens.draw(view)
                drawn = view
                gc.collect()
        if not lit:
            board.screen(ssd, True)
            lit = True
        time.sleep_ms(5)


def stopped():
    """Say so on the display instead of keeping an old picture."""
    global screens
    gc.collect()
    if screens is None:
        from photon.screens import Screens
        screens = Screens(ssd)
    board.screen(ssd, True)
    screens.failure()


try:
    from photon.state import App

    gc.collect()

    from photon.screens import Screens

    screens = Screens(ssd)
    screens.splash()
    gc.collect()

    from photon.bh1745 import BH1745
    from photon.inputs import Controls, Encoder
    from photon.meter import Meter
    from photon.settings import Store

    gc.collect()
    run()
except Exception as e:
    sys.print_exception(e)
    stopped()
