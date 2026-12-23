# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Photon contributors
"""settings.json: defaults, damage, migration and failed writes."""

import json
import os
import tempfile
import unittest
from unittest import mock

from photon import options
from photon.settings import Store, checked

SPEC = json.loads("""
{"schema": 1, "mode": "INCI", "dome_on": true, "priority": "aperture", "stops": "THIRD",
 "iso": 100, "exc_thirds": 0, "nd": 0, "ap": "8", "sh": "125",
 "fps": 24, "angle": 180, "cine_drive": "angle", "units": "LUX", "film": 5500, "filter": "DIFF",
 "poff_s": 60, "last_on": false, "raw_log": false,
 "cal": {"INC_DOME":  {"ev": 1.5, "mired": 0, "calibrated": false},
         "INC_BARE":  {"ev": 0.0, "mired": 0, "calibrated": false},
         "REFL_BARE": {"ev": 0.0, "calibrated": false}},
 "last": null}
""")

GOOD = json.loads(json.dumps(SPEC))
GOOD.update({
    "mode": "CINE.R", "dome_on": False, "priority": "shutter", "stops": "HALF", "iso": 0.5,
    "exc_thirds": -8, "nd": 10, "ap": "0.85", "sh": "22.5s", "fps": 23.976, "angle": 172.8,
    "cine_drive": "fps", "units": "FC", "film": 7000, "filter": "LIGHT", "poff_s": 0,
    "last_on": True, "raw_log": True,
    "last": {"mode": "REFL", "profile": "REFL_BARE", "lux": 123.5, "cct": 4079.0},
})
GOOD["cal"] = {
    "INC_DOME": {"ev": -6.0, "mired": -100, "calibrated": True},
    "INC_BARE": {"ev": 0.3, "mired": 5, "calibrated": True},
    "REFL_BARE": {"ev": 6.0, "calibrated": True},
}

BAD = {
    "mode": ("FLASH", 1, None, []), "dome_on": (1, "yes", None), "priority": ("iso", 0),
    "stops": ("QUARTER", 3), "iso": (7, 0, -100, "100", True, None, 1e30),
    "exc_thirds": (10, 61, -10, 1.5, "0", True), "nd": (11, -1, 0.3, True), "ap": ("9.1", 8, "LIM."),
    "sh": ("1/125", 125, "LIM.", ""), "fps": (23.9, 0, "24"), "angle": (359, 0, {}),
    "cine_drive": ("iso",), "units": ("lx",), "film": (5550, 1900, 7100, "5500"),
    "filter": ("CTO",), "poff_s": (61, -1, None), "last_on": (1,), "raw_log": ("",),
}


