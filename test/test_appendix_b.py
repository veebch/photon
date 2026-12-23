# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Photon contributors
"""Every row of appendix B of the specification (values typed in, never generated)."""

import unittest

from photon import calibration as cal
from photon import colour, exposure as ex, tables as tb
from photon.sensor_math import lux_cct

STOPS = {"WHOLE": 0, "W+F": 1, "HALF": 2, "THIRD": 3}


def sizes(s):
    return tb.count(tb.APERTURE[s]), tb.count(tb.SHUTTER[s])


def solve(ev, system, priority, driven):
    s = STOPS[system]
    table = tb.APERTURE[s] if priority == "aperture" else tb.SHUTTER[s]
    i = tb.index_of(table, driven)
    assert i, driven
    return ex.solve(ev, s, priority == "aperture", i, *sizes(s))


EV = [
    (1, -1.322, "-1.4"), (2.5, 0.000, "0.0"), (5, 1.000, "1.0"), (320, 7.000, "7.0"),
    (1000, 8.644, "8.6"), (2500, 9.966, "9.9"), (10000, 11.966, "11.9"),
    (27300, 13.415, "13.4"), (81920, 15.000, "15.0"), (120000, 15.551, "15.5"),
]

# id, lux, ISO, ND density, EX.C, EV, system, priority, driven, solved, digit, index
SOLVE = [
    ("B1", 27300, 100, 0.0, "0", 13.415, "WHOLE", "shutter", "125", "8", None, 8),
    ("B2", 27300, 100, 0.0, "0", 13.415, "W+F", "shutter", "125", "8", 4, 8),
    ("B3", 27300, 100, 0.0, "0", 13.415, "HALF", "shutter", "125", "9.5", None, 16),
    ("B4", 27300, 100, 0.0, "0", 13.415, "THIRD", "shutter", "125", "9", None, 23),
    ("B5", 27300, 100, 0.0, "0", 13.415, "W+F", "aperture", "8", "1/125", 4, 20),
    ("B6", 27300, 100, 1.5, "0", 8.415, "W+F", "shutter", "125", "1.4", 4, 3),
    ("B7", 27300, 100, 0.0, "+15", -1.585, "W+F", "shutter", "125", "LIM.", None, 0),
    ("B8", 27300, 20000, 0.0, "0", 21.059, "W+F", "shutter", "125", "128", 0, 16),
    ("B9", 1000, 400, 0.0, "0", 10.644, "THIRD", "shutter", "60", "5", None, 18),
    ("B10", 1000, 400, 0.0, "0", 10.644, "THIRD", "aperture", "2.8", "1/200", None, 60),
    ("B11", 1000, 400, 0.0, "0", 10.644, "HALF", "aperture", "2.8", "1/180", None, 40),
    ("B12", 1000, 125, 0.0, "+1/3", 8.632, "THIRD", "shutter", "30", "3.6", None, 15),
    ("B13", 1000, 160, 0.0, "-2/3", 9.989, "THIRD", "shutter", "50", "4.5", None, 17),
    ("B14", 320, 800, 0.0, "0", 10.000, "WHOLE", "aperture", "2", "1/250", None, 21),
    ("B15", 81920, 50, 0.9, "+1", 10.000, "HALF", "shutter", "500", "1.4", None, 5),
    ("B16", 81920, 100, 3.0, "0", 5.000, "THIRD", "aperture", "8", "2s", None, 34),
    ("B17", 80, 3200, 0.0, "-1", 11.000, "THIRD", "shutter", "100", "4.5", None, 17),
    ("B18", 20, 100, 0.0, "0", 3.000, "W+F", "aperture", "5.6", "4s", 0, 11),
    ("B19", 1, 100, 0.0, "0", -1.322, "W+F", "shutter", "4s", "1", 6, 2),
    ("B20", 2.9, 100, 0.0, "0", 0.214, "W+F", "shutter", "8s", "2.8", 2, 5),
    ("B21", 3, 100, 0.0, "0", 0.263, "THIRD", "shutter", "10s", "3.6", None, 15),
    ("B22", 120000, 1024000, 0.0, "0", 28.873, "WHOLE", "shutter", "8k", "256", None, 18),
    ("B23", 1, 1, 0.0, "0", -7.966, "WHOLE", "shutter", "1s", "LIM.", None, 0),
    ("B24", 120000, 100, 0.0, "-3", 18.551, "HALF", "shutter", "45", "90", None, 29),
]

