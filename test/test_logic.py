# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Photon contributors
"""Lists, properties and edge cases of the pure logic."""

import random
import unittest

from photon import calibration as cal
from photon import colour, exposure as ex, tables as tb
from photon.sensor_math import lux_cct


class Lists(unittest.TestCase):
    def test_counts(self):
        self.assertEqual([tb.count(t) for t in tb.APERTURE], [22, 22, 43, 64])
        self.assertEqual([tb.count(t) for t in tb.SHUTTER], [26, 26, 51, 76])
        self.assertEqual(
            [tb.count(t) for t in (tb.ISO, tb.FPS, tb.ANGLE, tb.OLD_ISO)], [60, 48, 81, 38])
        self.assertEqual([len(t) for t in (tb.EXC, tb.FILM, tb.WRATTEN)], [36, 51, 18])

    def test_old_iso_values_exist_in_the_new_list(self):
        for name in tb.OLD_ISO.split():
            self.assertTrue(tb.index_of(tb.ISO, name), name)

    def test_index_of_one_second_and_f1(self):
        for s in range(4):
            self.assertEqual(tb.index_of(tb.APERTURE[s], "1"), tb.AP_OFFSET[s])
            self.assertEqual(tb.index_of(tb.SHUTTER[s], "1s"), tb.SH_OFFSET[s])

    def test_labels_stay_near_their_exact_value(self):
        unit = {"h": 3600, "m": 60, "s": 1}
        for s in range(4):
            for i, name in enumerate(tb.APERTURE[s].split(), 1):
                n = 1024 if name == "1k" else float(name)
                av = (i - tb.AP_OFFSET[s]) / tb.K[s]
                self.assertTrue(abs(2 * ex.log2(n) - av) < 0.25, (s, name))
            for i, name in enumerate(tb.SHUTTER[s].split(), 1):
                if name[-1] in unit:
                    t = float(name[:-1]) * unit[name[-1]]
                else:
                    t = 1 / (float(name[:-1]) * 1000 if name[-1] == "k" else float(name))
                tv = (i - tb.SH_OFFSET[s]) / tb.K[s]
                self.assertTrue(abs(-ex.log2(t) - tv) < 0.3, (s, name))

    def test_numbers_are_found_with_single_precision_noise(self):
        for text in (tb.ISO, tb.FPS, tb.ANGLE):
            for i, name in enumerate(text.split(), 1):
                self.assertEqual(tb.index_of_number(text, tb.number(name) * (1 + 1e-7)), i)
        self.assertEqual(tb.index_of_number(tb.ISO, 7), 0)

    def test_convert(self):
        def sh(old, new, name):
            i = tb.index_of(tb.SHUTTER[old], name)
            return tb.label(tb.SHUTTER[new], tb.convert(i, old, new, tb.SH_OFFSET, tb.count(tb.SHUTTER[new])))
        self.assertEqual(sh(2, 0, "90"), "125")
        self.assertEqual(sh(3, 0, "100"), "125")
        self.assertEqual(sh(3, 0, "80"), "60")
        for a in range(4):
            for b in range(4):
                size = tb.count(tb.APERTURE[b])
                for i in range(1, tb.count(tb.APERTURE[a]) + 1):
                    j = tb.convert(i, a, b, tb.AP_OFFSET, size)
                    exact = (i - tb.AP_OFFSET[a]) / tb.K[a]
                    got = (j - tb.AP_OFFSET[b]) / tb.K[b]
                    self.assertLessEqual(abs(exact - got), 0.5 / tb.K[b] + 1e-5)


