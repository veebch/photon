# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Photon contributors
"""Virtual clock, pins and script shared by the fake hardware (CPython and MicroPython)."""

from fake_bh1745 import FakeBH1745


class Done(BaseException):
    """Raised when the script is finished, to leave the endless main loop."""


class World:
    def __init__(self):
        self.t = 0
        self.levels = {}      # GPIO number -> level seen by input pins
        self.pins = {}        # GPIO number -> Pin objects with a handler
        self.outputs = []     # (time, GPIO, level)
        self.adc_raw = 25000  # about 3.8 V on VSYS
        self.sensor = FakeBH1745(self)
        self.spi_bytes = 0
        self.commands = []    # bytes sent with DC low
        self.dc = 0
        self.made = []        # every object made by the fake machine module
        self.lines = None     # a list here collects the data bytes per write
        self.adc_reads = 0
        self.script = []      # (time, function), sorted by time

    def advance(self, ms):
        end = self.t + ms
        while self.script and self.script[0][0] <= end:
            when, action = self.script.pop(0)
            if when > self.t:
                self.t = when
            action()
        self.t = end

    def set_pin(self, number, level):
        self.levels[number] = level
        for pin in self.pins.get(number, ()):
            if pin.handler:
                pin.handler(pin)


world = World()
