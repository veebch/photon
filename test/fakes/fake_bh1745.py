# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Photon contributors
"""Register-level BH1745 on a fake I2C bus.

`light` holds the R, G, B, C counts that the sensor would give at gain 1x and
160 ms. The counts of a real measurement scale with gain and time and stop at
65535. Reading 0x42 clears VALID; writing 0x41, 0x42 or 0x44 restarts.
"""

TIMES = (160, 320, 640, 1280, 2560, 5120)
GAINS = (1, 2, 16, 1)


class FakeBH1745:
    def __init__(self, clock, addr=0x38):
        self.clock = clock        # needs an attribute t in ms
        self.addr = addr
        self.present = True
        self.hang = False         # never becomes VALID
        self.part = 0x0B
        self.maker = 0xE0
        self.slow = 1.0           # factor on the nominal time (datasheet: up to 1.4)
        self.light = (600, 1000, 700, 400)
        self.regs = {0x41: 0, 0x42: 0, 0x44: 0, 0x60: 1}
        self.t0 = 0
        self.taken = 0            # results already taken since the last restart
        self.writes = []
        self.starts = []          # (gain, ms) of every restart by a write to 0x44
        self.fail_reads = 0

    # what the master sees
    def _check(self, addr):
        if not self.present or addr != self.addr:
            raise OSError(5)

    def sens(self):
        return GAINS[self.regs[0x42] & 3] * TIMES[self.regs[0x41] & 7] // 160

    def period(self):
        return TIMES[self.regs[0x41] & 7] * self.slow

    def _count(self):
        if self.hang or not self.regs[0x42] & 0x10 or self.regs[0x44] != 2:
            return 0
        return int((self.clock.t - self.t0) / self.period())

    def readfrom_mem(self, addr, reg, n):
        self._check(addr)
        if self.fail_reads:
            self.fail_reads -= 1
            raise OSError(110)
        if reg == 0x40:
            return bytes([self.part])
        if reg == 0x92:
            return bytes([self.maker])
        if reg == 0x42:
            done = self._count()
            valid = 0x80 if done > self.taken else 0
            self.taken = done
            return bytes([self.regs[0x42] | valid])
        if reg == 0x50 and n == 8:
            out = []
            s = self.sens() if self._count() else 0
            for x in self.light:
                v = min(65535, int(x * s))
                out += [v & 255, v >> 8]
            return bytes(out)
        return bytes([self.regs.get(reg, 0)] * n)

    def writeto_mem(self, addr, reg, data):
        self._check(addr)
        self.writes.append((reg, data[0]))
        self.regs[reg] = data[0]
        if reg in (0x41, 0x42, 0x44):
            self.t0 = self.clock.t
            self.taken = 0
        if reg == 0x44:
            self.starts.append((GAINS[self.regs[0x42] & 3], TIMES[self.regs[0x41] & 7]))