class Properties(unittest.TestCase):
    def test_every_ev_is_safe_and_monotonic(self):
        for s in range(4):
            na, ns = tb.count(tb.APERTURE[s]), tb.count(tb.SHUTTER[s])
            for driven in (1, 7, 20, na):
                last_a = last_s = last_c = 0
                for step in range(-700, 451):
                    ev = step / 10 + 0.013
                    sh, d1 = ex.solve(ev, s, True, driven, na, ns)
                    ap, d2 = ex.solve(ev, s, False, driven, na, ns)
                    ci, d3 = ex.solve_cine(ev, 23.976, 172.8, s, na)
                    self.assertTrue(0 <= sh <= ns + 1 and 0 <= ap <= na + 1 and 0 <= ci <= na + 1)
                    self.assertTrue(sh >= last_s and ap >= last_a and ci >= last_c)
                    last_a, last_s, last_c = ap, sh, ci
                    for i, d, n in ((sh, d1, ns), (ap, d2, na), (ci, d3, na)):
                        if s == tb.WF and 1 <= i <= n:
                            self.assertIn(d, range(10))
                        else:
                            self.assertIsNone(d)
                    ex.ev_text(ev)

    def test_more_lux_never_means_more_exposure(self):
        rnd = random
        rnd.seed(1)
        for _ in range(3000):
            s = rnd.randrange(4)
            na, ns = tb.count(tb.APERTURE[s]), tb.count(tb.SHUTTER[s])
            lux = 10 ** rnd.uniform(-2, 6)
            args = rnd.choice((0.5, 100, 1024000)), rnd.randrange(11), rnd.choice(tb.EXC)
            a, b = (ex.exposure_value(cal.base_ev100(x, cal.INC_DOME), *args)
                    for x in (lux, lux * rnd.uniform(1, 3)))
            i = rnd.randint(1, na)
            for ap_driven in (True, False):
                self.assertLessEqual(ex.solve(a, s, ap_driven, i, na, ns)[0],
                                     ex.solve(b, s, ap_driven, i, na, ns)[0])

    def test_wf_digit_agrees_with_ev_text_in_still_modes(self):
        for step in range(-150, 250):
            ev = step / 7
            i, d = ex.solve(ev, 1, True, 8, 22, 26)
            if d is not None and ev >= 0:
                self.assertEqual(ex.ev_text(ev)[-1], str(d))


class Texts(unittest.TestCase):
    def test_negative_ev_is_floored(self):
        self.assertEqual([ex.ev_text(x) for x in (-0.05, -1, -45.83)], ["-0.1", "-1.0", "-45.9"])

    def test_float_noise_does_not_lose_a_tenth(self):
        self.assertEqual(ex.ev_text(1.29999), "1.3")
        self.assertEqual(ex.ev_text(1.2998), "1.2")
        self.assertEqual(ex.solve(9.99995, 1, True, 8, 22, 26), ex.solve(10, 1, True, 8, 22, 26))

    def test_compensation(self):
        self.assertEqual([ex.thirds_text(n) for n in (-8, -1, 0, 1, 5, 9, 12, 60)],
                         ["-2-2/3", "-1/3", "0", "+1/3", "+1-2/3", "+3", "+4", "+20"])
        self.assertEqual([ex.thirds_short(n) for n in (-8, -1, 1, 2, 3, 60)],
                         ["-2.7", "-0.3", "+0.3", "+0.7", "+1", "+20"])

    def test_shutter_text(self):
        self.assertEqual([tb.shutter_text(n) for n in ("1.5k", "1h", "2.5m", "0.3s", "4", "LIM.")],
                         ["1/1.5k", "1h", "2.5m", "0.3s", "1/4", "LIM."])

    def test_filter_limits(self):
        self.assertEqual(colour.lens_text(-146), "80A")
        self.assertEqual(colour.lens_text(146), "85B")
        self.assertEqual(colour.lens_text(-21), "82A")
        self.assertEqual(colour.light_text(318), "2 CTO")
        self.assertEqual(colour.light_text(-60), "1/2 CTB")
        self.assertEqual(colour.mired_text(-0.04), "+0.0")
        self.assertEqual(colour.mired_text(0.04), "+0.0")


class Sensor(unittest.TestCase):
    def test_no_light_and_single_colours(self):
        self.assertEqual(lux_cct(0, 0, 0, 0, 1), (0, None))
        for rgb in ((1000, 0, 0), (0, 1000, 0), (0, 0, 1000)):
            for c in (0, 5000):
                lux_cct(*rgb, c, 16)

    def test_cct_without_a_value(self):
        self.assertIsNone(cal.corrected_cct(None, 0))
        self.assertIsNone(cal.corrected_cct(0, 0))
        self.assertIsNone(cal.corrected_cct(-5, 0))
        self.assertEqual(cal.corrected_cct(1990, 0), "RED")
        self.assertEqual(cal.corrected_cct(2000, 0), 2000)
        self.assertEqual(cal.reference_start("RED"), 2000)
        self.assertEqual(cal.reference_start("BLUE"), 10000)
        self.assertEqual(cal.reference_start(4079), 4100)


if __name__ == "__main__":
    unittest.main()
