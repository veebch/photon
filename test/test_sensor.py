# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Photon contributors
"""Driver and auto-range against the register-level fake sensor."""

import os
import sys
import unittest

try:
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "fakes"))
except AttributeError:
    pass  # MicroPython: run_mpy.py sets the path

from fake_bh1745 import FakeBH1745
from photon.bh1745 import BH1745
from photon.meter import ERROR, LOW, OK, OVER, Meter


class Clock:
    t = 0


class Base(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.clock.t = 0
        self.fake = FakeBH1745(self.clock)
        self.drv = BH1745(self.fake)
        self.meter = Meter(self.drv)

    def light(self, green, rest=0.6):
        self.fake.light = (green * rest, green, green * rest, green * rest)

    def read(self, limit=20000, each=None):
        """Run one reading; returns the result and the steps used."""
        del self.fake.starts[:]
        del self.fake.writes[:]
        t0 = self.clock.t
        self.meter.start("tag", self.clock.t)
        while self.clock.t - t0 < limit:
            r = self.meter.poll(self.clock.t)
            if r:
                self.took = self.clock.t - t0
                return r
            self.clock.t += 5
            if each:
                each(self.clock.t - t0)
        raise AssertionError("no result")


class Driver(Base):
    def test_probe_both_addresses_and_ids(self):
        for addr in (0x38, 0x39):
            fake = FakeBH1745(self.clock, addr)
            drv = BH1745(fake)
            self.assertTrue(drv.probe())
            self.assertEqual(drv.address, addr)
            self.assertIn((0x60, 0), fake.writes)
        self.fake.part = 0x0C
        self.assertFalse(self.drv.probe())
        self.fake.part, self.fake.maker = 0x8B, 0xE0   # upper bits are not part of the ID
        self.assertTrue(self.drv.probe())
        self.fake.maker = 0
        self.assertFalse(self.drv.probe())
        self.assertIsNone(self.drv.address)
        self.assertFalse(BH1745(FakeBH1745(self.clock, 0x39), 0x38).probe())

    def test_registers_and_valid(self):
        self.drv.probe()
        del self.fake.writes[:]
        self.assertTrue(self.drv.start(3, 0))
        self.assertEqual(self.fake.writes, [(0x41, 2), (0x42, 0x12), (0x44, 2)])
        self.clock.t = 639
        self.assertIsNone(self.drv.poll(639))
        self.clock.t = 640
        self.assertEqual(self.drv.poll(640), (38400, 64000, 44800, 25600))
        self.assertIsNone(self.drv.poll(640))  # reading 0x42 cleared VALID

    def test_a_write_restarts(self):
        self.drv.probe()
        self.drv.start(0, 0)
        self.clock.t = 150
        self.drv.start(0, 150)
        self.clock.t = 200
        self.assertIsNone(self.drv.poll(200))
        self.clock.t = 310
        self.assertEqual(self.drv.poll(310), (600, 1000, 700, 400))

    def test_slowest_part_is_within_the_timeout(self):
        self.drv.probe()
        self.fake.slow = 225 / 160
        for step, ms in ((0, 160), (3, 640)):
            t = self.clock.t
            self.drv.start(step, t)
            self.clock.t = t + int(ms * 225 / 160) + 1
            self.assertEqual(len(self.drv.poll(self.clock.t)), 4)

    def test_timeout_and_nack(self):
        self.drv.probe()
        self.fake.hang = True
        self.drv.start(0, 0)
        for t in range(0, 307, 34):
            self.assertIsNone(self.drv.poll(t))
        self.assertIsNone(self.drv.poll(306))     # 1.6 * 160 + 50
        self.assertIs(self.drv.poll(307), False)
        self.fake.hang = False
        self.drv.probe()
        self.fake.present = False
        self.assertFalse(self.drv.start(0, 0))


    def test_time_without_polls_does_not_count(self):
        self.drv.probe()
        self.fake.slow = 1.4
        self.clock.t = 500                        # a flash write of 500 ms before the start
        self.drv.start(0, 0)
        for t in range(500, 724, 5):
            self.clock.t = t
            self.assertIsNone(self.drv.poll(t))
        self.clock.t = 725
        self.assertEqual(len(self.drv.poll(725)), 4)


class AutoRange(Base):
    def test_dark_to_bright_and_back(self):
        seen = []
        greens = [0.5, 3, 12, 40, 200, 900, 2400, 9000, 19000, 25000, 45000, 64000]
        for g in greens + greens[::-1]:
            self.light(g)
            r = self.read()
            self.assertEqual(r.status, OK if g >= 0.8 else LOW)
            seen.append(r.step)
            self.assertLessEqual(len(self.fake.starts), 9)
            if r.status == OK:
                self.assertAlmostEqual(r.lux, (0.159 * 0.6 + 0.646) * g, delta=max(0.03 * g, 0.1))
        # By hand from the ladder rules, e.g. 900 * 64 = 57600 stays at step 3 on the way up
        self.assertEqual(seen, [3, 3, 3, 3, 3, 3, 2, 1, 1, 1, 0, 0, 0, 0, 0, 1, 1, 2, 2, 3, 3, 3, 3, 3])

    def test_every_light_settles_from_every_start(self):
        for start in range(4):
            for e in range(0, 60):
                self.light(1.25 ** e)
                self.meter.accepted = start
                r = self.read()
                self.assertIn(r.status, (OK, OVER))
                self.assertLessEqual(self.meter.tries, 6)
                again = self.read()
                self.assertEqual((again.status, again.step), (r.status, r.step))
                if r.status == OK and r.step == self.meter.accepted and max(r.counts) >= 1000:
                    self.assertEqual(len(self.fake.starts), 1)

    def test_over(self):
        self.fake.light = (100, 70000, 100, 100)
        r = self.read()
        self.assertEqual((r.status, r.step, r.lux, r.cct), (OVER, 0, None, None))
        self.assertEqual(self.fake.starts, [(16, 160), (1, 160)])

    def test_60000_is_accepted_only_at_step_0(self):
        self.meter.accepted = 0
        self.fake.light = (100, 65534, 100, 100)
        self.assertEqual(self.read().status, OK)
        self.meter.accepted = 1
        self.fake.light = (100, 30000, 100, 100)     # exactly 60000 at step 1
        r = self.read()
        self.assertEqual((r.status, r.step), (OK, 0))

    def test_up_limit(self):
        self.meter.accepted = 0
        self.fake.light = (10, 20000, 10, 10)        # 40000 at step 1: stay
        self.assertEqual(self.read().step, 0)
        self.fake.light = (10, 19999, 10, 10)
        self.assertEqual(self.read().step, 1)

    def test_low_needs_no_extra_samples(self):
        self.light(0.75)   # 48 counts at step 3
        r = self.read()
        self.assertEqual((r.status, r.lux), (LOW, None))
        self.assertEqual(self.fake.starts, [(16, 160), (16, 640)])

    def test_red_light_with_little_green_is_not_low(self):
        self.fake.light = (100, 0.5, 1, 1)
        self.assertEqual(self.read().status, OK)

    def test_blue_only_gives_no_number(self):
        self.fake.light = (0, 0, 500, 500)
        r = self.read()
        self.assertEqual((r.status, r.lux), (LOW, None))

    def test_low_threshold_is_an_option(self):
        self.fake.light = (0.1, 50 / 64, 0.1, 0.1)      # exactly 50 counts
        self.assertEqual(self.read().status, OK)
        self.fake.light = (0.1, 49.5 / 64, 0.1, 0.1)
        self.assertEqual(self.read().status, LOW)
        self.meter.low_green = 10
        self.light(0.5)
        self.assertEqual(self.read().status, OK)

    def test_dim_average_of_four(self):
        lights = [10, 11, 12, 13]
        self.meter.accepted = 3

        def change(t):
            self.fake.light = (0,) + (lights[min(3, t // 641)],) + (0, 5)
        self.fake.light = (0, 10, 0, 5)
        r = self.read(each=change)
        self.assertEqual(len(self.fake.starts), 4)
        self.assertEqual(r.status, OK)
        self.assertAlmostEqual(r.counts[1], 64 * 11.5, delta=0.01)

    def jump(self, times):
        """Light jumps up during the average, `times` times."""
        state = {"n": 0}

        def change(t):
            starts = self.fake.starts
            follow = len(starts) >= 2 and starts[-1] == starts[-2] == (16, 640)
            if follow and state["n"] < times:
                self.light(3000)
                state["hot"] = True
            elif state.pop("hot", None):
                state["n"] += 1
                self.light(10)
        self.light(10)
        self.meter.accepted = 3
        return self.read(each=change)

    def test_light_change_restarts_once_then_error(self):
        r = self.jump(1)
        self.assertEqual(r.status, OK)
        self.assertAlmostEqual(r.counts[1], 640, delta=0.01)
        self.assertIn((16, 160), self.fake.starts)
        self.assertEqual(self.jump(2).status, ERROR)

    def test_60000_counts_as_a_change_during_averaging(self):
        for green, restarts in ((59999 / 64, 0), (60000 / 64, 1)):
            state = []

            def change(t):
                n = len(self.fake.starts)
                if n == 2 and not state:
                    self.fake.light = (0, green, 0, 0)
                    state.append(1)
                elif n == 3 and len(state) == 1:
                    self.fake.light = (0, 10, 0, 0)
                    state.append(2)
            self.fake.light = (0, 10, 0, 0)
            self.meter.accepted = 3
            self.assertEqual(self.read(each=change).status, OK)
            self.assertEqual(self.fake.starts.count((16, 160)), restarts)

    def test_six_readings_at_most(self):
        # The light flips after every reading so that no step is ever right
        self.meter.accepted = 0

        def change(t):
            self.light(1 if self.meter.step == 0 else 60000)
        self.light(1)
        r = self.read(each=change)
        self.assertEqual(r.status, ERROR)
        self.assertEqual(len(self.fake.starts), 6)

    def test_missing_unplugged_and_back(self):
        self.fake.present = False
        r = self.read()
        self.assertEqual(r.status, ERROR)
        self.assertTrue(self.meter.missing)
        self.fake.present = True
        self.assertEqual(self.read().status, OK)
        self.assertFalse(self.meter.missing)

        def pull(t):
            self.fake.present = t < 100
        self.assertEqual(self.read(each=pull).status, ERROR)
        self.fake.present = True
        self.fake.hang = True
        self.assertEqual(self.read().status, ERROR)
        self.assertLessEqual(self.took, 1100)

    def test_bus_error_while_averaging(self):
        def pull(t):
            self.fake.present = t < 1000
        self.light(10)
        self.meter.accepted = 3
        self.assertEqual(self.read(each=pull).status, ERROR)

    def test_cancel_and_tag(self):
        self.meter.start("a", 0)
        self.meter.cancel()
        self.clock.t = 1000
        self.assertIsNone(self.meter.poll(1000))
        self.assertEqual(self.read().tag, "tag")


if __name__ == "__main__":
    unittest.main()
