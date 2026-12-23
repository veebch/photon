# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Photon contributors
"""Auto-range, averaging and status of one reading. Pure logic around a driver."""

from photon.bh1745 import LADDER
from photon.sensor_math import lux_cct

OK = "OK"
OVER = "OVER"
LOW = "LOW"
ERROR = "ERROR"

FULL = 65535
HIGH = 60000     # step down from here
UP_BELOW = 40000 # step up if the next step stays below this
DIM = 1000       # average below this at the last step
TRIES = 6
SAMPLES = 4
LAST_STEP = len(LADDER) - 1
BOOT_STEP = 2


class Result:
    """tag, status, lux at the sensor, uncorrected CCT, counts and ladder step."""

    def __init__(self, tag, status, counts=None, step=None):
        self.tag = tag
        self.status = status
        self.counts = counts
        self.step = step
        self.lux = self.cct = None
        if status == OK:
            self.lux, self.cct = lux_cct(*counts, LADDER[step][2])
            if self.lux <= 0:
                # Only blue light: the lux formula gives 0, so there is no EV
                self.status = LOW
                self.lux = self.cct = None


class Meter:
    def __init__(self, driver, low_green=50):
        self.driver = driver
        self.low_green = low_green
        self.accepted = BOOT_STEP  # last accepted step
        self.busy = False
        self.missing = False       # the last search for the sensor failed

    def probe(self):
        self.missing = not self.driver.probe()
        return not self.missing

    def lost(self):
        """True after a bus error, a timeout or a search without result."""
        return self.driver.address is None

    def start(self, tag, now):
        """Begin a reading. The tag comes back with the result."""
        self.tag = tag
        self.busy = True
        self.restarted = False
        self._begin(self.accepted, now)

    def cancel(self):
        self.busy = False

    def _begin(self, step, now):
        self.tries = 0
        self.sums = None
        self.added = 0
        self._measure(step, now)

    def _measure(self, step, now):
        self.step = step
        self.failed = self.driver.address is None and not self.probe()
        if not self.failed:
            self.failed = not self.driver.start(step, now)

    def _finish(self, status, counts=None):
        self.busy = False
        return Result(self.tag, status, counts, self.step)

    def poll(self, now):
        """None while measuring or idle, else a Result."""
        if not self.busy:
            return None
        counts = False if self.failed else self.driver.poll(now)
        if counts is None:
            return None
        if counts is False:
            return self._finish(ERROR)
        top = max(counts)
        if self.sums:
            return self._average(counts, top, now)

        self.tries += 1
        step = self.step
        new = step
        if step == 0:
            if top == FULL:
                return self._finish(OVER, counts)
        elif top == FULL:
            new = 0
        elif top >= HIGH:
            new = step - 1
        if new == step and step < LAST_STEP:
            if top * (LADDER[step + 1][2] / LADDER[step][2]) < UP_BELOW:
                new = step + 1
        if new != step:
            if self.tries >= TRIES:
                return self._finish(ERROR, counts)
            self._measure(new, now)
            return None

        self.accepted = step
        if step == LAST_STEP and top < DIM:
            if counts[1] < self.low_green:
                return self._finish(LOW, counts)
            self.sums = list(counts)
            self.added = 1
            self._measure(step, now)
            return None
        return self._finish(OK, counts)

    def _average(self, counts, top, now):
        if top >= HIGH:  # the light has changed
            if self.restarted:
                return self._finish(ERROR, counts)
            self.restarted = True
            self._begin(BOOT_STEP, now)
            return None
        for i in range(4):
            self.sums[i] += counts[i]
        self.added += 1
        if self.added < SAMPLES:
            self._measure(self.step, now)
            return None
        return self._finish(OK, tuple(x / self.added for x in self.sums))