# id, EV, fps, angle, AV, exact N, WHOLE, W+F, digit, HALF, THIRD
CINE = [
    ("C1", 8, 24, 180, 2.415, 2.31, "2", "2", 4, "2.4", "2.2"),
    ("C2", 12, 24, 180, 6.415, 9.24, "8", "8", 4, "9.5", "9"),
    ("C3", 17, 24, 180, 11.415, 52.26, "45", "45", 4, "55", "51"),
    ("C4", 13.415, 24, 180, 7.830, 15.08, "16", "11", 8, "16", "14"),
    ("C5", 9.3, 25, 180, 3.656, 3.55, "4", "2.8", 6, "3.4", "3.6"),
    ("C6", 11.7, 24, 172.8, 6.056, 8.16, "8", "8", 0, "8", "8"),
    ("C7", 12.5, 60, 90, 4.593, 4.91, "5.6", "4", 5, "4.8", "5"),
    ("C8", 14.2, 120, 180, 6.293, 8.86, "8", "8", 2, "9.5", "9"),
    ("C9", 6.6, 23.976, 270, 1.601, 1.74, "2", "1.4", 6, "1.7", "1.8"),
    ("C10", 15.9, 48, 45, 7.315, 12.62, "11", "11", 3, "13", "13"),
    ("C11", 7.9, 30, 144, 1.671, 1.78, "2", "1.4", 6, "1.7", "1.8"),
    ("C12", 16.4, 1000, 180, 5.434, 6.58, "5.6", "5.6", 4, "6.7", "6.3"),
    ("C13", 5, 24, 358, 0.407, 1.15, "1", "1", 4, "1.2", "1.1"),
    ("C14", 2, 120, 45, -7.907, 0.06, "LIM.", "LIM.", None, "LIM.", "LIM."),
    ("C15", 30, 24, 180, 24.415, 4729.65, "LIM.", "LIM.", None, "LIM.", "LIM."),
]

FILTER = [
    ("D1", 3200, 3200, "0K", "+0.0", "NONE", "0 CT"),
    ("D2", 3200, 3900, "+700K", "+56.1", "81EF", "3/8 CTO"),
    ("D3", 5500, 3200, "-2300K", "-130.7", "80A", "1 CTB"),
    ("D4", 3200, 5600, "+2400K", "+133.9", "85B", "7/8 CTO"),
    ("D5", 5500, 6500, "+1000K", "+28.0", "81B", "1/8 CTO"),
    ("D6", 5500, 7500, "+2000K", "+48.5", "81EF", "1/4 CTO"),
    ("D7", 3200, 2900, "-300K", "-32.3", "82B", "1/4 CTB"),
    ("D8", 3200, 3600, "+400K", "+34.7", "81C", "1/4 CTO"),
    ("D9", 5500, 1900, "-3600K", "-344.5", ">80A", ">2 CTB"),
    ("D10", 3200, 8000, "+4800K", "+187.5", ">85B", "1-1/8 CTO"),
    ("D11", 5500, 10000, "+4500K", "+81.8", "85C", "1/2 CTO"),
]

UNITS = [
    (0.04, "0.0", "0.0"), (9.96, "10.0", "0.9"), (55.5, "55.5", "5.2"),
    (99.4, "99.4", "9.2"), (99.96, "100", "9.3"), (320, "320", "29.7"),
    (999.4, "999", "92.8"), (999.5, "1.0k", "92.9"), (1000, "1.0k", "92.9"),
    (1551, "1.6k", "144"), (9940, "9.9k", "923"), (9998, "10k", "929"),
    (10000, "10k", "929"), (27300, "27k", "2.5k"), (99999, "100k", "9.3k"),
]

SENSOR = [
    (600, 1000, 700, 40, 1, 160, 887.20, 7138, 8.471),
    (1200, 1000, 300, 300, 1, 160, 836.80, 3209, 8.387),
    (6000, 10000, 7000, 400, 16, 640, 138.62, 7138, 5.793),
    (9000, 10000, 4000, 2000, 16, 160, 493.19, 4079, 7.624),
]

INDEX = [
    (10, "HALF", "0.85", "1/1.5k", 46), (10, "HALF", "13", "1/6", 30),
    (10, "THIRD", "29", "0.8s", 38), (12.3, "THIRD", "13", "1/30", 52),
]


