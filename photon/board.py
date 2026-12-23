# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Photon contributors
"""Pins, display, buses and battery of the Photon hardware."""

import os
import sys

from machine import ADC, I2C, SPI, Pin

W_BOARDS = ("pico_w", "pico2_w")


def is_w_board(option):
    """True if GP25 is the chip select of the wireless chip."""
    if option != "auto":
        return option in W_BOARDS
    try:
        name = os.uname().machine
    except AttributeError:
        name = getattr(sys.implementation, "_machine", "")
    return name.split(" with ")[0].endswith("W")


def display(baud):
    """The 128x128 OLED. Call this first: it needs 32 KB in one piece."""
    from drivers.ssd1351.ssd1351_16bit import SSD1351
    spi = SPI(0, baudrate=baud, polarity=1, phase=1, bits=8, firstbit=SPI.MSB,
              sck=Pin(18), mosi=Pin(19))
    return SSD1351(spi, Pin(17, Pin.OUT, value=1), Pin(20, Pin.OUT, value=0),
                   Pin(21, Pin.OUT, value=1), 128)


def screen(ssd, on):
    """Display on (0xAF) or off (0xAE). The picture stays in its memory."""
    ssd._write(b"\xaf" if on else b"\xae", 0)


def sensor_bus():
    return I2C(0, sda=Pin(4), scl=Pin(5), freq=400000)


def button_pins():
    """Knob push switch, Measure, ISO; all active low."""
    return tuple(Pin(n, Pin.IN, Pin.PULL_UP) for n in (8, 15, 22))


def start_encoder(make):
    """make(state) builds the decoder. Its update() runs in a hard interrupt."""
    clk = Pin(6, Pin.IN, Pin.PULL_UP)
    dt = Pin(7, Pin.IN, Pin.PULL_UP)
    encoder = make(clk.value() * 2 + dt.value())
    update = encoder.update

    def changed(_):
        update(clk.value(), dt.value())

    for pin in (clk, dt):
        pin.irq(handler=changed, trigger=Pin.IRQ_RISING | Pin.IRQ_FALLING, hard=True)
    return encoder


class Battery:
    """VSYS / 3 on GP29. On W boards GP25 must be high while reading (UNVERIFIED)."""

    def __init__(self, option, board):
        self.adc = None
        self.w = is_w_board(board)
        # GP25: LED off, or the wireless chip deselected
        Pin(25, Pin.OUT, value=1 if self.w else 0)
        if option == "vsys":
            self.adc = ADC(Pin(29))

    def volts(self):
        """Average voltage to 0.01 V, None if hidden or not plausible."""
        if self.adc is None:
            return None
        total = 0
        for _ in range(16):
            total += self.adc.read_u16()
        v = total / 16 * 3 * 3.3 / 65535
        return int(v * 100 + 0.5) / 100 if 2.5 <= v <= 5.6 else None
