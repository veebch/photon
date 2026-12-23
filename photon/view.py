# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Photon contributors
"""Texts of every page, as a part of state.App. Also the names of the pages."""

from battery import percentage_from_voltage
from photon import calibration as cal
from photon import colour, exposure as ex, tables as tb
from photon.meter import OK

VERSION = "1.0"

RESULT = "RESULT"
COLOR = "COLOR"
MENU = "MENU"
EDIT = "EDIT"
MATCH = "MATCH"
ASK = "ASK"

TABS = ("MAIN", "SETUP", "CAL")

SAMPLES = 4  # readings of MATCH

# Steps of MATCH
MEASURING = 0
SET_EV = 1
SET_CCT = 2
MESSAGE = 3


class Views:
    def view(self):
        page = self.page
        v = {"page": page}
        v["battery"] = "" if self.volts is None else "%d%%" % percentage_from_voltage(self.volts)
        if page == RESULT or page == COLOR:
            self._view_main(v)
            if page == RESULT:
                self._view_result(v)
            else:
                self._view_color(v)
        elif page == MENU or page == EDIT:
            self._view_menu(v)
        elif page == MATCH:
            self._view_match(v)
        else:
            v["lines"] = ("Save", "calibration?") if self.ask == "save" else ("Reset", "settings?")
            v["yes"] = self.yes
        return v

    def _warnings(self):
        """Texts that take turns with mode and battery in the top row."""
        out = ["NOT SAVED"] if self.store.failed else []
        if self.meter.missing and self._valid():   # the last reading stays visible
            out.append("NO SENSOR")
        return out

    def _view_main(self, v):
        s = self.s
        turns = self._warnings() + [""]
        v["warning"] = turns[self.top_row % len(turns)]
        v["mode"] = s["mode"]
        v["cont"] = self.cont
        v["busy"] = self.running is not None
        profile = self.profile()
        v["cal"] = "" if profile is None or self._cal()["calibrated"] else "CAL?"
        v["dome"] = ""
        if self.dome_option == "removable":
            v["dome"] = "DOME" if s["dome_on"] else "BARE"
        v["last"] = "LAST" if self.last_mark else ""
        v["message"] = None
        if profile is None:
            v["message"] = ("REMOVE", "DOME")
        elif self.meter.missing:
            if not self._valid():
                v["message"] = ("NO", "SENSOR")
        # OVER, LOW or ERROR
        v["status"] = self.held[0] if self.held and self.held[0] != OK else ""

    def _view_result(self, v):
        s, k = self.s, self._stops()
        n = s["exc_thirds"]
        v["comp"] = ex.thirds_short(n) if n else ""
        v["nd"] = "ND%d.%d" % divmod(s["nd"] * 3, 10) if s["nd"] else ""
        v["iso"] = tb.number_label(tb.ISO, s["iso"])
        v["iso_on"] = self.iso_adjust
        if v["message"]:
            solved = None
        else:
            solved = self._solve()
        blank = "" if v["status"] or v["message"] else "--"
        v["ev"] = ex.ev_text(self._ev(self._ev100())) if solved else blank
        cine = self.cine()
        first = not cine and s["priority"] == "aperture"
        lists = tb.SHUTTER if first else tb.APERTURE
        text = tb.label(lists[k], solved[0]) if solved else blank
        digit = "" if not solved or solved[1] is None else str(solved[1])
        if first:
            v["f"], v["f_digit"] = s["ap"], ""
            v["t"], v["t_digit"] = tb.shutter_text(text) if solved else text, digit
            v["drive"] = "f"
        else:
            v["f"], v["f_digit"] = text, digit
            v["t"], v["t_digit"] = tb.shutter_text(s["sh"]), ""
            v["drive"] = "t"
        if cine:
            v["angle"] = tb.number_label(tb.ANGLE, s["angle"])
            v["fps"] = tb.number_label(tb.FPS, s["fps"])
            v["drive"] = s["cine_drive"]

    def _view_color(self, v):
        s = self.s
        v["cct"] = v["light"] = v["shift"] = ""
        v["units"] = s["units"]
        v["filter"] = s["filter"]
        v["film"] = "to %dK" % s["film"]
        if v["message"] or v["status"]:
            return
        if not self._valid():
            v["cct"] = v["light"] = v["shift"] = "--"
            return
        lux = cal.shown_lux(self._ev100())
        v["light"] = colour.light_level_text(lux if s["units"] == "LUX" else lux / 10.764)
        cct = cal.corrected_cct(self.held[2], self._cal()["mired"])
        v["cct"] = colour.cct_text(cct)
        if cct is not None and not isinstance(cct, str):
            v["shift"] = colour.filter_text(s["filter"], s["film"], cct)

    def _view_menu(self, v):
        v["tab"] = TABS[self.tab]
        v["number"] = "%d/%d" % (self.tab + 1, len(TABS))
        v["row"] = self.row
        v["edit"] = self.page == EDIT
        blocked = self.profile() is None
        v["message"] = "REMOVE DOME" if self.tab == 2 and blocked else ""
        out = []
        for i, row in enumerate(self.rows()):
            if row == "PROFILE":
                out.append((self.profile() or "PROFILE", "" if not blocked else "--"))
                continue
            text = ""
            if row == "VERSION":
                text = VERSION
            elif row == "BATTERY":
                text = "--" if self.volts is None else "%.2fV" % self.volts
            else:
                values = self._values(row)
                if values:
                    value = self.choices[self.pick] if v["edit"] and i == self.row else values[1]
                    text = self._row_text(row, value)
                    if not v["edit"] and self.staged and (
                            row == "EV offset" and "ev" in self.staged
                            or row == "CCT trim" and "mired" in self.staged):
                        text += "*"
            out.append((row, text))
        v["rows"] = out

    def _view_match(self, v):
        step = self.step
        v["step"] = step
        if step == MEASURING:
            v["title"], v["value"] = "Measuring", "%d/%d" % (self.count + 1, SAMPLES)
        elif step == SET_EV:
            q = self.ref_ev
            v["title"] = "Ref. EV100"
            v["value"] = "%s%d.%d" % ("-" if q < 0 else "", abs(q) // 10, abs(q) % 10)
        elif step == SET_CCT:
            v["title"] = "Ref. CCT"
            v["value"] = "SKIP" if self.ref_cct is None else "%dK" % self.ref_cct
        else:
            v["title"], v["value"] = "MATCH", ""
            v["lines"] = self.message
