# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Photon contributors
"""Menu, editing, calibration questions and MATCH, as a part of state.App."""

from photon import calibration as cal
from photon import colour, exposure as ex, tables as tb
from photon.inputs import HOLD, ISO, MEASURE, PUSH, TURN
from photon.meter import OK
from photon.settings import POFF, checked
from photon.view import (
    ASK, EDIT, MATCH, MEASURING, MENU, MESSAGE, RESULT, SAMPLES, SET_CCT, SET_EV, TABS,
)

CSV_HEAD = "status,profile,R,G,B,C,gain,ms,S,lux,cct,ev100_uncal,ev"


def clamp(x, low, high):
    return max(low, min(high, x))


def _on(v):
    return "ON" if v else "OFF"


class Menu:
    def rows(self):
        if self.tab == 0:
            out = ("MODE", "DOME", "ISO", "PRIO", "STOPS", "EX.C", "ND", "UNITS", "FILM.T", "FILTER")
            return out if self.dome_option == "removable" else out[:1] + out[2:]
        if self.tab == 1:
            return ("VERSION", "P.OFF", "BATTERY", "LAST", "RAW LOG", "RESET")
        if self.reflected():
            return ("PROFILE", "EV offset", "MATCH")
        return ("PROFILE", "EV offset", "CCT trim", "MATCH")

    def _values(self, row):
        """(all values, present value, wraps) of an editable row, else None."""
        s = self.s
        if row == "MODE":
            return self.modes(), s["mode"], True
        if row == "DOME":
            return (True, False), s["dome_on"], True
        if row == "ISO":
            return [tb.number(x) for x in tb.ISO.split()], s["iso"], True
        if row == "PRIO":
            if self.cine():
                return ("angle", "fps"), s["cine_drive"], True
            return ("aperture", "shutter"), s["priority"], True
        if row == "STOPS":
            return tb.STOPS, s["stops"], True
        if row == "EX.C":
            return tb.EXC, s["exc_thirds"], True
        if row == "ND":
            return tuple(range(11)), s["nd"], True
        if row == "UNITS":
            return ("LUX", "FC"), s["units"], True
        if row == "FILM.T":
            return tb.FILM, s["film"], True
        if row == "FILTER":
            return colour.FILTERS, s["filter"], True
        if row == "P.OFF":
            return POFF, s["poff_s"], True
        if row == "LAST":
            return (False, True), s["last_on"], True
        if row == "RAW LOG":
            return (False, True), s["raw_log"], True
        if self.profile() is None:
            return None
        staged = self.staged or {}
        if row == "EV offset":
            ev = staged.get("ev", self._cal()["ev"])
            return tuple(range(-cal.EV_LIMIT, cal.EV_LIMIT + 1)), ex.floor(ev * 10 + 0.5), False
        if row == "CCT trim":
            m = staged.get("mired", self._cal()["mired"])
            return tuple(range(-cal.MIRED_LIMIT, cal.MIRED_LIMIT + 1, 5)), m, False
        return None

    def _row_text(self, row, value):
        if row == "ISO":
            return tb.number_label(tb.ISO, value)
        if row in ("DOME", "LAST", "RAW LOG"):
            return _on(value)
        if row == "EX.C":
            return ex.thirds_text(value)
        if row == "ND":
            return "%d.%d" % divmod(value * 3, 10)
        if row == "FILM.T":
            return "%dK" % value
        if row == "P.OFF":
            if value == 0:
                return "NEVER"
            return "%ds" % value if value < 60 else "%dm" % (value // 60)
        if row == "EV offset":
            return "%s%d.%d" % ("-" if value < 0 else "+", abs(value) // 10, abs(value) % 10)
        if row == "CCT trim":
            return "%+d" % value if value else "0"
        if row == "PRIO":
            return {"aperture": "APER", "shutter": "SHUT", "angle": "ANGLE", "fps": "FPS"}[value]
        return str(value)

    def _on_menu(self, event, n):
        if event == TURN:
            self.row = clamp(self.row + n, 0, len(self.rows()) - 1)
        elif event == PUSH:
            row = self.rows()[self.row]
            if row == "RESET":
                self.page, self.ask, self.yes = ASK, "reset", False
            elif row == "MATCH":
                if self.profile() is not None:
                    self._match_start()
            else:
                v = self._values(row)
                if v:
                    self.choices, value, _ = v
                    self.pick = list(self.choices).index(value)
                    self.page = EDIT
        elif event == HOLD:
            self._leave("close")
        elif event == MEASURE:
            self._leave("measure")
        elif event == ISO:
            self._leave("tab")

    def _on_edit(self, event, n):
        if event == TURN:
            size = len(self.choices)
            if self.rows()[self.row] in ("EV offset", "CCT trim"):
                self.pick = clamp(self.pick + n, 0, size - 1)
            else:
                self.pick = (self.pick + n) % size
        elif event in (PUSH, HOLD, MEASURE, ISO):
            self._finish_edit()
            self.page = MENU
            if event != PUSH:
                self._leave({HOLD: "close", MEASURE: "measure", ISO: "tab"}[event])

    def _finish_edit(self):
        row = self.rows()[self.row]
        value = self.choices[self.pick]
        old = self._values(row)[1]
        self.choices = None
        if row == "EV offset":
            # Finishing the edit is a confirmation, also with the same value
            self._stage(ev=value / 10)
            return
        if value == old:
            return
        s = self.s
        if row == "CCT trim":
            self._stage(mired=value)
            return
        if row == "PRIO":
            self._swap()
            return
        if row == "MODE" or row == "DOME":
            before = self.profile()
            s["mode" if row == "MODE" else "dome_on"] = value
            if self.profile() != before:
                self._profile_changed()
        elif row == "STOPS":
            a, b = tb.STOPS.index(old), tb.STOPS.index(value)
            for name, lists, offset in (
                ("ap", tb.APERTURE, tb.AP_OFFSET), ("sh", tb.SHUTTER, tb.SH_OFFSET),
            ):
                i = tb.index_of(lists[a], s[name])
                s[name] = tb.label(lists[b], tb.convert(i, a, b, offset, tb.count(lists[b])))
            s["stops"] = value
        elif row == "LAST":
            s["last_on"] = value
            s["last"] = None
            self.pending = self.good if value else None
        else:
            s[{
                "ISO": "iso", "EX.C": "exc_thirds", "ND": "nd", "UNITS": "units", "FILM.T": "film",
                "FILTER": "filter", "P.OFF": "poff_s", "RAW LOG": "raw_log",
            }[row]] = value
            if row == "RAW LOG" and value:
                self.log(CSV_HEAD)
        self._changed()

    def _stage(self, ev=None, mired=None):
        staged = self.staged or {}
        if ev is not None:
            staged["ev"] = ev
            staged["calibrated"] = True
        if mired is not None:
            staged["mired"] = mired
        self.staged = staged

    def _leave(self, action):
        """Leave the menu tab. SAVE? comes first if calibration is staged."""
        if self.staged:
            self.page, self.ask, self.yes, self.action = ASK, "save", True, action
        else:
            self._do(action)

    def _do(self, action):
        if action == "tab":
            self.page = MENU
            self.tab = (self.tab + 1) % len(TABS)
            self.row = 0
            return
        self.page = RESULT if self.reflected() else self.origin
        self.flush()
        if action == "measure":
            self._measure()

    def _on_ask(self, event, n):
        if event == TURN:
            if n % 2:
                self.yes = not self.yes
        elif event == PUSH:
            if self.ask == "save":
                if self.yes:
                    self._cal().update(self.staged)
                    self._changed()
                    self.flush()
                self.staged = None
                self._do(self.action)
            else:
                if self.yes:
                    self._reset()
                self.page = MENU

    def _reset(self):
        before = self.profile()
        self.s = checked({"cal": self.s["cal"], "dome_on": self.s["dome_on"]})
        self.pending = None
        self.iso_adjust = False
        if self.profile() != before:
            self._profile_changed()
        self._changed()

    # MATCH

    def _match_start(self):
        self._cancel()
        self.page = MATCH
        self.step = MEASURING
        self.count = 0
        self.lux = self.cct = 0
        self.with_cct = 0
        self._start("match")

    def _match_result(self, r):
        self.last_input = self.now
        if r.status != OK:
            self._say(r.status)
            return
        self.count += 1
        self.lux += r.lux
        if r.cct:
            self.cct += r.cct
            self.with_cct += 1
        if self.count < SAMPLES:
            self._start("match")
            return
        self.base = cal.base_ev100(self.lux / SAMPLES, self.profile())
        self.ref_ev = ex.floor(10 * (self.base + self._cal()["ev"]) + 0.5)
        self.ref_cct = None  # SKIP
        self.step = SET_EV

    def _say(self, *lines):
        self.step = MESSAGE
        self.message = lines

    def _on_match(self, event, n):
        if self.step == MESSAGE:
            self.page = MENU
        elif event == HOLD or event == MEASURE:
            self._cancel()
            self.page = MENU
        elif self.step == MEASURING:
            return
        elif event == TURN:
            if self.step == SET_EV:
                self.ref_ev = clamp(self.ref_ev + n, -200, 400)
            else:
                if self.ref_cct is None:
                    raw = self.cct / self.with_cct
                    self.ref_cct = cal.reference_start(cal.corrected_cct(raw, self._cal()["mired"]))
                    n -= 1 if n > 0 else -1
                self.ref_cct = clamp(self.ref_cct + 50 * n, 2000, 10000)
        elif event == PUSH:
            if self.step == SET_EV and not self.reflected() and self.with_cct:
                self.step = SET_CCT
            else:
                self._match_finish()

    def _match_finish(self):
        ev = cal.match_ev(self.ref_ev / 10, self.base)
        mired = None
        if self.ref_cct is not None:
            mired = cal.match_mired(self.ref_cct, self.cct / self.with_cct)
        if ev is None:
            self._say("EV OUT", "OF RANGE")
        elif self.ref_cct is not None and mired is None:
            self._say("CCT OUT", "OF RANGE")
        else:
            self._stage(ev, mired)
            self.page = MENU
