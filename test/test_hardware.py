# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Photon contributors
"""main.py and board.py against the wiring in the README, on fake hardware.

These tests check what the program asks of `machine`, not how a real board behaves.
"""

import contextlib
import io
import sys
import unittest

import render
import machine
from session import ISO, MEASURE, PUSH, Session
from test_sessions import MAIN, WARM, Desk
from world import world

from photon import board, screens

BOTH = machine.Pin.IRQ_RISING | machine.Pin.IRQ_FALLING


class Hardware(Desk):
    def run_main(self, options=None, ms=1000, prepare=None):
        s = Session(options).light(*WARM)
        if prepare:
            prepare(s)
        return s.at(ms).shot("end").run(MAIN)

    def made(self, kind):
        return [m[1:] for m in world.made if m[0] == kind]

    def test_wiring(self):
        self.run_main()
        self.assertEqual(self.made("I2C"), [((0,), {"sda": 4, "scl": 5, "freq": 400000})])
        args, kw = self.made("SPI")[0]
        self.assertEqual((args, kw["sck"], kw["mosi"]), ((0,), 18, 19))
        self.assertEqual((kw["baudrate"], kw["polarity"], kw["phase"]), (10000000, 1, 1))
        for n in (6, 7, 8, 15, 22):
            self.assertIn((n, machine.Pin.IN, machine.Pin.PULL_UP), self.made("Pin"))
        for n in (17, 20, 21):
            self.assertIn((n, machine.Pin.OUT, None), self.made("Pin"))
        self.assertEqual(self.made("irq"), [(6, BOTH, True), (7, BOTH, True)])
        self.assertEqual(self.made("ADC"), [(29,)])

    def test_each_button_pin(self):
        for pin, text in ((PUSH, "1/5"), (MEASURE, "EV8.3"), (ISO, " iso ")):
            s = Session().light(*WARM).at(1000).press(pin, 700).shot("held").run(MAIN)
            page = s.shots["held"][0]
            self.assertEqual(page, "MAIN" if pin == PUSH else "INCI")
            self.assertEqual("CCT" in s.shots["held"], pin == ISO)
            self.assertEqual(">>" in s.shots["held"], pin == MEASURE, text)

    def test_board_names(self):
        names = (
            ("Raspberry Pi Pico with RP2040", False), ("Raspberry Pi Pico W with RP2040", True),
            ("Raspberry Pi Pico2 with RP2350", False), ("Raspberry Pi Pico 2 with RP2350", False),
            ("Raspberry Pi Pico2 W with RP2350", True), ("Raspberry Pi Pico 2 W with RP2350", True),
            ("Pimoroni Pico LiPo 4MB with RP2040", False), ("Pimoroni Pico LiPo 16MB with RP2040", False),
        )
        old = board.os
        try:
            for name, w in names:
                board.os = type("os", (), {"uname": staticmethod(lambda: type("u", (), {"machine": name}))})
                self.assertEqual(board.is_w_board("auto"), w, name)
        finally:
            board.os = old
        for option, w in (("pico", False), ("pico_w", True), ("pico2", False), ("pico2_w", True), ("pico_lipo", False)):
            self.assertEqual(board.is_w_board(option), w)

    def test_gp25(self):
        for option, level in (("pico", 0), ("pico_lipo", 0), ("pico_w", 1), ("pico2_w", 1)):
            self.run_main({"BOARD": option}, 100)
            self.assertEqual([o[1:] for o in world.outputs], [(25, level)])

    def test_battery_limits(self):
        world.__init__()
        b = board.Battery("vsys", "pico")
        for volts, want in ((2.45, None), (2.52, 2.52), (3.7, 3.7), (5.55, 5.55), (5.65, None)):
            world.adc_raw = round(volts / 3 / 3.3 * 65535)
            self.assertEqual(b.volts(), want)
        self.assertIsNone(board.Battery("none", "pico").volts())

    def test_options_reach_the_hardware(self):
        self.run_main({"OLED_BAUD": 2000000}, 100)
        self.assertEqual(self.made("SPI")[0][1]["baudrate"], 2000000)
        s = self.run_main({"BATTERY": "none"})
        self.assertEqual((world.adc_reads, [t for t in s.shots["end"] if "%" in t]), (0, []))
        for addr, found in ((0x38, True), (0x39, False)):
            s = self.run_main({"SENSOR_ADDR": addr})
            self.assertEqual("SENSOR" not in s.shots["end"], found)
        for limit, status in ((50, False), (999, True)):
            s = self.run_main({"LOW_GREEN_COUNTS": limit}, 5000,
                              lambda s: s.light(8, 10, 5, 5))     # 640 green counts at the last step
            self.assertEqual("LOW" in s.shots["end"], status)
        for options, text in (({}, "9"), ({"ENCODER_REVERSED": True}, "7.1"), ({"ENCODER_STEPS_PER_DETENT": 2}, "10")):
            s = self.run_main(options, 2000, lambda s: s.at(1000).turn(1))
            self.assertIn(text, s.shots["end"])

    def test_battery_is_read_every_ten_seconds(self):
        self.run_main(ms=35000)
        self.assertEqual(world.adc_reads, 4 * 16)      # at 0, 10, 20 and 30 s

    def test_drawing_only_after_a_change(self):
        s = Session().light(*WARM).at(1500)
        counts = []
        s.add(lambda: counts.append(s.draws)).at(50000).add(lambda: counts.append(s.draws)).run(MAIN)
        self.assertEqual(counts[0], counts[1])
        self.assertLessEqual(counts[0], 3)
        s = Session().light(*WARM).at(1500).press(ISO, 700)
        s.add(lambda: counts.append(s.draws)).turn(3).push().add(lambda: counts.append(s.draws)).run(MAIN)
        self.assertEqual(counts[2], counts[3])         # no effect on the COLOR page

    def test_wake_draws_before_the_display_is_switched_on(self):
        s = Session().light(*WARM)
        s.at(65000).add(lambda: setattr(world, "adc_raw", 23000))   # the picture is old now
        s.at(75000).add(lambda: world.commands.clear()).press(MEASURE).run(MAIN)
        self.assertEqual(world.commands[:2], [b"\x5c", b"\xaf"])

    def test_display_lines(self):
        world.__init__()
        r = render.Recorder()
        for i in range(len(r.ssd.buffer)):
            r.ssd.buffer[i] = i >> 8                   # every line holds its own number
        world.lines, world.commands[:] = [], []
        r.ssd.show()
        self.assertEqual(world.commands, [b"\x5c"])
        self.assertEqual([line[0] for line in world.lines], [(95 - i) % 128 for i in range(128)])
        self.assertEqual({len(line) for line in world.lines}, {256})
        world.lines = None

    def failing(self, change, undo):
        change()
        try:
            err = io.StringIO()
            old = getattr(sys, "print_exception", None)
            sys.print_exception = lambda e: err.write(repr(e))
            s = Session().light(*WARM).at(500)
            with contextlib.redirect_stdout(io.StringIO()):
                s.run(MAIN)
            return s.namespace["screens"], err.getvalue()
        finally:
            undo()
            if old is None:
                del sys.print_exception

    def test_a_failure_replaces_the_picture(self):
        shown = []
        failure = screens.Screens.failure
        screens.Screens.failure = lambda s: (shown.append(1), failure(s))
        poll = sys.modules["photon.inputs"].Controls.poll

        def boom(*_):
            raise ValueError("boom")
        try:
            controls = sys.modules["photon.inputs"].Controls
            _, err = self.failing(lambda: setattr(controls, "poll", boom), lambda: setattr(controls, "poll", poll))
            self.assertEqual((shown, "boom" in err), ([1], True))
            # A module that cannot be imported, before and after the splash
            for name in ("photon.meter", "photon.state"):
                saved = sys.modules[name]
                _, err = self.failing(lambda: sys.modules.__setitem__(name, None),
                                      lambda: sys.modules.__setitem__(name, saved))
                self.assertIn(name, err)
            self.assertEqual(shown, [1, 1, 1])
        finally:
            screens.Screens.failure = failure

    def test_a_broken_config_file_does_not_stop_photon(self):
        with open("config.py", "w") as f:
            f.write("DOME = \n")
        config = sys.modules.pop("config", None)
        sys.path.insert(0, self.tmp.name)
        out = io.StringIO()
        try:
            with contextlib.redirect_stdout(out):
                world.__init__()
                with open(MAIN) as f:
                    head = f.read().split("# The display comes")[0]
                space = {"__name__": "__main__"}
                exec(head, space)
        finally:
            sys.path.remove(self.tmp.name)
            if config:
                sys.modules["config"] = config
        self.assertIn("config.py:", out.getvalue())
        self.assertEqual(space["options"].DOME, "none")


