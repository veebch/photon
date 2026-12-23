# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Photon contributors
"""Fake `machine` module backed by world.py."""

from world import world


class Pin:
    IN = 0
    OUT = 1
    PULL_UP = 1
    IRQ_RISING = 1
    IRQ_FALLING = 2

    def __init__(self, number, mode=None, pull=None, value=None):
        self.number = number
        self.handler = None
        world.made.append(("Pin", number, mode, pull))
        if value is not None:
            self(value)

    def value(self, v=None):
        if v is None:
            return world.levels.get(self.number, 1)
        self(v)

    def __call__(self, v=None):
        if v is None:
            return self.value()
        if self.number == 20:
            world.dc = v
        elif self.number not in (17, 21):
            world.outputs.append((world.t, self.number, v))

    def irq(self, handler=None, trigger=0, hard=False):
        self.handler = handler
        world.made.append(("irq", self.number, trigger, hard))
        world.pins.setdefault(self.number, []).append(self)


class SPI:
    MSB = 0

    def __init__(self, *args, **kw):
        world.made.append(("SPI", args, {k: getattr(v, "number", v) for k, v in kw.items()}))

    def write(self, data):
        if world.dc == 0:
            world.commands.append(bytes(data))
        elif world.lines is not None:
            world.lines.append(bytes(data))
        world.spi_bytes += len(data)


class I2C:
    def __init__(self, *args, **kw):
        world.made.append(("I2C", args, {k: getattr(v, "number", v) for k, v in kw.items()}))
        self.readfrom_mem = world.sensor.readfrom_mem
        self.writeto_mem = world.sensor.writeto_mem


class ADC:
    def __init__(self, pin):
        world.made.append(("ADC", getattr(pin, "number", pin)))

    def read_u16(self):
        world.adc_reads += 1
        return world.adc_raw
