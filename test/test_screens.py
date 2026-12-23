# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Photon contributors
"""Layout of every page with every possible text.

`PHOTON_PNG=1 python3 -m unittest discover -s test` also rewrites docs/screens/.
"""

import os
import unittest

import test_state as st
from render import HERE, SSD1351, Recorder, problems

from photon import exposure as ex, screens, tables as tb
from photon.inputs import HOLD, ISO, ISO_HOLD, MEASURE, MEASURE_HOLD, PUSH, TURN

PNG = os.path.join(HERE, "..", "docs", "screens")


class Base(st.Case):
    @classmethod
    def setUpClass(cls):
        cls.r = Recorder()
        # Measuring text and recording is enough for the wide sweeps
        cls.fast = Recorder()
        cls.fast.writers = tuple(Quiet() for _ in range(3))
        cls.fast.ssd = Blind()

    def app(self, *args, **kw):
        a = super().app(*args, **kw)
        a.battery(4.2)
        return a

    def ok(self, view, recorder=None):
        r = recorder or self.fast
        r.draw(view)
        self.assertEqual(problems(r.items), [], view)
        return r

    def shot(self, name):
        r = self.ok(self.a.view(), self.r)
        if os.environ.get("PHOTON_PNG"):
            os.makedirs(PNG, exist_ok=True)
            r.png(os.path.join(PNG, name + ".png"))
        return r.texts()


class Quiet:
    def setcolor(self, *_):
        pass

    def printstring(self, _):
        pass


class Blind(SSD1351):
    def __init__(self):
        self.height = self.width = 128

    def fill(self, c):
        pass

    def fill_rect(self, *_):
        pass

    def show(self):
        pass


class Pages(Base):
    def test_result(self):
        self.app()
        texts = self.shot("result")
        for want in ("INCI", "100%", "T", "1/160", "F/", "8", "CAL?", " iso ", "EV13.4", "@", "100"):
            self.assertIn(want, texts)
        self.app(settings={"stops": "W+F", "priority": "shutter", "exc_thirds": 1, "nd": 5})
        self.shot("result_wf")
        self.app(settings={"mode": "CINE.I", "stops": "W+F", "angle": 172.8, "fps": 23.976})
        self.shot("cine")
        self.do(ISO, MEASURE)
        self.shot("cine_iso_adjust_busy")

    def test_first_boot(self):
        self.app(reading=None)
        self.assertIn("--", self.shot("before_first_reading"))

    def test_statuses(self):
        for status in ("OVER", "LOW", "ERROR"):
            for prio in ("aperture", "shutter"):
                self.app(settings={"priority": prio})
                self.do(MEASURE)
                self.read(None, None, status)
                self.assertIn(status, self.shot("status_" + status.lower()))
                self.do(ISO_HOLD)
                self.assertIn(status, self.shot("color_" + status.lower()))
        self.app(present=False)
        self.assertIn("SENSOR", self.shot("no_sensor"))
        self.app("removable", {"mode": "REFL"})
        self.assertIn("REMOVE", self.shot("remove_dome"))
        self.goto("CAL", "PROFILE")
        self.assertIn("REMOVE DOME", self.shot("cal_remove_dome"))

    def test_color(self):
        for kind in ("DIFF", "MIRED", "LENS", "LIGHT"):
            self.app("removable", {"filter": kind, "film": 3200, "last_on": True, "last": {
                "mode": "INCI", "profile": "INC_DOME", "lux": 27300, "cct": 5600}})
            self.do(ISO_HOLD)
            self.shot("color_" + kind.lower())
        self.do(MEASURE)
        self.read(1000, 1500)
        self.assertIn("RED", self.shot("color_red"))

    def test_menus(self):
        self.app("removable")
        self.do(HOLD)
        self.shot("menu_main")
        self.do((TURN, 9))
        self.shot("menu_main_end")
        self.do((TURN, -7), PUSH, (TURN, -19))
        self.shot("edit_iso")
        self.do(PUSH, ISO)
        self.shot("menu_setup")
        self.do(ISO)
        self.shot("menu_cal")
        self.do((TURN, 1), PUSH, (TURN, 3), PUSH)
        self.shot("menu_cal_staged")
        self.do(HOLD)
        self.shot("ask_save")

    def test_reset_question(self):
        self.app()
        self.goto("SETUP", "RESET")
        self.do(PUSH)
        self.shot("ask_reset")

    def test_match(self):
        self.app()
        self.goto("CAL", "MATCH")
        self.do(PUSH)
        self.shot("match_measuring")
        for _ in range(4):
            self.read(1000, 4079)
        self.shot("match_ev")
        self.do(PUSH)
        self.shot("match_skip")
        self.do((TURN, 1))
        self.shot("match_cct")
        self.do((TURN, 300), PUSH)
        self.shot("match_out_of_range")
        self.do(PUSH, PUSH, HOLD)
        self.do(PUSH)
        self.read(None, None, "ERROR")
        self.ok(self.a.view())

    def test_splash_and_failure(self):
        for name in ("splash", "failure"):
            self.r.items = []
            getattr(self.r, name)()
            self.assertEqual(problems(self.r.items), [])


