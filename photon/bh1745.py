# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Photon contributors
"""ROHM BH1745 driver (datasheet Rev.002), non-blocking.

Works on any object with readfrom_mem and writeto_mem, so it runs on the desktop.
"""

PART_ID = 0x0B
MAKER_ID = 0xE0
VALID = 0x80
RUN = 0x10
GAP = 50   # ms between two polls that count towards the timeout

# Range ladder: gain, milliseconds, sensitivity S relative to 1x / 160 ms,
# register 0x41, register 0x42
LADDER = (
    (1, 160, 1, 0, RUN),
    (2, 160, 2, 0, RUN | 1),
    (16, 160, 16, 0, RUN | 2),
    (16, 640, 64, 2, RUN | 2),
)


class BH1745:
    def __init__(self, i2c, address=None):
        self.i2c = i2c
        self.candidates = (address,) if address else (0x38, 0x39)
        self.address = None      # None: not found, or lost after an error
        self.deadline = self.polled = 0

    def _write(self, reg, value):
        self.i2c.writeto_mem(self.address, reg, bytes((value,)))

    def _read(self, reg, n=1):
        return self.i2c.readfrom_mem(self.address, reg, n)

    def probe(self):
        """Look for the sensor. True if it answers with the right IDs."""
        for self.address in self.candidates:
            try:
                if self._read(0x40)[0] & 0x3F == PART_ID and self._read(0x92)[0] == MAKER_ID:
                    self._write(0x60, 0)  # LEDs of the breakout stay off
                    return True
            except OSError:
                pass
        self.address = None
        return False

    def start(self, step, now):
        """Restart the measurement at a ladder step. False on a bus error."""
        _, ms, _, time_reg, mode_reg = LADDER[step]
        try:
            self._write(0x41, time_reg)
            self._write(0x42, mode_reg)
            self._write(0x44, 0x02)
        except OSError:
            self.address = None
            return False
        self.polled = now
        self.deadline = now + ms * 8 // 5 + 50
        return True

    def poll(self, now):
        """None while pending, (R, G, B, C) when ready, False on error or timeout.

        Time in which nobody could poll (a flash write, drawing) does not count
        towards the timeout, also if `now` was already old at start().
        """
        gap = now - self.polled
        self.polled = now
        if gap > GAP:
            self.deadline += gap - GAP
        try:
            if self._read(0x42)[0] & VALID:
                d = self._read(0x50, 8)
                return tuple(d[i] | d[i + 1] << 8 for i in (0, 2, 4, 6))
        except OSError:
            self.address = None
            return False
        if now > self.deadline:
            self.address = None
            return False
        return None