class AppendixB(unittest.TestCase):
    def test_ev(self):
        for row in EV:
            with self.subTest(row=row):
                ev = cal.base_ev100(row[0], cal.INC_BARE)
                self.assertAlmostEqual(ev, row[1], delta=0.0006)
                self.assertEqual(ex.ev_text(ev), row[2])
        self.assertAlmostEqual(cal.base_ev100(100, cal.REFL_BARE), 7.992, delta=0.0006)

    def test_solve(self):
        comp = {ex.thirds_text(n): n for n in tb.EXC}
        for row in SOLVE:
            with self.subTest(row=row):
                _, lux, iso, nd, exc, want, system, prio, driven, solved, digit, index = row
                ev = ex.exposure_value(
                    cal.base_ev100(lux, cal.INC_BARE), iso, round(nd / 0.3), comp[exc]
                )
                self.assertAlmostEqual(ev, want, delta=0.0006)
                i, d = solve(ev, system, prio, driven)
                self.assertEqual((i, d), (index, digit))
                s = STOPS[system]
                if prio == "aperture":
                    text = tb.shutter_text(tb.label(tb.SHUTTER[s], i))
                else:
                    text = tb.label(tb.APERTURE[s], i)
                self.assertEqual(text, solved)

    def test_cine(self):
        for row in CINE:
            with self.subTest(row=row):
                _, ev, fps, angle, av, n, whole, wf, digit, half, third = row
                exact = ev - ex.log2(fps * 360 / angle)
                self.assertAlmostEqual(exact, av, delta=0.0006)
                self.assertAlmostEqual(2 ** (exact / 2), n, delta=0.0051)
                for s, want in enumerate(((whole, None), (wf, digit), (half, None), (third, None))):
                    i, d = ex.solve_cine(ev, fps, angle, s, sizes(s)[0])
                    self.assertEqual((tb.label(tb.APERTURE[s], i), d), want)

    def test_filter(self):
        for row in FILTER:
            with self.subTest(row=row):
                _, film, cct = row[:3]
                got = tuple(colour.filter_text(k, film, cct) for k in ("DIFF", "MIRED", "LENS", "LIGHT"))
                self.assertEqual(got, row[3:])

    def test_units(self):
        for lux, a, b in UNITS:
            with self.subTest(lux=lux):
                self.assertEqual(colour.light_level_text(lux), a)
                self.assertEqual(colour.light_level_text(lux / 10.764), b)

    def test_sensor(self):
        for r, g, b, c, gain, ms, lux, cct, ev in SENSOR:
            with self.subTest(r=r):
                got, k = lux_cct(r, g, b, c, gain * ms / 160)
                self.assertAlmostEqual(got, lux, delta=lux * 0.001)
                self.assertAlmostEqual(k, cct, delta=5)
                self.assertAlmostEqual(cal.base_ev100(got, cal.INC_BARE), ev, delta=0.002)

    def test_match(self):
        for profile, lux, ref, base, want in (
            (cal.INC_BARE, 1000, 10.2, 8.644, 1.6), (cal.INC_BARE, 1000, 8.6, 8.644, 0.0),
            (cal.INC_BARE, 1000, 15.0, 8.644, None), (cal.REFL_BARE, 100, 7.5, 7.992, -0.5),
        ):
            with self.subTest(ref=ref):
                got = cal.base_ev100(lux, profile)
                self.assertAlmostEqual(got, base, delta=0.0006)
                self.assertEqual(cal.match_ev(ref, got), want)
        for raw, ref, want in ((4079, 4500, -25), (7138, 6500, 15), (3209, 3200, 0), (3000, 9000, None)):
            with self.subTest(raw=raw):
                self.assertEqual(cal.match_mired(ref, raw), want)

    def test_cct_trim(self):
        for raw, shift, want in (
            (10000, -100, "BLUE"), (12000, -100, "BLUE"), (9000, -100, "BLUE"),
            (6500, -60, "BLUE"), (5000, -50, "6650K"), (5000, 0, "5000K"), (5000, 50, "4000K"),
        ):
            with self.subTest(raw=raw, shift=shift):
                self.assertEqual(colour.cct_text(cal.corrected_cct(raw, shift)), want)

    def test_index(self):
        for ev, system, driven, solved, index in INDEX:
            with self.subTest(driven=driven):
                i, _ = solve(ev, system, "aperture", driven)
                self.assertEqual(i, index)
                self.assertEqual(tb.shutter_text(tb.label(tb.SHUTTER[STOPS[system]], i)), solved)


if __name__ == "__main__":
    unittest.main()
