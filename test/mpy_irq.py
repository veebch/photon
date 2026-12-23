# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Photon contributors
"""The encoder handler must not allocate memory, or a hard interrupt fails."""

import sys

import micropython

root = sys.argv[1]
sys.path[:0] = [root, root + "/test/fakes", root + "/test/fakes_mpy"]
from photon import board
from photon.inputs import Encoder


class Pin:
    """Smallest pin: value() and irq(), without any allocation."""

    IN = PULL_UP = IRQ_RISING = IRQ_FALLING = 1
    made = []

    def __init__(self, number, *_):
        self.level = 1
        self.made.append(self)

    def value(self):
        return self.level

    def irq(self, handler, trigger, hard):
        assert hard
        self.handler = handler


board.Pin = Pin
enc = board.start_encoder(lambda state: Encoder(4, False, state))
clk, dt = Pin.made
handler = clk.handler

i = 0   # before the lock: a new global needs memory
micropython.heap_lock()
while i < 1000:
    clk.level = 0
    handler(clk)
    dt.level = 0
    handler(dt)
    clk.level = 1
    handler(clk)
    dt.level = 1
    handler(dt)
    i += 1
micropython.heap_unlock()
n = enc.take()
print(n)
sys.exit(0 if n == 1000 else 1)
