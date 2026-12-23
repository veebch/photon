# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Photon contributors
"""Virtual time for the MicroPython unix port (hides the built-in module)."""

from world import world


def ticks_ms():
    return world.t


def ticks_diff(a, b):
    return a - b


def sleep_ms(ms):
    world.advance(ms)