class Folder(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = self.tmp.name + "/"
        self.store = Store(self.dir)

    def tearDown(self):
        self.tmp.cleanup()

    def put(self, name, text):
        with open(self.dir + name, "w") as f:
            f.write(text)

    def text(self, name="settings.json"):
        with open(self.dir + name) as f:
            return f.read()


class Load(Folder):
    def test_defaults(self):
        self.assertEqual(self.store.load(), SPEC)

    def test_round_trip(self):
        self.assertTrue(self.store.save(GOOD))
        self.assertEqual(Store(self.dir).load(), GOOD)
        self.assertEqual(os.listdir(self.dir), ["settings.json"])

    def test_damaged_files(self):
        full = json.dumps(GOOD)
        for text in ("[" * 4000, "[" * 100000, '{"a":' * 90000, "x" * 60000, "", full[:200], "\x00\x01garbage", "[]", "5", "null", '"x"'):
            with self.subTest(text=text[:10]):
                self.put("settings.json", text)
                self.assertEqual(Store(self.dir).load(), SPEC)
        with open(self.dir + "settings.json", "wb") as f:
            f.write(b"\xff\xfe\x80")
        self.assertEqual(Store(self.dir).load(), SPEC)

    def test_a_file_that_needs_too_much_memory(self):
        self.store.save(GOOD)
        for error in (MemoryError, RecursionError):
            with mock.patch("photon.settings.json.loads", side_effect=error):
                self.assertEqual(Store(self.dir).load(), SPEC)

    def test_every_field_alone(self):
        for name, values in BAD.items():
            for value in values:
                with self.subTest(name=name, value=value):
                    raw = dict(GOOD)
                    raw[name] = value
                    want = dict(GOOD)
                    want[name] = SPEC[name]
                    if name == "stops":      # THIRD: 0.85 and 22.5s do not exist there
                        want["ap"], want["sh"] = "8", "125"
                    self.assertEqual(checked(raw), want)
            raw = dict(GOOD)
            del raw[name]
            self.assertEqual(checked(raw)[name], SPEC[name])

    def test_calibration_fields(self):
        for value in (6.1, -7, "1", None, True, float("nan")):
            raw = json.loads(json.dumps(GOOD))
            raw["cal"]["INC_BARE"]["ev"] = value
            got = checked(raw)["cal"]
            self.assertEqual(got["INC_BARE"], {"ev": 0.0, "mired": 5, "calibrated": False})
            self.assertEqual(got["INC_DOME"], GOOD["cal"]["INC_DOME"])
        for value in (105, 3, 5.0, None):
            raw = json.loads(json.dumps(GOOD))
            raw["cal"]["INC_DOME"]["mired"] = value
            self.assertEqual(checked(raw)["cal"]["INC_DOME"], {"ev": -6.0, "mired": 0, "calibrated": True})
        for value in (None, [], {"INC_DOME": 3}):
            raw = dict(GOOD)
            raw["cal"] = value
            self.assertEqual(checked(raw)["cal"], SPEC["cal"])

    def test_last_field(self):
        for change in ({"lux": 0}, {"lux": "x"}, {"mode": "X"}, {"profile": None}):
            raw = dict(GOOD)
            raw["last"] = dict(GOOD["last"])
            raw["last"].update(change)
            self.assertIsNone(checked(raw)["last"])
        raw["last"] = dict(GOOD["last"])
        raw["last"]["cct"] = -5
        self.assertIsNone(checked(raw)["last"]["cct"])

    def test_other_schema_and_unknown_fields(self):
        for schema in (0, 2, "x", None):
            raw = dict(GOOD)
            raw["schema"] = schema
            raw["future"] = 1
            self.assertEqual(checked(raw), GOOD)


class Migrate(Folder):
    def test_last_iso_index(self):
        for text, iso in (("18", 100), ("28", 1000), ("99", 100), ("-1", 100), ("x", 100), ("", 100), ("0", 0.5)):
            with self.subTest(text=text):
                self.put("lastisoindex.txt", text)
                self.assertEqual(Store(self.dir).load()["iso"], iso)

    def test_only_without_settings(self):
        self.put("lastisoindex.txt", "28")
        self.store.save(SPEC)
        store = Store(self.dir)
        self.assertEqual(store.load()["iso"], 100)
        self.assertFalse(store.migrated)
        self.put("settings.json", "damaged")
        self.assertEqual(Store(self.dir).load()["iso"], 100)


class Save(Folder):
    def test_interrupted_write_keeps_the_old_file(self):
        self.store.save(GOOD)
        self.put("settings.tmp", json.dumps(SPEC)[:100])
        self.assertEqual(Store(self.dir).load(), GOOD)

    def test_complete_temp_file_is_used_if_the_file_is_gone(self):
        self.put("settings.tmp", json.dumps(GOOD))
        self.assertEqual(Store(self.dir).load(), GOOD)

    def test_failed_write(self):
        self.store.save(SPEC)
        os.mkdir(self.dir + "settings.tmp")     # open() fails
        self.assertFalse(self.store.save(GOOD))
        self.assertTrue(self.store.failed)
        self.assertEqual(Store(self.dir).load(), SPEC)
        os.rmdir(self.dir + "settings.tmp")
        self.assertTrue(self.store.save(GOOD))
        self.assertFalse(self.store.failed)
        self.assertEqual(Store(self.dir).load(), GOOD)

    def test_no_write_without_a_change(self):
        self.store.save(GOOD)
        os.remove(self.dir + "settings.json")
        self.store.save(GOOD)
        self.assertEqual(os.listdir(self.dir), [])


class Config(unittest.TestCase):
    def test_options(self):
        import config
        log = []
        opts = options.Options(config, log.append)
        self.assertEqual(log, [])
        self.assertEqual((opts.DOME, opts.OLED_BAUD, opts.LOW_GREEN_COUNTS), ("none", 10000000, 50))

        class Wrong:
            BOARD, SENSOR_ADDR, DOME = "uno", 0x40, True
            ENCODER_REVERSED, ENCODER_STEPS_PER_DETENT = 1, 3
            BATTERY, OLED_BAUD, LOW_GREEN_COUNTS = None, 1e7, 0
        got = options.Options(Wrong, log.append)
        self.assertEqual(len(log), 8)
        self.assertEqual(got.__dict__, options.Options(None).__dict__)

        class Good:
            BOARD, SENSOR_ADDR, DOME = "pico_w", 0x39, "removable"
            ENCODER_REVERSED, ENCODER_STEPS_PER_DETENT = True, 2
            BATTERY, OLED_BAUD, LOW_GREEN_COUNTS = "none", 1000000, 999
        got = options.Options(Good, log.append)
        self.assertEqual(len(log), 8)
        self.assertEqual((got.SENSOR_ADDR, got.DOME, got.BATTERY), (0x39, "removable", "none"))


if __name__ == "__main__":
    unittest.main()
