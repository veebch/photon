# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Photon contributors
"""Pages, menu, MATCH and saving, with a fake meter."""

import json
import os
import tempfile
import unittest

from photon.inputs import HOLD, ISO, ISO_HOLD, MEASURE, MEASURE_HOLD, PUSH, TURN
from photon.options import Options
from photon.settings import Store, checked
from photon.state import App


class FakeResult:
    def __init__(self, tag, status, lux, cct):
        self.tag, self.status, self.lux, self.cct = tag, status, lux, cct
        self.counts = self.step = None


class FakeMeter:
    def __init__(self):
        self.missing = False
        self.present = True
        self.address = True     # False after a bus error, until the next search
        self.probes = 0
        self.accepted = 2
        self.running = None
        self.started = []
        self.ready = None

    def probe(self):
        self.probes += 1
        self.missing = not self.present
        self.address = self.present
        return self.present

    def lost(self):
        return not self.address

    def start(self, tag, now):
        self.running = tag
        self.started.append(tag)

    def cancel(self):
        self.running = None

    def give(self, status="OK", lux=None, cct=None, tag=None):
        self.ready = FakeResult(tag or self.running, status, lux, cct)

    def poll(self, now):
        r, self.ready = self.ready, None
        return r


class Case(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def app(self, dome="none", settings=None, reading=(27300, 5000), present=True):
        """A running app; settings are changes to the defaults."""
        folder = self.tmp.name + "/"
        if settings is None:
            try:
                os.remove(folder + "settings.json")
            except OSError:
                pass
        else:
            raw = checked({})
            cal = settings.pop("cal", {})
            raw.update(settings)
            for p in cal:
                raw["cal"][p].update(cal[p])
            with open(folder + "settings.json", "w") as f:
                json.dump(raw, f)
        opts = Options(None)
        opts.DOME = dome
        self.t = 0
        self.log = []
        self.meter = FakeMeter()
        self.meter.present = present
        self.a = App(opts, Store(folder), self.meter, 0, self.log.append)
        if reading and self.meter.running:
            self.read(*reading)
        return self.a

    def file(self):
        try:
            with open(self.tmp.name + "/settings.json") as f:
                return json.load(f)
        except OSError:
            return None

    def read(self, lux=27300, cct=5000, status="OK"):
        self.meter.give(status, lux, cct)
        self.go(5)

    def go(self, ms, step=None):
        end = self.t + ms
        while self.t < end:
            self.t = min(end, self.t + (step or ms))
            self.a.tick(self.t)

    def do(self, *events):
        """Events, or (TURN, n)."""
        for e in events:
            self.t += 1
            if isinstance(e, tuple):
                self.a.input(e[0], self.t, e[1])
            else:
                self.a.input(e, self.t)

    def goto(self, tab, row):
        """From a main page to a menu row."""
        self.do(HOLD)
        while self.a.view()["tab"] != tab:
            self.do(ISO)
        names = [r[0] for r in self.a.view()["rows"]]
        self.do((TURN, names.index(row) - self.a.row))

    def set(self, tab, row, n):
        """Change a menu row by n steps and close the menu."""
        self.goto(tab, row)
        self.do(PUSH, (TURN, n), PUSH, HOLD)

    def v(self, *keys):
        view = self.a.view()
        return view[keys[0]] if len(keys) == 1 else tuple(view[k] for k in keys)

    def top_row(self):
        """All texts that take turns in the top row."""
        out = set()
        for _ in range(3):
            out.add(self.v("warning"))
            self.go(1500)
        return out

    def snap(self):
        a = self.a
        return json.dumps([
            a.page, a.tab, a.row, a.pick, a.s, a.iso_adjust, a.cont, a.staged, a.yes, a.ask, a.step,
            getattr(a, "ref_ev", None), getattr(a, "ref_cct", None), a.held, len(self.meter.started),
        ])


class Table(Case):
    """Every cell of the table in R7.1, typed from the specification."""

    INCIDENT = {"none": "INC_BARE", "fixed": "INC_DOME", "removable": "INC_DOME"}

    def nothing(self, *events):
        for e in events:
            before = self.snap()
            self.do(e)
            self.assertEqual(self.snap(), before, e)

    def test_result(self):
        for dome in ("none", "fixed", "removable"):
            a = self.app(dome)
            self.do((TURN, 1))
            self.assertEqual((a.s["ap"], a.s["sh"]), ("9", "125"))
            self.do(ISO)
            self.assertTrue(self.v("iso_on"))
            self.do((TURN, 2))
            self.assertEqual((a.s["ap"], a.s["iso"]), ("9", 160))
            self.do(ISO)
            self.assertFalse(self.v("iso_on"))
            self.do(PUSH)
            self.assertEqual(a.s["priority"], "shutter")
            self.do(HOLD)
            self.assertEqual(self.v("page", "tab"), ("MENU", "MAIN"))

            a = self.app(dome)
            n = len(self.meter.started)
            self.do(MEASURE_HOLD)
            self.assertTrue(a.cont)
            self.do(MEASURE)
            self.assertFalse(a.cont)
            self.assertEqual(len(self.meter.started), n + 1)
            self.assertEqual(self.meter.running[0], self.INCIDENT[dome])
            self.do(MEASURE_HOLD, MEASURE_HOLD)
            self.assertFalse(a.cont)
            self.assertEqual(a.page, "RESULT")
            self.do(ISO_HOLD)
            self.assertEqual(a.page, "COLOR")

    def test_result_reflected(self):
        for dome, on in (("none", True), ("removable", True), ("removable", False)):
            a = self.app(dome, {"mode": "REFL", "dome_on": on})
            self.nothing(ISO_HOLD)
            n = len(self.meter.started)
            self.do(MEASURE)
            self.assertEqual(len(self.meter.started) - n, 0 if dome == "removable" and on else 1)
            self.do((TURN, 1))
            self.assertEqual(a.s["ap"], "9")

    def test_result_cine(self):
        for dome in ("none", "fixed", "removable"):
            a = self.app(dome, {"mode": "CINE.I"})
            self.do((TURN, 1))
            self.assertEqual((a.s["angle"], a.s["fps"]), (185, 24))
            self.do(PUSH, (TURN, 1))
            self.assertEqual((a.s["angle"], a.s["fps"], a.s["priority"]), (185, 25, "aperture"))

    def test_color(self):
        for dome in ("none", "fixed", "removable"):
            a = self.app(dome)
            self.do(ISO_HOLD)
            self.nothing((TURN, 1), PUSH, ISO)
            n = len(self.meter.started)
            self.do(MEASURE_HOLD)
            self.assertTrue(a.cont)
            self.do(MEASURE)
            self.assertEqual((a.cont, a.page, len(self.meter.started)), (False, "COLOR", n + 1))
            self.do(HOLD)
            self.assertEqual(a.page, "MENU")
            self.do(HOLD)
            self.assertEqual(a.page, "COLOR")
            self.do(ISO_HOLD)
            self.assertEqual(a.page, "RESULT")

    def test_menu(self):
        for dome in ("none", "fixed", "removable"):
            a = self.app(dome)
            self.do(MEASURE_HOLD, HOLD)
            self.do((TURN, 1))
            self.assertEqual(a.row, 1)
            self.nothing(MEASURE_HOLD, ISO_HOLD)
            self.do((TURN, 50))
            self.assertEqual(a.row, len(a.rows()) - 1)
            self.do(PUSH)
            self.assertEqual(a.page, "EDIT")
            self.do(PUSH, ISO)
            self.assertEqual(self.v("page", "tab"), ("MENU", "SETUP"))
            self.nothing(PUSH)                       # VERSION is read-only
            self.do((TURN, 5), PUSH)
            self.assertEqual((a.page, a.ask, a.yes), ("ASK", "reset", False))
            self.do(PUSH)
            self.assertEqual(self.v("page", "tab"), ("MENU", "SETUP"))
            self.do(ISO)
            self.assertEqual(self.v("tab"), "CAL")
            self.nothing(PUSH)                       # profile is read-only
            self.do((TURN, 3), PUSH)
            self.assertEqual(a.page, "MATCH")
            self.do(HOLD, ISO)
            self.assertEqual(self.v("page", "tab"), ("MENU", "MAIN"))
            self.assertTrue(a.cont)
            self.do(HOLD)
            self.assertEqual((a.page, a.cont), ("RESULT", True))
            self.do(HOLD)
            n = len(self.meter.started)
            self.do(MEASURE)
            self.assertEqual((a.page, a.cont, len(self.meter.started)), ("RESULT", False, n + 1))

    def test_edit(self):
        for dome in ("none", "fixed", "removable"):
            for last, page, tab, starts in (
                (PUSH, "MENU", "MAIN", 0), (HOLD, "RESULT", None, 0),
                (MEASURE, "RESULT", None, 1), (ISO, "MENU", "SETUP", 0),
            ):
                a = self.app(dome)
                self.do(MEASURE_HOLD)
                self.goto("MAIN", "STOPS")
                self.do(PUSH, (TURN, 1))
                self.nothing(MEASURE_HOLD, ISO_HOLD)
                self.assertEqual(a.s["stops"], "THIRD")   # not before it is finished
                n = len(self.meter.started)
                self.do(last)
                self.assertEqual(a.s["stops"], "WHOLE")
                self.assertEqual((a.page, len(self.meter.started) - n), (page, starts))
                self.assertEqual(a.cont, last != MEASURE)
                if tab:
                    self.assertEqual(self.v("tab"), tab)

    def match(self, dome="none", settings=None, lux=1000, cct=5000):
        a = self.app(dome, settings)
        self.goto("CAL", "MATCH")
        self.do(PUSH)
        for _ in range(4):
            self.read(lux, cct)
        return a

    def test_match(self):
        for dome in ("none", "fixed", "removable"):
            a = self.match(dome)
            start = a.ref_ev
            self.nothing(MEASURE_HOLD, ISO, ISO_HOLD)
            self.do((TURN, 3))
            self.assertEqual((a.step, a.ref_ev), (1, start + 3))
            self.do(PUSH)
            self.assertEqual(self.v("title", "value"), ("Ref. CCT", "SKIP"))
            self.nothing(MEASURE_HOLD, ISO, ISO_HOLD)
            self.do(PUSH)
            self.assertEqual(self.v("page", "tab"), ("MENU", "CAL"))
            self.assertTrue(a.staged["calibrated"])
            for cancel in (HOLD, MEASURE):
                for reach in (0, 4):
                    a = self.app(dome)
                    self.goto("CAL", "MATCH")
                    self.do(PUSH)
                    for _ in range(reach):
                        self.read()
                    n = len(self.meter.started)
                    self.do(cancel)
                    self.assertEqual((a.page, a.staged, self.meter.running), ("MENU", None, None))
                    self.assertEqual(len(self.meter.started), n)

    def test_match_ignores_the_knob_while_measuring(self):
        self.app()
        self.goto("CAL", "MATCH")
        self.do(PUSH)
        self.nothing((TURN, 1), PUSH, MEASURE_HOLD, ISO, ISO_HOLD)

    def test_save_question(self):
        for dome in ("none", "fixed", "removable"):
            for leave, page, tab, starts in ((HOLD, "RESULT", None, 0), (MEASURE, "RESULT", None, 1), (ISO, "MENU", "MAIN", 0)):
                for yes in (True, False):
                    a = self.app(dome)
                    profile = self.INCIDENT[dome]
                    old = a.s["cal"][profile]["ev"]
                    self.goto("CAL", "EV offset")
                    self.do(PUSH, (TURN, 2), PUSH)
                    n = len(self.meter.started)
                    self.do(leave)
                    self.assertEqual((a.page, a.ask, a.yes), ("ASK", "save", True))
                    self.nothing(HOLD, MEASURE, MEASURE_HOLD, ISO, ISO_HOLD)
                    self.assertEqual(len(self.meter.started), n)
                    if not yes:
                        self.do((TURN, 1))
                        self.assertFalse(a.yes)
                    self.do(PUSH)
                    self.assertEqual((a.page, len(self.meter.started) - n), (page, starts))
                    if tab:
                        self.assertEqual(self.v("tab"), tab)
                    self.assertIsNone(a.staged)
                    self.assertAlmostEqual(a.s["cal"][profile]["ev"], old + (0.2 if yes else 0))
                    self.assertEqual(a.s["cal"][profile]["calibrated"], yes)

    def test_reset_question(self):
        for dome in ("none", "fixed", "removable"):
            a = self.app(dome, {"iso": 400, "dome_on": True, "mode": "CINE.I", "last_on": True,
                                "cal": {"INC_DOME": {"ev": 2.0, "calibrated": True}}})
            self.goto("SETUP", "RESET")
            self.do(PUSH)
            self.assertFalse(a.yes)
            self.nothing(HOLD, MEASURE, MEASURE_HOLD, ISO, ISO_HOLD)
            self.do(PUSH)
            self.assertEqual(a.s["iso"], 400)
            self.do(PUSH, (TURN, 1), PUSH, HOLD)
            want = checked({"cal": {"INC_DOME": {"ev": 2.0, "mired": 0, "calibrated": True}}})
            self.assertEqual((a.s, self.file()), (want, want))

    def test_reset_keeps_dome_on(self):
        self.app("removable", {"dome_on": False, "mode": "REFL"})
        self.do(ISO)
        self.goto("SETUP", "RESET")
        self.do(PUSH, (TURN, 1), PUSH)
        self.assertEqual((self.a.s["dome_on"], self.a.s["mode"], self.a.held), (False, "INCI", None))
        self.assertFalse(self.a.iso_adjust)

    def screen_off(self):
        self.go(60000)
        self.assertTrue(self.a.asleep)

    def test_screen_off_and_first_input_only_wakes(self):
        def result(dome):
            self.app(dome)

        def color(dome):
            self.app(dome)
            self.do(ISO_HOLD)

        def menu(dome):
            self.app(dome)
            self.goto("MAIN", "ISO")

        def edit(dome):
            menu(dome)
            self.do(PUSH, (TURN, 1))

        def ask(dome):
            self.app(dome)
            self.goto("CAL", "EV offset")
            self.do(PUSH, (TURN, 1), PUSH, HOLD)

        def reset(dome):
            self.app(dome)
            self.goto("SETUP", "RESET")
            self.do(PUSH)

        for dome in ("none", "fixed", "removable"):
            for make in (result, color, menu, edit, ask, reset, self.match):
                for event in ((TURN, 1), PUSH, HOLD, MEASURE, MEASURE_HOLD, ISO, ISO_HOLD):
                    make(dome)
                    before = self.snap()
                    self.screen_off()
                    self.do(event)
                    self.assertFalse(self.a.asleep)
                    self.assertEqual(self.snap(), before)

    def test_match_measuring_keeps_the_screen_on(self):
        self.app()
        self.goto("CAL", "MATCH")
        self.do(PUSH)
        self.go(100000)
        self.assertFalse(self.a.asleep)
        for _ in range(4):
            self.read()
        self.assertFalse(self.a.asleep)
        self.screen_off()


class Leaving(Case):
    def test_edit_in_cal_asks_before_every_exit(self):
        for event, page, starts in ((HOLD, "RESULT", 0), (MEASURE, "RESULT", 1), (ISO, "MENU", 0)):
            a = self.app()
            self.goto("CAL", "EV offset")
            self.do(PUSH, (TURN, 1))
            n = len(self.meter.started)
            self.do(event)
            self.assertEqual((a.page, a.ask), ("ASK", "save"))
            self.do(PUSH)
            self.assertEqual((a.page, len(self.meter.started) - n), (page, starts))
            self.assertAlmostEqual(a.s["cal"]["INC_BARE"]["ev"], 0.1)

    def test_color_page_with_a_reflected_mode(self):
        a = self.app()
        self.do(ISO_HOLD)
        self.set("MAIN", "MODE", 1)
        self.assertEqual((a.s["mode"], a.page), ("REFL", "RESULT"))
        self.do((TURN, 0))
        self.set("MAIN", "MODE", -1)
        self.assertEqual(a.page, "RESULT")


class Behaviour(Case):
    """B-STATE and B-STEP."""

    def test_iso_adjust_stops_at_the_ends(self):
        for iso, n in ((1024000, 1), (0.5, -1)):
            a = self.app(settings={"iso": iso})
            self.do(ISO, (TURN, n))
            self.assertEqual(a.s["iso"], iso)

    def swap(self, ev, **settings):
        settings.update({"stops": "W+F", "sh": "125", "ap": "2.8", "priority": "shutter"})
        self.app(settings=settings, reading=(2.5 * 2 ** ev, 5000))

    def test_swap_from_lim(self):
        self.swap(-1.585)
        self.assertEqual(self.v("f", "t"), ("LIM.", "1/125"))
        self.do(PUSH)
        self.assertEqual(self.v("f", "f_digit", "t", "t_digit", "drive"), ("0.7", "", "2s", "4", "f"))

    def test_swap(self):
        self.swap(13.415)
        self.assertEqual(self.v("f", "f_digit"), ("8", "4"))
        self.do(PUSH)
        self.assertEqual(self.v("f", "f_digit", "t", "t_digit", "drive"), ("8", "", "1/125", "4", "f"))

    def test_convert_stops(self):
        a = self.app(settings={"stops": "HALF", "sh": "90", "ap": "9.5", "mode": "CINE.I"})
        self.set("MAIN", "STOPS", -2)
        self.assertEqual((a.s["stops"], a.s["sh"], a.s["ap"]), ("WHOLE", "125", "11"))

    def test_swap_before_the_first_reading(self):
        a = self.app(settings={"priority": "aperture", "ap": "5.6", "sh": "60"}, reading=None)
        self.assertEqual(self.v("f", "t", "ev", "drive", "busy"), ("5.6", "--", "--", "f", True))
        self.do(PUSH)
        self.assertEqual(self.v("f", "t", "ev", "drive"), ("--", "1/60", "--", "t"))
        self.assertEqual((a.s["ap"], a.s["sh"]), ("5.6", "60"))

    def test_mode_change_discards_a_running_reading(self):
        a = self.app(reading=None)
        tag = self.meter.running
        self.set("MAIN", "MODE", 1)
        self.meter.give(lux=1000, cct=5000, tag=tag)
        self.go(5)
        self.assertEqual((a.held, self.v("mode", "f", "t", "ev")), (None, ("REFL", "8", "--", "--")))

    def test_dome_change_discards_a_running_reading(self):
        a = self.app("removable", reading=None)
        tag = self.meter.running
        self.set("MAIN", "DOME", 1)
        self.meter.give(lux=1000, cct=5000, tag=tag)
        self.go(5)
        self.assertEqual((a.held, self.v("dome", "ev")), (None, ("BARE", "--")))

    def test_match_start_and_cancel_discard_a_running_reading(self):
        a = self.app()
        self.do(MEASURE)
        tag = self.meter.running
        self.goto("CAL", "MATCH")
        self.do(PUSH)
        self.meter.give(lux=5, cct=5000, tag=tag)
        self.go(5)
        self.assertEqual((a.count, a.held[1]), (0, 27300))
        tag = self.meter.running
        self.do(HOLD)
        self.meter.give(lux=5, cct=5000, tag=tag)
        self.go(5)
        self.assertEqual((a.page, a.held[1]), ("MENU", 27300))

    def test_inci_and_cine_share_readings(self):
        self.app()
        self.set("MAIN", "MODE", 2)
        self.assertEqual(self.v("mode", "f", "ev"), ("CINE.I", "14", "13.4"))
        self.set("MAIN", "MODE", 1)
        self.assertEqual(self.v("mode", "f", "ev"), ("CINE.R", "--", "--"))

    def test_staged_offset_is_not_stored(self):
        a = self.app()
        self.do((TURN, 1))
        self.goto("CAL", "EV offset")
        self.do(PUSH, (TURN, 5), PUSH)
        self.assertEqual(self.v("rows")[1], ("EV offset", "+0.5*"))
        self.go(10000, 100)
        self.assertEqual(self.file()["ap"], "9")
        self.assertEqual(self.file()["cal"]["INC_BARE"]["ev"], 0)
        self.do(HOLD, (TURN, 1), PUSH)
        self.assertEqual(a.s["cal"]["INC_BARE"], {"ev": 0.0, "mired": 0, "calibrated": False})
        self.assertEqual(self.file()["cal"]["INC_BARE"]["ev"], 0)
        self.assertEqual(self.v("ev"), "13.4")

    def test_match_with_skip_keeps_the_trim(self):
        a = self.app(settings={"cal": {"INC_BARE": {"mired": 15}}})
        self.goto("CAL", "MATCH")
        self.do(PUSH)
        for _ in range(4):
            self.read(1000)
        self.do(PUSH, PUSH, HOLD, PUSH)
        self.assertEqual(a.s["cal"]["INC_BARE"], {"ev": 0.0, "mired": 15, "calibrated": True})

    def test_confirming_an_unchanged_offset_calibrates(self):
        self.app()
        self.assertEqual(self.v("cal"), "CAL?")
        self.goto("CAL", "EV offset")
        self.do(PUSH, PUSH, HOLD, PUSH)
        self.assertEqual(self.v("cal"), "")
        self.assertTrue(self.file()["cal"]["INC_BARE"]["calibrated"])

    def test_the_cct_trim_alone_does_not(self):
        a = self.app()
        self.goto("CAL", "CCT trim")
        self.do(PUSH, (TURN, 3), PUSH, HOLD, PUSH)
        self.assertEqual((self.v("cal"), a.s["cal"]["INC_BARE"]["mired"]), ("CAL?", 15))

    def test_old_iso_file(self):
        for text, iso in (("18", 100), ("28", 1000), ("99", 100)):
            with open(self.tmp.name + "/lastisoindex.txt", "w") as f:
                f.write(text)
            self.app()
            self.assertEqual(self.v("iso"), str(iso))
            self.go(3000)
            self.assertEqual(self.file()["iso"] if text != "99" else 100, iso)

    def test_driven_values_stop_at_the_ends(self):
        for settings, n, key, want in (
            ({"stops": "WHOLE", "priority": "shutter"}, 1, "t", "1/250"),
            ({"stops": "WHOLE", "priority": "shutter"}, -1, "t", "1/60"),
            ({"stops": "WHOLE", "priority": "shutter", "sh": "8k"}, 1, "t", "1/8k"),
            ({"stops": "HALF", "ap": "1k"}, 1, "f", "1k"),
            ({"stops": "HALF", "ap": "0.7"}, -1, "f", "0.7"),
            ({"mode": "CINE.I"}, 1, "angle", "185"), ({"mode": "CINE.I"}, -1, "angle", "175"),
            ({"mode": "CINE.I", "cine_drive": "fps"}, 1, "fps", "25"),
            ({"mode": "CINE.I", "cine_drive": "fps"}, -1, "fps", "23.976"),
        ):
            self.app(settings=dict(settings))
            self.do((TURN, n))
            self.assertEqual(self.v(key), want)
            if want in ("1/8k", "1k", "0.7"):
                self.do((TURN, n), (TURN, n * 9))
                self.assertEqual(self.v(key), want)

    def test_menu_iso_wraps(self):
        for iso, n, want in ((1024000, 1, 0.5), (0.5, -1, 1024000)):
            a = self.app(settings={"iso": iso})
            self.set("MAIN", "ISO", n)
            self.assertEqual(a.s["iso"], want)

    def test_priority_row_swaps_like_the_knob(self):
        for settings, values in (
            ({"stops": "W+F"}, ("8", "125", "shutter")), ({"mode": "CINE.I"}, ("8", "125", "aperture")),
        ):
            a = self.app(settings=settings)
            self.set("MAIN", "PRIO", 1)
            self.assertEqual((a.s["ap"], a.s["sh"], a.s["priority"]), values)
            self.assertEqual(a.s["cine_drive"], "fps" if "mode" in settings else "angle")
        # The solved value becomes the driven one: f/5.6 at EV 13.4 is 1/250
        a = self.app(settings={"stops": "WHOLE", "ap": "5.6"})
        self.set("MAIN", "PRIO", 1)
        self.assertEqual((a.s["sh"], a.s["priority"]), ("250", "shutter"))

    def test_power_off_texts(self):
        self.app()
        self.goto("SETUP", "P.OFF")
        self.do(PUSH)
        seen = []
        for _ in range(7):
            seen.append(self.v("rows")[1][1])
            self.do((TURN, 1))
        self.assertEqual(seen, ["1m", "5m", "15m", "30m", "NEVER", "10s", "30s"])

    def test_menu_calibration_does_not_wrap(self):
        self.app(settings={"cal": {"INC_BARE": {"ev": 6.0, "mired": -100}}})
        self.goto("CAL", "EV offset")
        self.do(PUSH, (TURN, 1))
        self.assertEqual(self.v("rows")[1][1], "+6.0")
        self.do(PUSH, (TURN, 1), PUSH, (TURN, -1))
        self.assertEqual(self.v("rows")[2][1], "-100")

    def test_cine_limit_is_not_sticky(self):
        self.app(settings={"mode": "CINE.I", "stops": "WHOLE"}, reading=(2.5 * 2 ** 30, 5000))
        self.assertEqual(self.v("f"), "LIM.")
        self.do(MEASURE)
        self.read(2.5 * 2 ** 8)
        self.assertEqual(self.v("f"), "2")


class Dome(Case):
    def test_modes_and_rows(self):
        for dome, modes, row in (("none", 4, False), ("fixed", 2, False), ("removable", 4, True)):
            a = self.app(dome)
            self.assertEqual(len(a.modes()), modes)
            self.assertEqual("DOME" in a.rows(), row)
        a = self.app("fixed", {"mode": "CINE.R"})
        self.assertEqual(a.s["mode"], "INCI")

    def test_reflected_with_the_dome_on(self):
        a = self.app("removable", {"mode": "REFL"})
        self.assertEqual(self.meter.started, [])
        self.assertEqual(self.v("message", "ev", "t", "dome"), (("REMOVE", "DOME"), "", "", "DOME"))
        self.do(MEASURE_HOLD)
        self.go(5000, 50)
        self.assertEqual(self.meter.started, [])
        self.goto("CAL", "MATCH")
        self.assertEqual(self.v("message"), "REMOVE DOME")
        for row in range(3):
            self.do((TURN, row - a.row), PUSH)
            self.assertEqual(a.page, "MENU")
        self.do(HOLD, HOLD, (TURN, 1), PUSH, (TURN, 1), PUSH, HOLD)
        self.assertEqual(self.v("message", "ev", "dome"), (None, "--", "BARE"))
        self.go(5)
        self.assertEqual(self.meter.running[0], "REFL_BARE")

    def test_profile_change_clears_reading_and_last(self):
        a = self.app("removable", {"last_on": True})
        self.go(4000, 100)
        self.assertEqual(self.file()["last"]["lux"], 27300)
        self.set("MAIN", "DOME", 1)
        self.assertEqual((a.held, a.good, self.file()["last"]), (None, None, None))
        self.app("removable", {"last_on": True, "last": {
            "mode": "INCI", "profile": "INC_DOME", "lux": 100, "cct": None}})
        self.assertEqual(self.v("last"), "LAST")
        self.set("MAIN", "DOME", 1)
        self.assertEqual(self.v("last"), "")

    def test_dome_marks(self):
        self.app("removable")
        self.assertEqual(self.v("dome"), "DOME")
        self.do(ISO_HOLD)
        self.assertEqual(self.v("dome"), "DOME")
        for dome in ("none", "fixed"):
            self.app(dome)
            self.assertEqual(self.v("dome"), "")

    def test_reflected_has_no_cct_trim(self):
        a = self.app(settings={"mode": "REFL"}, reading=(100, 5000))
        self.assertEqual(self.v("ev"), "7.9")
        self.goto("CAL", "MATCH")
        self.assertEqual(a.rows(), ("PROFILE", "EV offset", "MATCH"))
        self.do(PUSH)
        for _ in range(4):
            self.read(100)
        self.do((TURN, 75 - a.ref_ev), PUSH)
        self.assertEqual((a.page, a.staged), ("MENU", {"ev": -0.5, "calibrated": True}))


class Match(Case):
    def start(self, lux, cct, **cal):
        a = self.app(settings={"cal": {"INC_BARE": cal}})
        self.goto("CAL", "MATCH")
        self.do(PUSH)
        for k in (0.9, 1.1, 1.0, 1.0):
            self.read(lux * k, cct)
        return a

    def test_offset_and_trim(self):
        a = self.start(1000, 4079)
        self.assertEqual(self.v("value"), "8.6")
        self.do((TURN, 16), PUSH, (TURN, 1))
        self.assertEqual(self.v("value"), "4100K")
        self.do((TURN, 8), PUSH)
        self.assertEqual(a.staged, {"ev": 1.6, "mired": -25, "calibrated": True})
        self.assertEqual(self.v("rows")[1:3], [("EV offset", "+1.6*"), ("CCT trim", "-25*")])
        self.do(HOLD, PUSH)
        self.assertEqual(self.file()["cal"]["INC_BARE"], {"ev": 1.6, "mired": -25, "calibrated": True})

    def test_start_uses_the_present_calibration(self):
        a = self.start(1000, 5000, ev=1.0, mired=50)
        self.assertEqual(self.v("value"), "9.6")
        self.do(PUSH, (TURN, -1))
        self.assertEqual(self.v("value"), "4000K")
        self.do(PUSH)
        self.assertEqual(a.staged, {"ev": 1.0, "mired": 50, "calibrated": True})

    def test_first_turn_with_several_steps(self):
        a = self.start(1000, 5000)
        self.do(PUSH, (TURN, 3))
        self.assertEqual(a.ref_cct, 5100)

    def test_red_and_blue_start(self):
        for cct, want in ((1500, 2000), (15000, 10000)):
            a = self.start(1000, cct)
            self.do(PUSH, (TURN, 1))
            self.assertEqual(a.ref_cct, want)

    def test_out_of_range_keeps_both(self):
        for ev, cct in ((150, 5000), (100, 10000)):
            a = self.start(1000, 3000, ev=0.5, mired=10)
            self.do((TURN, ev - a.ref_ev), PUSH, (TURN, 1), (TURN, (cct - 3000) // 50), PUSH)
            self.assertEqual((a.step, a.staged), (3, None))
            self.assertEqual(self.v("lines")[1], "OF RANGE")
            self.do(PUSH, HOLD)
            self.assertEqual((a.page, a.s["cal"]["INC_BARE"]["ev"]), ("RESULT", 0.5))

    def test_bad_status_is_shown_until_the_next_input(self):
        for event in ((TURN, 1), PUSH, HOLD, MEASURE, ISO):
            a = self.app()
            self.goto("CAL", "MATCH")
            self.do(PUSH)
            self.read()
            self.read(None, None, "OVER")
            self.assertEqual(self.v("lines"), ("OVER",))
            self.do(event)
            self.assertEqual((a.page, a.staged, a.held[1]), ("MENU", None, 27300))

    def test_without_cct_the_cct_step_is_left_out(self):
        a = self.start(1000, None)
        self.do(PUSH)
        self.assertEqual((a.page, a.staged), ("MENU", {"ev": 0.0, "calibrated": True}))


class Statuses(Case):
    def test_blank_values(self):
        for status in ("OVER", "LOW", "ERROR"):
            for prio, solved, driven in (("aperture", "t", "f"), ("shutter", "f", "t")):
                self.app(settings={"priority": prio})
                self.do(MEASURE)
                self.read(None, None, status)
                self.assertEqual(self.v("status", solved, "ev"), (status, "", ""))
                self.assertNotEqual(self.v(driven), "")
                self.do(ISO_HOLD)
                self.assertEqual(self.v("status", "cct", "light", "shift"), (status, "", "", ""))

    def test_previous_result_stays_while_measuring(self):
        self.app()
        self.do(MEASURE)
        self.assertEqual(self.v("busy", "ev"), (True, "13.4"))

    def test_missing_sensor_at_boot(self):
        a = self.app(present=False)
        self.assertEqual(self.v("message"), ("NO", "SENSOR"))
        self.do(HOLD)
        self.assertEqual(a.page, "MENU")
        self.do(HOLD)
        self.go(10000, 100)
        self.assertEqual(self.meter.started, [])
        self.meter.present = True
        self.go(2100, 100)
        self.assertEqual((self.v("message"), len(self.meter.started)), (None, 1))

    def lose_sensor(self):
        """A reading ends with a bus error, the sensor stays away."""
        self.meter.present = self.meter.address = False
        self.read(None, None, "ERROR")

    def test_sensor_lost_in_use_is_searched_for(self):
        self.app()
        self.do(MEASURE)
        self.lose_sensor()
        self.assertEqual(self.v("status", "message"), ("ERROR", None))
        self.go(1900, 100)
        self.assertEqual(self.v("message"), None)
        probes = self.meter.probes
        self.go(200, 100)
        self.assertEqual(self.v("message"), ("NO", "SENSOR"))
        self.go(10000, 50)
        self.assertEqual(self.meter.probes - probes, 6)      # every 2 s, not more
        self.meter.present = True
        n = len(self.meter.started)
        self.go(2100, 100)
        self.assertEqual((self.v("message"), len(self.meter.started)), (None, n + 1))

    def test_sensor_found_during_match_gives_the_reading_afterwards(self):
        a = self.app(present=False)
        self.goto("CAL", "MATCH")
        self.do(PUSH)
        self.read(None, None, "ERROR")
        self.meter.present = True
        self.go(4000, 100)
        self.assertEqual((a.page, len(self.meter.started)), ("MATCH", 1))
        self.do(MEASURE)                 # to MENU, no reading
        self.go(3000, 100)
        self.assertEqual((a.page, len(self.meter.started)), ("MENU", 1))
        self.do(HOLD)
        self.go(5)
        self.assertEqual(self.meter.running[1], "normal")

    def test_held_reading_stays_visible_without_a_sensor(self):
        a = self.app()
        self.goto("CAL", "MATCH")
        self.do(PUSH)
        self.lose_sensor()
        self.go(2100, 100)
        self.do(PUSH, HOLD)
        self.assertEqual(self.v("message", "t"), (None, "1/160"))
        self.assertEqual(self.top_row(), {"NO SENSOR", ""})
        a.store.failed = True
        self.assertEqual(self.top_row(), {"NO SENSOR", "NOT SAVED", ""})
        a.dirty = False
        self.go(1500)
        self.assertTrue(a.dirty)
        self.do(PUSH)
        self.assertEqual((a.s["sh"], self.v("t")), ("160", "1/160"))

    def test_color_page(self):
        self.app(settings={"film": 3200, "units": "FC", "filter": "LIGHT"}, reading=(27300, 5600))
        self.do(ISO_HOLD)
        self.assertEqual(self.v("cct", "light", "shift"), ("5600K", "2.5k", "7/8 CTO"))
        for cct, word in ((1900, "RED"), (10000, "BLUE"), (None, "")):
            self.do(MEASURE)
            self.read(1000, cct)
            self.assertEqual(self.v("cct", "shift"), (word, ""))

    def test_marks(self):
        self.app(settings={"exc_thirds": -8, "nd": 5})
        self.assertEqual(self.v("comp", "nd"), ("-2.7", "ND1.5"))
        self.app(settings={})
        self.assertEqual(self.v("comp", "nd"), ("", ""))

    def test_raw_log(self):
        self.app()
        self.set("SETUP", "RAW LOG", 1)
        self.do(MEASURE)
        self.read(1000, 5000)
        self.do(MEASURE)
        self.read(None, None, "LOW")
        self.assertEqual(self.log[0].count(","), 12)
        self.assertTrue(self.log[1].startswith("OK,INC_BARE,"))
        self.assertTrue(self.log[1].endswith("1000.00,5000,8.644,8.644"))
        self.assertEqual([line.count(",") for line in self.log], [12, 12, 12])


class Time(Case):
    def test_continuous(self):
        a = self.app()
        self.do(MEASURE_HOLD)
        self.assertEqual(self.v("cont", "busy"), (True, False))
        self.go(604 - self.t, 1)         # the boot reading ended at 5 ms
        self.assertFalse(self.v("busy"))
        self.go(1)
        self.assertEqual((self.v("cont", "busy"), self.t), ((True, True), 605))
        self.assertEqual(len(self.meter.started), 2)
        self.read()
        t = self.t
        self.go(599, 1)
        self.assertEqual(len(self.meter.started), 2)
        self.go(1)
        self.assertEqual((len(self.meter.started), self.t - t), (3, 600))
        self.read()
        self.do(HOLD)
        self.go(5000, 50)
        self.assertEqual(len(self.meter.started), 3)
        self.do(HOLD)
        self.go(5)
        self.assertEqual(len(self.meter.started), 4)
        self.assertTrue(a.cont)

    def run_continuous(self, ms):
        end = self.t + ms
        while self.t < end:
            self.go(200)
            if self.meter.running and self.a.running:
                self.read()

    def test_continuous_limit_and_idle(self):
        a = self.app(settings={"poff_s": 10})
        self.do(MEASURE_HOLD)
        self.run_continuous(899000)
        self.assertEqual((a.cont, a.asleep), (True, False))
        self.run_continuous(1500)
        self.assertEqual((a.cont, a.asleep), (False, False))
        self.go(10000, 100)
        self.assertTrue(a.asleep)

    def test_paused_continuous_lets_the_screen_go_off(self):
        a = self.app(settings={"poff_s": 10})
        self.do(MEASURE_HOLD, HOLD)
        self.go(11000, 100)
        self.assertTrue(a.asleep)
        n = len(self.meter.started)
        self.go(5000, 100)
        self.assertEqual(len(self.meter.started), n)

    def test_never_off(self):
        a = self.app(settings={"poff_s": 0})
        self.go(10 ** 7, 10 ** 5)
        self.assertFalse(a.asleep)

    def test_every_input_restarts_the_idle_time(self):
        a = self.app()
        for event in ((TURN, 1), PUSH, ISO, HOLD, (TURN, 1), PUSH, (TURN, 1), HOLD):
            self.go(59000)
            self.assertFalse(a.asleep)
            self.do(event)
        self.go(59000)
        a.touch(self.t)         # a button goes down
        self.go(59000)
        self.assertFalse(a.asleep)

    def test_autosave_after_three_seconds(self):
        self.app()
        self.do((TURN, 1))
        self.go(2900, 100)
        self.do((TURN, 1))
        self.go(2900, 100)
        self.assertIsNone(self.file())
        self.go(200, 100)
        self.assertEqual(self.file()["ap"], "10")

    def test_save_on_close_and_before_blanking(self):
        self.app(settings={"poff_s": 10})
        self.set("MAIN", "UNITS", 1)
        self.assertEqual(self.file()["units"], "FC")
        self.do((TURN, 1))
        self.go(10000)
        self.assertTrue(self.a.asleep)
        self.assertEqual(self.file()["ap"], "9")

    def test_no_file_without_a_change(self):
        self.app()
        self.do(HOLD, HOLD)
        self.go(70000, 1000)
        self.assertIsNone(self.file())

    def test_failed_save_is_shown_and_tried_at_the_next_change(self):
        a = self.app()
        os.mkdir(self.tmp.name + "/settings.tmp")
        self.do((TURN, 1))
        a.dirty = False
        self.go(3000)
        self.assertTrue(a.dirty)
        self.assertEqual(self.top_row(), {"NOT SAVED", ""})
        self.assertEqual(self.v("f"), "9")
        os.rmdir(self.tmp.name + "/settings.tmp")
        self.go(9000)
        self.assertIsNone(self.file())
        self.do((TURN, 1))
        a.dirty = False
        self.go(3000)
        self.assertTrue(a.dirty)         # NOT SAVED must leave the screen
        self.assertEqual(self.top_row(), {""})
        a.dirty = False
        self.go(5000, 100)
        self.assertFalse(a.dirty)
        self.assertEqual((self.file()["ap"], a.s["ap"]), ("10", "10"))

    def test_staged_calibration_survives_the_screen_off(self):
        a = self.app()
        self.goto("CAL", "EV offset")
        self.do(PUSH, (TURN, 4), PUSH, HOLD)
        self.go(60000)
        self.assertTrue(a.asleep)
        self.assertIsNone(self.file())
        self.do(PUSH)
        self.assertEqual((a.page, a.staged["ev"]), ("ASK", 0.4))
        self.do(PUSH)
        self.assertEqual(self.file()["cal"]["INC_BARE"]["ev"], 0.4)


class Last(Case):
    RECORD = {"mode": "INCI", "profile": "INC_BARE", "lux": 1000.0, "cct": 5000.0}

    def test_shown_at_boot_with_present_settings(self):
        self.app(settings={"last_on": True, "last": self.RECORD, "iso": 400})
        self.assertEqual(self.meter.started, [])
        self.assertEqual(self.v("last", "ev"), ("LAST", "10.6"))
        self.do(MEASURE)
        self.assertEqual(self.v("last"), "LAST")
        self.read()
        self.assertEqual(self.v("last"), "")

    def test_ignored(self):
        for changes in ({"last_on": False}, {"mode": "REFL"}, {"last": None}):
            settings = {"last_on": True, "last": self.RECORD}
            settings.update(changes)
            self.app(settings=settings, reading=None)
            self.assertEqual((self.v("last", "ev"), len(self.meter.started)), (("", "--"), 1))
        self.app("fixed", {"last_on": True, "last": self.RECORD}, reading=None)
        self.assertEqual(self.v("last"), "")
        self.app(settings={"last_on": True, "last": self.RECORD, "mode": "CINE.I"})
        self.assertEqual(self.v("last"), "LAST")

    def test_stored_at_most_every_ten_seconds(self):
        self.app(settings={"last_on": True}, reading=(100, 5000))
        writes = []
        save = self.a.store.save
        self.a.store.save = lambda s: (writes.append((self.t, s["last"]["lux"])), save(s))
        for lux in range(101, 140):
            self.do(MEASURE)
            self.read(lux)
            self.go(500, 50)
        self.go(12000, 50)
        self.assertEqual(self.file()["last"]["lux"], 139)
        for a, b in zip(writes, writes[1:]):
            self.assertTrue(b[0] - a[0] >= 9900, writes)

    def test_ten_second_limit_with_slow_readings(self):
        # One reading every 4 s: each could be saved after 3 s if there were no limit
        self.app(settings={"last_on": True}, reading=(100, 5000))
        seen = []
        for lux in range(101, 111):
            self.go(3900, 50)
            seen.append(self.file()["last"]["lux"])
            self.do(MEASURE)
            self.read(lux)
        # Stored at 0, 10.05, 20.05 and 30.05 s, in the file 3 s later
        self.assertEqual(seen, [100, 100, 100, 102, 102, 105, 105, 105, 107, 107])

    def test_nothing_is_stored_during_continuous(self):
        # A: LAST is switched on while continuous mode is paused by the menu
        a = self.app()
        self.do(MEASURE_HOLD)
        self.set("SETUP", "LAST", 1)
        self.go(5000, 100)
        self.assertEqual((a.cont, self.file()["last"]), (True, None))
        self.do(MEASURE_HOLD)
        self.go(4000, 100)
        self.assertEqual(self.file()["last"]["lux"], 27300)
        # B: a single reading is still waiting for the 10 s limit
        a = self.app(settings={"last_on": True}, reading=(100, 5000))
        self.go(4000, 100)
        self.do(MEASURE)
        self.read(200)
        self.do(MEASURE_HOLD)
        self.go(20000, 100)
        self.assertEqual(self.file()["last"]["lux"], 100)
        self.do(MEASURE_HOLD)
        self.go(4000, 100)
        self.assertEqual(self.file()["last"]["lux"], 200)

    def test_continuous_stores_only_at_its_end(self):
        for end in (MEASURE_HOLD, None):
            self.app(settings={"last_on": True}, reading=(100, 5000))
            self.go(4000, 100)
            self.do(MEASURE_HOLD)
            for lux in range(200, 260):
                self.go(700)
                self.read(lux)
            self.assertEqual(self.file()["last"]["lux"], 100)
            if end:
                self.do(end)
            else:
                self.go(900000)
            self.go(15000, 1000)
            self.assertEqual(self.file()["last"]["lux"], 259)

    def test_bad_readings_are_not_stored(self):
        self.app(settings={"last_on": True}, reading=(100, 5000))
        self.do(MEASURE)
        self.read(None, None, "OVER")
        self.go(20000, 100)
        self.assertEqual(self.file()["last"]["lux"], 100)

    def test_switching_on_and_off(self):
        a = self.app()
        self.set("SETUP", "LAST", 1)
        self.go(4000, 100)
        self.assertEqual(self.file()["last"]["lux"], 27300)
        self.set("SETUP", "LAST", 1)
        self.assertEqual((a.s["last_on"], self.file()["last"]), (False, None))


if __name__ == "__main__":
    unittest.main()