class Worst(Base):
    """The longest texts together."""

    def test_named_cases(self):
        mark = {"exc_thirds": -8, "nd": 10, "iso": 1024000}
        self.app("removable", dict(mark, mode="CINE.R", dome_on=False, angle=172.8, fps=23.976,
                                   last_on=True, last={"mode": "REFL", "profile": "REFL_BARE",
                                                       "lux": 1000, "cct": None}))
        texts = self.shot("worst_cine")
        for want in ("CINE.R", "172.8", "/", "23.976", "CAL?", "-2.7", "ND3.0", "BARE", "LAST", "1024000"):
            self.assertIn(want, texts)
        self.app("removable", dict(mark, stops="W+F", priority="shutter", sh="30"), (2.5 * 2 ** 11.7, 5000))
        v = self.a.view()
        v.update(ev="-45.9", f="360", f_digit="8")
        self.assertIn("EV-45.9", self.ok(v, self.r).texts())
        self.app(settings={"stops": "HALF", "ap": "0.85"})
        self.shot("worst_f085")
        self.app(settings={"stops": "THIRD", "ap": "1k", "priority": "shutter", "sh": "1.25k",
                           "iso": 1024000}, reading=(1e9, 5000))
        self.assertIn("LIM.", self.shot("worst_lim"))
        self.app(settings={"stops": "W+F", "priority": "shutter", "sh": "30"}, reading=(2.5 * 2 ** 22.35, 5000))
        v = self.a.view()
        self.assertEqual((v["f"], v["f_digit"]), ("360", "3"))
        self.shot("worst_f360")

    def test_not_saved(self):
        self.app(settings={"last_on": True})
        self.a.store.failed = True
        self.do(MEASURE_HOLD)
        v = self.a.view()
        v["busy"] = True
        self.assertEqual((v["cont"], v["warning"]), (True, "NOT SAVED"))
        self.assertIn("NOT SAVED", self.ok(v, self.r).texts())
        v["warning"] = "NO SENSOR"
        self.ok(v)

    def test_every_value_beside_every_mark(self):
        self.app("removable", {"exc_thirds": -8, "nd": 10, "last_on": True, "dome_on": False,
                               "last": {"mode": "INCI", "profile": "INC_BARE", "lux": 1000, "cct": 5000}})
        base = self.a.view()
        base.update(cont=True, busy=True, iso="1024000", ev="-45.9")
        self.ok(base)
        for s in range(4):
            digits = [str(d) for d in range(10)] if s == 1 else [""]
            for name in tb.APERTURE[s].split() + ["LIM.", "--"]:
                for d in [""] if name in ("LIM.", "--") else digits:
                    self.ok(dict(base, f=name, f_digit=d, drive="t"))
            for name in tb.SHUTTER[s].split() + ["LIM."]:
                for d in digits:
                    self.ok(dict(base, t=tb.shutter_text(name), t_digit=d))
        for iso in tb.ISO.split():
            for ev in ("--", "", "-45.9", "28.8", "0.0"):
                for on in (True, False):
                    self.ok(dict(base, iso=iso, ev=ev, iso_on=on))
        for n in tb.EXC:
            if n:
                self.ok(dict(base, comp=ex.thirds_short(n)))
        for mode in ("INCI", "REFL", "CINE.I", "CINE.R"):
            self.ok(dict(base, mode=mode))
        for a in tb.ANGLE.split():
            for f in tb.FPS.split():
                self.ok(dict(base, angle=a, fps=f, drive="fps"))

    def test_every_color_text(self):
        self.app("removable", {"last_on": True, "last": {
            "mode": "INCI", "profile": "INC_DOME", "lux": 1000, "cct": 5000}})
        self.do(ISO_HOLD)
        base = self.a.view()
        from photon import colour
        for kind in colour.FILTERS:
            for film in (2000, 5500, 7000):
                for cct in range(2000, 10000, 45):
                    self.ok(dict(base, filter=kind, shift=colour.filter_text(kind, film, cct),
                                 cct=colour.cct_text(cct), film="to %dK" % film))
        for units in ("LUX", "FC"):
            # Largest: 1e7 lux (limit of a stored reading) with the offset at +6.0
            for lux in [1.31 ** e for e in range(-20, 75)] + [1e7 * 64]:
                self.ok(dict(base, units=units, light=colour.light_level_text(lux)))

    def test_every_menu_value(self):
        for dome in ("none", "removable"):
            for mode in ("INCI", "CINE.R"):
                a = self.app(dome, {"mode": mode, "dome_on": False}, reading=None)
                self.do(HOLD)
                for tab in range(3):
                    for i, row in enumerate(a.rows()):
                        self.do((TURN, i - a.row))
                        self.ok(a.view())
                        values = a._values(row)
                        if values and row not in ("RESET", "MATCH"):
                            self.do(PUSH)
                            for j in range(len(values[0])):
                                a.pick = j
                                self.ok(a.view())
                            a.pick = list(values[0]).index(values[1])
                            if tab == 2:
                                for a.pick in (0, len(values[0]) - 1):
                                    self.do(PUSH)
                                    self.ok(a.view())
                                    self.do(PUSH)
                            self.do(PUSH)
                    self.do(ISO)
                    if a.page == "ASK":
                        self.do((TURN, 1), PUSH)

    def test_every_match_value(self):
        a = self.app()
        self.goto("CAL", "MATCH")
        self.do(PUSH)
        for _ in range(4):
            self.read(1000, 5000)
        for a.ref_ev in range(-200, 401):
            self.ok(a.view())
        a.step = 2
        for a.ref_cct in range(2000, 10001, 50):
            self.ok(a.view())


class Drawing(Base):
    def test_no_wrapping_and_no_second_writer(self):
        for w in self.r.writers:
            self.assertEqual((w.row_clip, w.col_clip, w.wrap), (True, True, False))
        self.assertEqual(len(self.r.writers), 3)

    def test_fonts(self):
        for c in screens.HAS:
            self.assertEqual(screens.FONTS[2].get_ch("8")[1], 40)
        question = bytes(screens.FONTS[2].get_ch("?")[0])
        for c in "0123456789.-":
            self.assertNotEqual(bytes(screens.FONTS[2].get_ch(c)[0]), question)
        for c in "k/FLIM?":
            self.assertEqual(bytes(screens.FONTS[2].get_ch(c)[0]), question)


if __name__ == "__main__":
    unittest.main()
