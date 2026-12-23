# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Photon contributors
"""Checks the build options of config.py."""

BOARDS = ("auto", "pico", "pico_w", "pico2", "pico2_w", "pico_lipo")
DOMES = ("none", "fixed", "removable")


def _whole(low, high):
    return lambda v: type(v) is int and low <= v <= high


def _one_of(*values):
    return lambda v: any(type(v) is type(x) and v == x for x in values)


RULES = (
    ("BOARD", "auto", _one_of(*BOARDS)),
    ("SENSOR_ADDR", "auto", _one_of("auto", 0x38, 0x39)),
    ("DOME", "none", _one_of(*DOMES)),
    ("ENCODER_REVERSED", False, _one_of(True, False)),
    ("ENCODER_STEPS_PER_DETENT", 4, _one_of(1, 2, 4)),
    ("BATTERY", "vsys", _one_of("vsys", "none")),
    ("OLED_BAUD", 10000000, _whole(1000000, 20000000)),
    ("LOW_GREEN_COUNTS", 50, _whole(1, 999)),
)


class Options:
    """One attribute per rule, always valid."""

    def __init__(self, source=None, out=print):
        for name, default, good in RULES:
            value = getattr(source, name, default)
            if not good(value):
                out("config.py: {} = {!r} is not valid, using {!r}".format(name, value, default))
                value = default
            setattr(self, name, value)
