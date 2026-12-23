# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Photon contributors
"""Knob and button logic."""

import unittest

from photon.inputs import (
    DOWN, HELD, HOLD, MEASURE, MEASURE_HOLD, PUSH, SHORT, TURN, Button, Controls, Encoder,
)

CW = ((0, 1), (0, 0), (1, 0), (1, 1))    # CLK leads
CCW = ((1, 0), (0, 0), (0, 1), (1, 1))


def turn(enc, path, times=1):
    for _ in range(times):
        for clk, dt in path:
            enc.update(clk, dt)


class Knob(unittest.TestCase):
    def test_steps_per_detent(self):
        for steps, want in ((4, 5), (2, 10), (1, 20)):
            enc = Encoder(steps)
            turn(enc, CW, 5)
            self.assertEqual(enc.take(), want)
            self.assertEqual(enc.take(), 0)
            turn(enc, CCW, 5)
            self.assertEqual(enc.take(), -want)

    def test_reversed(self):
        enc = Encoder(4, True)
        turn(enc, CW)
        self.assertEqual(enc.take(), -1)

    def test_bounce_does_not_count(self):
        enc = Encoder()
        for _ in range(50):
            enc.update(0, 1)
            enc.update(1, 1)
        self.assertEqual(enc.take(), 0)
        for clk, dt in CW:                     # every edge bounces three times
            old = enc.state >> 1, enc.state & 1
            for _ in range(3):
                enc.update(clk, dt)
                enc.update(*old)
            enc.update(clk, dt)
        self.assertEqual(enc.take(), 1)

    def test_fast_turn_is_not_lost_while_nobody_takes(self):
        enc = Encoder()
        turn(enc, CW, 300)
        turn(enc, CCW, 100)
        self.assertEqual(enc.take(), 200)

    def test_direction_change_mid_detent(self):
        enc = Encoder()
        enc.update(0, 1)
        enc.update(0, 0)
        self.assertEqual(enc.take(), 0)
        enc.update(0, 1)
        enc.update(1, 1)
        self.assertEqual(enc.take(), 0)
        turn(enc, CCW)
        self.assertEqual(enc.take(), -1)

    def test_parts_of_a_detent_add_up(self):
        enc = Encoder()
        got = 0
        for clk, dt in CW * 7:
            enc.update(clk, dt)
            got += enc.take()
        self.assertEqual(got, 7)

    def test_a_lost_edge_does_not_shift_later_detents(self):
        enc = Encoder()
        enc.update(0, 1)
        enc.update(1, 0)      # the 0,0 state was missed
        enc.update(1, 1)
        self.assertEqual(enc.take(), 1)
        for _ in range(5):
            turn(enc, CW)
            self.assertEqual(enc.take(), 1)


class Buttons(unittest.TestCase):
    def run_levels(self, *spans):
        """spans: (level, ms). Returns [(time, event)] when polled every 5 ms."""
        b, t, out = Button(), 0, []
        for level, ms in spans:
            for _ in range(ms // 5):
                e = b.update(level, t)
                if e:
                    out.append((t, e))
                t += 5
        return out

    def test_short_acts_on_release(self):
        self.assertEqual(self.run_levels((1, 50), (0, 200), (1, 100)), [(80, DOWN), (280, SHORT)])

    def test_bounce(self):
        self.assertEqual(self.run_levels((0, 20), (1, 10), (0, 25), (1, 100)), [])
        got = self.run_levels((0, 10), (1, 5), (0, 100), (1, 10), (0, 10), (1, 100))
        self.assertEqual([e for _, e in got], [DOWN, SHORT])

    def test_long_fires_once_and_suppresses_short(self):
        got = self.run_levels((1, 50), (0, 2000), (1, 100))
        self.assertEqual(got, [(80, DOWN), (650, HELD)])

    def test_press_seen_in_only_one_poll(self):
        # The loop was drawing: polls at 0, 90 and 180 ms, pressed from 80 to 160 ms
        for later, want in ((180, SHORT), (110, 0)):
            b = Button()
            self.assertEqual([b.update(1, 0), b.update(0, 90), b.update(1, later)], [0, 0, want])
            self.assertEqual(b.update(1, later + 50), 0)

    def test_just_below_long(self):
        got = self.run_levels((0, 595), (1, 100))
        self.assertEqual([e for _, e in got], [DOWN, SHORT])


class FakeApp:
    def __init__(self):
        self.asleep = False
        self.log = []

    def input(self, event, now, n=1):
        self.log.append((event, n))

    def touch(self, now):
        pass

    def wake(self, now):
        self.asleep = False
        self.log.append("wake")


class Wake(unittest.TestCase):
    def setUp(self):
        self.app = FakeApp()
        self.enc = Encoder()
        self.c = Controls(self.enc)
        self.t = 0

    def hold(self, levels, ms):
        for _ in range(ms // 5):
            self.c.poll(self.app, self.t, levels)
            self.t += 5

    def test_events(self):
        up = (1, 1, 1)
        for levels, short, long_ in (((0, 1, 1), PUSH, HOLD), ((1, 0, 1), MEASURE, MEASURE_HOLD)):
            self.hold(levels, 100)
            self.hold(up, 100)
            self.hold(levels, 700)
            self.hold(up, 100)
            self.assertEqual(self.app.log, [(short, 1), (long_, 1)])
            del self.app.log[:]
        turn(self.enc, CW, 3)
        self.hold(up, 5)
        self.assertEqual(self.app.log, [(TURN, 3)])

    def test_wake_press_does_nothing_else(self):
        for ms in (100, 1500):
            self.app.asleep = True
            self.hold((1, 0, 1), ms)
            self.hold((1, 1, 1), 100)
            self.assertEqual(self.app.log, ["wake"])
            self.hold((1, 0, 1), 100)
            self.hold((1, 1, 1), 100)
            self.assertEqual(self.app.log, ["wake", (MEASURE, 1)])
            del self.app.log[:]

    def test_wake_by_knob(self):
        self.app.asleep = True
        turn(self.enc, CW, 2)
        self.hold((1, 1, 1), 50)
        self.assertEqual(self.app.log, ["wake"])

    def test_a_button_held_before_sleep_does_not_wake(self):
        self.hold((1, 1, 0), 1000)
        del self.app.log[:]
        self.app.asleep = True
        self.hold((1, 1, 0), 1000)
        self.hold((1, 1, 1), 100)
        self.assertEqual(self.app.log, [])
        self.hold((1, 1, 0), 100)
        self.hold((1, 1, 1), 100)
        self.assertEqual(self.app.log, ["wake"])


if __name__ == "__main__":
    unittest.main()
