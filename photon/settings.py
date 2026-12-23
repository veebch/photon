# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Photon contributors
"""Settings: defaults, checks, and saving to settings.json."""

import json
import os
from math import floor

from photon import tables as tb
from photon.calibration import DEFAULT_EV, EV_LIMIT, MIRED_LIMIT, PROFILES, REFL_BARE
from photon.colour import FILTERS

SCHEMA = 1
BIGGEST = 4096   # characters; a complete file has about 700
INCIDENT = ("INCI", "CINE.I")
REFLECTED = ("REFL", "CINE.R")
MODES = ("INCI", "REFL", "CINE.I", "CINE.R")
POFF = (10, 30, 60, 300, 900, 1800, 0)  # seconds, 0 = never


def _number(v):
    return type(v) in (int, float)


def _in(values):
    return lambda v, d: v in values and type(v) is type(values[0])


def _listed(text):
    return lambda v, d: _number(v) and 0 < v < 1e7 and tb.index_of_number(text, v) > 0


def _label(lists):
    return lambda v, d: isinstance(v, str) and tb.index_of(lists[tb.STOPS.index(d["stops"])], v) > 0


# Checked in this order, because the labels depend on the stop system
RULES = (
    ("mode", "INCI", _in(MODES)),
    ("dome_on", True, _in((True, False))),
    ("priority", "aperture", _in(("aperture", "shutter"))),
    ("stops", "THIRD", _in(tb.STOPS)),
    ("iso", 100, _listed(tb.ISO)),
    ("exc_thirds", 0, _in(tb.EXC)),
    ("nd", 0, _in(tuple(range(11)))),
    ("ap", "8", _label(tb.APERTURE)),
    ("sh", "125", _label(tb.SHUTTER)),
    ("fps", 24, _listed(tb.FPS)),
    ("angle", 180, _listed(tb.ANGLE)),
    ("cine_drive", "angle", _in(("angle", "fps"))),
    ("units", "LUX", _in(("LUX", "FC"))),
    ("film", 5500, _in(tb.FILM)),
    ("filter", "DIFF", _in(FILTERS)),
    ("poff_s", 60, _in(POFF)),
    ("last_on", False, _in((True, False))),
    ("raw_log", False, _in((True, False))),
)


def _calibration(raw, profile):
    raw = raw if isinstance(raw, dict) else {}
    ev = raw.get("ev")
    good = _number(ev) and abs(ev) <= EV_LIMIT / 10 + 0.001
    out = {
        "ev": floor(ev * 10 + 0.5) / 10 if good else DEFAULT_EV[profile],
        # An offset that had to be replaced is not a calibrated one
        "calibrated": good and raw.get("calibrated") is True,
    }
    if profile != REFL_BARE:
        m = raw.get("mired")
        out["mired"] = m if type(m) is int and abs(m) <= MIRED_LIMIT and m % 5 == 0 else 0
    return out


def _last(raw):
    if not isinstance(raw, dict):
        return None
    lux, cct = raw.get("lux"), raw.get("cct")
    if raw.get("mode") not in MODES or raw.get("profile") not in PROFILES:
        return None
    if not _number(lux) or not 0 < lux < 1e7:
        return None
    if not _number(cct) or not 0 < cct < 1e7:
        cct = None
    return {"mode": raw["mode"], "profile": raw["profile"], "lux": lux, "cct": cct}


def checked(raw):
    """A complete, valid settings dictionary. Bad or missing fields get defaults."""
    raw = raw if isinstance(raw, dict) else {}
    out = {"schema": SCHEMA}
    for name, default, good in RULES:
        value = raw.get(name, default)
        out[name] = value if good(value, out) else default
    for name, text in (("iso", tb.ISO), ("fps", tb.FPS), ("angle", tb.ANGLE)):
        out[name] = tb.number(tb.label(text, tb.index_of_number(text, out[name])))
    cal = raw.get("cal")
    cal = cal if isinstance(cal, dict) else {}
    out["cal"] = {p: _calibration(cal.get(p), p) for p in PROFILES}
    out["last"] = _last(raw.get("last"))
    return out


class Store:
    """Reads and writes the settings file. `folder` is "" on the device."""

    def __init__(self, folder=""):
        self.name = folder + "settings.json"
        self.temp = folder + "settings.tmp"
        self.old = folder + "lastisoindex.txt"
        self.saved = None     # text in the file, if known
        self.failed = False
        self.migrated = False

    def _read(self, name):
        try:
            with open(name) as f:
                return json.loads(f.read(BIGGEST))
        except (OSError, ValueError, MemoryError, RuntimeError):  # also deep nesting
            return None

    def _exists(self, name):
        try:
            os.stat(name)
            return True
        except OSError:
            return False

    def load(self):
        raw = self._read(self.name)
        if raw is None:
            # FAT replaces a file in two steps: a power cut can leave only the temp file
            raw = self._read(self.temp)
        if raw is None and not self._exists(self.name):
            i = self._read(self.old)
            names = tb.OLD_ISO.split()
            if type(i) is int and 0 <= i < len(names):
                raw = {"iso": tb.number(names[i])}
                self.migrated = True
        return checked(raw)

    def save(self, settings):
        """True if the file now holds these settings."""
        text = json.dumps(settings)
        if text != self.saved or self.failed:
            try:
                with open(self.temp, "w") as f:
                    f.write(text)
                os.rename(self.temp, self.name)  # replaces the old file
                self.saved = text
                self.failed = False
            except OSError:
                self.failed = True
        return not self.failed
