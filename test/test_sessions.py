# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Photon contributors
"""Scripted sessions: main.py, real driver and drawing code, fake hardware.

Inputs are pin edges with times; the light is given as raw counts at 1x / 160 ms.
Expected screens and files were worked out by hand from the specification.
"""

import contextlib
import io
import json
import os
import sys
import tempfile
import unittest

import render  # noqa: F401  (paths and shims for the drawing code)
import utime
from session import ISO, MEASURE, Session
from world import world

MAIN = os.path.join(render.HERE, "..", "main.py")

# (1200, 1000, 300, 300) is B-SENSOR row 2: 836.80 lux, 3209 K, EV100 8.387
WARM = (1200, 1000, 300, 300)
# (600, 1000, 700, 40) is row 1: 887.20 lux, 7138 K, EV100 8.471
COOL = (600, 1000, 700, 40)


class Desk(unittest.TestCase):
    """An empty folder and virtual time for main.py."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.cwd = os.getcwd()
        os.chdir(self.tmp.name)
        self.time = sys.modules["time"]
        sys.modules["time"] = utime

    def tearDown(self):
        sys.modules["time"] = self.time
        os.chdir(self.cwd)
        self.tmp.cleanup()

    def file(self):
        with open("settings.json") as f:
            return json.load(f)

    def has(self, session, name, *texts):
        for text in texts:
            self.assertIn(text, session.shots[name], name)


class Sessions(Desk):
    def test_first_boot_and_a_reading(self):
        s = Session().light(*WARM)
        s.at(100).shot("start")
        s.at(1500).shot("first")
        s.light(*COOL).measure().wait(1000).shot("second")
        s.turn(-3).shot("f5.6")
        s.push().shot("shutter priority")
        s.press(ISO).turn(2).press(ISO).shot("iso 160")
        s.press(ISO, 700).shot("color")
        s.wait(4000)
        s.run(MAIN)
        self.has(s, "start", "INCI", "F/", "8", "--", "EV--", "CAL?", " iso ", "100")
        # EV 8.387, f/8 (AV 6): 3 * 8.387 = 25 -> index 25 - 18 + 37 = 44: 1/5
        self.has(s, "first", "EV8.3", "8", "1/5")
        self.has(s, "second", "EV8.4")
        # f/5.6 is one stop wider: 1/10
        self.has(s, "f5.6", "5.6", "1/10")
        self.has(s, "shutter priority", "1/10", "5.6")
        # ISO 160: EV 9.149, 27 - (47 - 37) + 4 = 21 -> f/7.1
        self.has(s, "iso 160", "160", "7.1", "EV9.1")
        # 7138 K rounds to 7150; 7150 - 5500 = 1650
        self.has(s, "color", "7150K", "887", "+1650K", "DIFF", "to 5500K")
        got = self.file()
        self.assertEqual((got["priority"], got["ap"], got["sh"], got["iso"]), ("shutter", "5.6", "10", 160))
        self.assertEqual(sorted(os.listdir(".")), ["settings.json"])

    def menu(self, s, tabs, rows):
        s.hold()
        for _ in range(tabs):
            s.press(ISO)
        return s.turn(rows) if rows else s

    def test_match_no_then_yes(self):
        s = Session().light(*WARM).at(1500)
        for name in ("no", "yes"):
            self.menu(s, 2, 3).push().wait(200).shot("measuring " + name)
            s.wait(2500).shot("ev " + name)
            s.turn(16).push().shot("skip " + name)
            s.push().shot("staged " + name)
            s.wait(5000).hold().shot("ask " + name)
            if name == "no":
                s.turn(1)
            s.push().shot("after " + name)
        s.run(MAIN)
        self.has(s, "measuring no", "Measuring", "3/4")   # 450 ms after the push, 160 ms each
        self.has(s, "ev no", "Ref. EV100", "8.4")
        self.has(s, "skip no", "Ref. CCT", "SKIP")
        self.has(s, "staged no", "EV offset", "+1.6*", "0")
        self.has(s, "ask no", "Save", "calibration?", " YES ", " NO ")
        self.has(s, "after no", "CAL?", "EV8.3")
        # 8.387 + 1.6 = 9.987
        self.has(s, "after yes", "EV9.9")
        self.assertNotIn("CAL?", s.shots["after yes"])
        self.assertEqual(self.file()["cal"]["INC_BARE"], {"ev": 1.6, "mired": 0, "calibrated": True})

    def test_match_answered_no_writes_nothing(self):
        s = Session().light(*WARM).at(1500)
        self.menu(s, 2, 3).push().wait(2700).turn(5).push().push().hold().turn(1).push()
        s.wait(5000).run(MAIN)
        self.assertEqual(os.listdir("."), [])

    def test_dome_and_mode(self):
        s = Session({"DOME": "removable"}).light(*WARM).at(1500).shot("dome on")
        self.menu(s, 0, 0).push().turn(1).push().hold().shot("refl")
        s.measure().wait(500).shot("still blocked")
        self.menu(s, 2, 0).shot("cal blocked").press(ISO)
        s.turn(1).push().turn(1).push().hold().shot("dome off")
        s.measure().wait(1000).shot("refl reading")
        self.menu(s, 0, 0).push().turn(-1).push().hold().shot("inci again")
        s.wait(4000).run(MAIN)
        # Default +1.5 for the dome: 8.387 + 1.5 = 9.887
        self.has(s, "dome on", "DOME", "EV9.8", "INCI")
        self.has(s, "refl", "REMOVE", "DOME", "REFL")
        self.has(s, "still blocked", "REMOVE")
        self.has(s, "cal blocked", "REMOVE DOME")
        self.has(s, "dome off", "BARE", "EV--")
        # log2(8 * 836.8 / pi) = 11.057
        self.has(s, "refl reading", "BARE", "EV11.0")
        self.has(s, "inci again", "INCI", "BARE", "EV--")
        got = self.file()
        self.assertEqual((got["mode"], got["dome_on"], got["last"]), ("INCI", False, None))

    def test_sleep_with_staged_calibration(self):
        s = Session().light(*WARM).at(1500)
        self.menu(s, 2, 1).push().turn(-3).push().shot("staged")
        s.wait(61000).shot("off").measure().shot("awake")
        s.wait(1000).hold().shot("ask").wait(61000).shot("off again")
        s.push().shot("ask again").push().wait(500).shot("done")
        s.run(MAIN)
        self.has(s, "staged", "-0.3*")
        self.assertIsNone(s.shots["off"])
        self.has(s, "awake", "CAL", "-0.3*")
        self.assertIsNone(s.shots["off again"])
        self.has(s, "ask", " YES ")
        self.assertEqual(s.shots["ask"], s.shots["ask again"])
        self.has(s, "done", "EV8.0")
        self.assertEqual(self.file()["cal"]["INC_BARE"], {"ev": -0.3, "mired": 0, "calibrated": True})

    def test_last_over_a_restart(self):
        s = Session().light(*WARM).at(1500)
        self.menu(s, 1, 3).push().turn(1).push().hold().wait(4000).run(MAIN)
        self.assertAlmostEqual(self.file()["last"]["lux"], 836.8, places=3)
        s = Session().light(*COOL).at(1500).shot("last").measure().wait(800).shot("new").run(MAIN)
        self.has(s, "last", "LAST", "EV8.3")
        self.has(s, "new", "EV8.4")
        self.assertNotIn("LAST", s.shots["new"])

    def test_sensor_plugged_in_late_and_pulled_out(self):
        s = Session().light(*WARM)
        s.at(0).add(lambda: setattr(world.sensor, "present", False))
        world.sensor.present = False
        s.at(1500).shot("missing").hold().shot("menu").hold()
        s.add(lambda: setattr(world.sensor, "present", True)).wait(3500).shot("found")
        s.add(lambda: setattr(world.sensor, "present", False)).measure().wait(200).shot("gone")
        s.wait(2500).shot("searching").add(lambda: setattr(world.sensor, "present", True))
        s.wait(3000).shot("back").run(MAIN)
        self.has(s, "missing", "NO", "SENSOR")
        self.has(s, "menu", "MAIN")
        self.has(s, "found", "EV8.3")
        self.has(s, "gone", "ERROR")
        self.has(s, "searching", "NO", "SENSOR")
        self.has(s, "back", "EV8.3")

    def test_slow_flash_does_not_disturb_a_reading(self):
        rename = os.rename

        def slow(a, b):
            rename(a, b)
            world.advance(400)
        os.rename = slow
        try:
            s = Session().light(*WARM).at(1500).light(*COOL)
            world.sensor.slow = 1.4
            self.menu(s, 0, 1).push().turn(2).push().measure().wait(1500).shot("after").run(MAIN)
        finally:
            os.rename = rename
        self.has(s, "after", "160", "EV9.1")

    def test_raw_log_lines(self):
        s = Session().light(*WARM).at(1500)
        self.menu(s, 1, 4).push().turn(1).push().hold().light(9000 / 16, 625, 250, 125).measure()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            s.wait(1000).run(MAIN)
        lines = out.getvalue().split()
        self.assertEqual(lines[0], "status,profile,R,G,B,C,gain,ms,S,lux,cct,ev100_uncal,ev")
        # B-SENSOR row 4: 493.19 lux, 4079 K, EV100 7.624
        self.assertEqual(lines[1:], ["OK,INC_BARE,9000,10000,4000,2000,16,160,16,493.19,4079,7.624,7.624"])

    def test_over_low_and_continuous(self):
        s = Session().light(60000, 70000, 60000, 60000).at(1500).shot("over")
        s.light(0.1, 0.2, 0.1, 0.1).measure().wait(3000).shot("low")
        s.light(*WARM).press(MEASURE, 700).wait(3000).shot("continuous")
        s.light(*COOL).wait(2000).shot("follows").press(MEASURE, 700).shot("ended").run(MAIN)
        self.has(s, "over", "OVER")
        self.has(s, "low", "LOW")
        for name in ("over", "low"):
            self.assertFalse([t for t in s.shots[name] if t[:2] == "EV"])
        self.has(s, "continuous", ">>", "EV8.3")
        self.has(s, "follows", ">>", "EV8.4")
        self.assertNotIn(">>", s.shots["ended"])

    def test_encoder_counts_while_the_program_is_busy(self):
        from drivers.ssd1351.ssd1351_16bit import SSD1351
        show = SSD1351.show

        def slow(ssd):
            show(ssd)
            world.advance(300)         # a slow display: 25 detents pass by
        SSD1351.show = slow
        try:
            s = Session().light(*WARM).at(2000).push().at(3000).turn(40).wait(2000).shot("end").run(MAIN)
        finally:
            SSD1351.show = show
        # Shutter priority from 1/5 (index 44): 32 steps to the end of the list
        self.has(s, "end", "1/8k")

    def test_battery_and_w_board(self):
        world.__init__()
        s = Session({"BOARD": "pico_w"}).light(*WARM)
        world.adc_raw = 26480         # 4.0 V: (4.0 - 2.8) / 1.4 = 86 %
        s.at(500).shot("ok").add(lambda: setattr(world, "adc_raw", 60000)).wait(11000).shot("hidden")
        s.run(MAIN)
        self.assertEqual([o[1:] for o in world.outputs], [(25, 1)])
        self.has(s, "ok", "86%")
        self.assertFalse([t for t in s.shots["hidden"] if t[-1:] == "%"])


if __name__ == "__main__":
    unittest.main()