class Colours(unittest.TestCase):
    """The colours of real pixels, after the conversion for the display."""

    def view(self, **changes):
        v = {"page": "RESULT", "warning": "", "mode": "INCI", "battery": "", "cont": False, "busy": False,
             "cal": "", "comp": "", "nd": "", "dome": "", "last": "", "message": None, "status": "",
             "iso": "100", "iso_on": False, "ev": "13.4", "t": "1/125", "t_digit": "", "f": "8",
             "f_digit": "", "drive": "f"}
        v.update(changes)
        return v

    def colours(self, x, y, w, h, **changes):
        r = render.Recorder()
        r.draw(self.view(**changes))
        out = set()
        for j in range(y, y + h):
            for i in range(x, x + w):
                k = (j * 128 + i) * 2
                c = r.ssd.buffer[k] << 8 | r.ssd.buffer[k + 1]
                rgb = (c & 31) * 255 // 31, (c >> 5 & 63) * 255 // 63, (c >> 11) * 255 // 31
                if rgb != (0, 0, 0):
                    out.add(tuple(n > 128 for n in rgb) if max(rgb) > 128 else "dark")
        return out

    def test_driven_value_is_green(self):
        green, white = {(False, True, False)}, {(True, True, True)}
        f, t = (20, 37, 100, 40), (20, 17, 100, 20)
        self.assertEqual((self.colours(*f), self.colours(*t)), (green, white))
        self.assertEqual((self.colours(*f, drive="t"), self.colours(*t, drive="t")), (white, green))
        cine = {"angle": "180", "fps": "24"}
        for drive in ("angle", "fps"):
            self.assertEqual(self.colours(*t, drive=drive, **cine), green | white)

    def test_marks(self):
        yellow, red = {(True, True, False)}, {(True, False, False)}
        self.assertEqual(self.colours(60, 0, 27, 17), set())
        self.assertEqual(self.colours(60, 0, 27, 17, busy=True), yellow)
        self.assertEqual(self.colours(95, 111, 33, 17), yellow)               # ISO value
        self.assertEqual(self.colours(20, 17, 100, 20, status="LOW", t=""), red)
        self.assertEqual(self.colours(100, 94, 28, 17, iso_on=True), red)
        self.assertEqual(self.colours(100, 94, 28, 17), {"dark"})


if __name__ == "__main__":
    unittest.main()
