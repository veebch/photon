# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Photon contributors
"""Modes, measuring, saving and time. No hardware: main.py connects it.

App.input() takes the events of inputs.py, App.tick() runs the clock and
App.view() returns the texts of the current page as a dictionary. The class is
split over three files, because compiling it in one piece needs 80 KB of RAM.
"""

from photon import calibration as cal
from photon import exposure as ex, tables as tb
from photon.inputs import HOLD, ISO, ISO_HOLD, MEASURE, MEASURE_HOLD, PUSH, TURN
from photon.menu import Menu, clamp
from photon.meter import BOOT_STEP, ERROR, LADDER, OK
from photon.settings import REFLECTED
from photon.view import COLOR, EDIT, MATCH, MEASURING, MENU, MESSAGE, RESULT, Views

SAVE_AFTER = 3000
LAST_EVERY = 10000
CONT_PAUSE = 600
CONT_LIMIT = 15 * 60 * 1000
RETRY = 2000
TOP_ROW = 1500    # ms per text while warnings share the top row


class App(Menu, Views):
    def __init__(self, options, store, meter, now=0, log=print):
        self.dome_option = options.DOME
        self.store = store
        self.meter = meter
        self.log = log
        self.now = now
        self.s = store.load()
        self.changed_at = now if store.migrated else None
        if self.s["mode"] not in self.modes():
            self.s["mode"] = "INCI"

        self.page = RESULT
        self.origin = RESULT
        self.asleep = False
        self.dirty = True
        self.last_input = now
        self.iso_adjust = False
        self.volts = None

        self.held = None         # (status, lux, cct) of the present profile
        self.last_mark = False
        self.good = None         # last valid reading as a LAST record
        self.pending = None      # LAST record waiting to be stored
        self.last_stored = None
        self.running = None      # tag of the running measurement
        self.serial = 0
        self.cont = False
        self.cont_start = 0
        self.next_at = now
        self.tried_at = now
        self.owed = False        # a reading is due since the sensor came back
        self.top_row = 0         # changes when the top row shows its next text

        self.tab = 0
        self.row = 0
        self.choices = None      # values of the row being edited
        self.pick = 0
        self.staged = None       # calibration edits waiting for SAVE?
        self.ask = None          # "save" or "reset"
        self.action = None       # what to do after SAVE?
        self.yes = True
        self.step = MESSAGE

        self._boot()

    def _boot(self):
        self.meter.probe()
        last = self.s["last"]
        if self.s["last_on"] and last and last["profile"] == self.profile():
            self.held = (OK, last["lux"], last["cct"])
            self.good = last
            self.last_mark = True
        elif not self.meter.missing:
            self._start("normal")

    # Modes and profiles

    def modes(self):
        if self.dome_option == "fixed":
            return ("INCI", "CINE.I")
        return ("INCI", "REFL", "CINE.I", "CINE.R")

    def reflected(self):
        return self.s["mode"] in REFLECTED

    def cine(self):
        return self.s["mode"][:4] == "CINE"

    def dome(self):
        if self.dome_option == "removable":
            return self.s["dome_on"]
        return self.dome_option == "fixed"

    def profile(self):
        """Active optical profile, None if the dome must come off first."""
        if self.reflected():
            return None if self.dome() else cal.REFL_BARE
        return cal.INC_DOME if self.dome() else cal.INC_BARE

    def _profile_changed(self):
        self._cancel()
        self.held = self.good = self.pending = None
        self.last_mark = False
        self.s["last"] = None

    # Measuring

    def _start(self, purpose):
        self.owed = False
        profile = self.profile()
        if profile is None:
            return
        self.serial += 1
        self.running = (profile, purpose, self.serial)
        self.meter.start(self.running, self.now)
        self.dirty = True

    def _cancel(self):
        self.meter.cancel()
        self.running = None

    def _measure(self):
        """Measure push: a new reading, which also ends continuous mode."""
        self._end_continuous()
        self._start("normal")

    def _end_continuous(self):
        if self.cont:
            self.cont = False
            self.pending = self.good
            self.dirty = True

    def _result(self, r):
        if self.running is None or r.tag != self.running:
            return
        purpose = self.running[1]
        self.running = None
        self.dirty = True
        self.next_at = self.now + CONT_PAUSE
        self.tried_at = self.now
        if self.s["raw_log"]:
            self._log(r)
        if purpose == "match":
            self._match_result(r)
            return
        self.held = (r.status, r.lux, r.cct)
        self.last_mark = False
        if r.status == OK:
            self.good = {
                "mode": self.s["mode"], "profile": self.profile(), "lux": r.lux, "cct": r.cct,
            }
            if not self.cont:
                self.pending = self.good

    def _log(self, r):
        out = [r.status, r.tag[0]]
        if r.counts:
            gain, ms, sens = LADDER[r.step][:3]
            out += list(r.counts) + [gain, ms, sens]
        else:
            out += [""] * 7
        if r.status == OK:
            base = cal.base_ev100(r.lux, r.tag[0])
            out += ["%.2f" % r.lux, "%.0f" % r.cct if r.cct else "", "%.3f" % base,
                    "%.3f" % self._ev(base + self._cal()["ev"])]
        else:
            out += [""] * 4
        self.log(",".join([str(x) for x in out]))

    # Values derived from the held reading

    def _cal(self):
        return self.s["cal"][self.profile()]

    def _valid(self):
        return self.held is not None and self.held[0] == OK and self.profile() is not None

    def _ev100(self):
        return cal.base_ev100(self.held[1], self.profile()) + self._cal()["ev"]

    def _ev(self, ev100):
        s = self.s
        return ex.exposure_value(ev100, s["iso"], s["nd"], s["exc_thirds"])

    def _stops(self):
        return tb.STOPS.index(self.s["stops"])

    def _solve(self):
        """(index, digit) of the solved value, or None without a valid reading."""
        if not self._valid():
            return None
        s, k = self.s, self._stops()
        ev = self._ev(self._ev100())
        ap, sh = tb.APERTURE[k], tb.SHUTTER[k]
        if self.cine():
            return ex.solve_cine(ev, s["fps"], s["angle"], k, tb.count(ap))
        first = s["priority"] == "aperture"
        i = tb.index_of(ap, s["ap"]) if first else tb.index_of(sh, s["sh"])
        return ex.solve(ev, k, first, i, tb.count(ap), tb.count(sh))

    # Input

    def touch(self, now):
        """Any sign of life from the user."""
        self.now = now
        self.last_input = now

    def wake(self, now):
        self.touch(now)
        self.asleep = False
        self.dirty = True

    def input(self, event, now, n=1):
        if self.asleep:
            self.wake(now)
            return
        self.touch(now)
        self.dirty = True
        page = self.page
        if page == RESULT or page == COLOR:
            self._on_main(event, n)
        elif page == MENU:
            self._on_menu(event, n)
        elif page == EDIT:
            self._on_edit(event, n)
        elif page == MATCH:
            self._on_match(event, n)
        else:
            self._on_ask(event, n)

    def _changed(self):
        self.changed_at = self.now

    def _on_main(self, event, n):
        result = self.page == RESULT
        if event == HOLD:
            self.origin = self.page
            self.page = MENU
            self.tab = self.row = 0
        elif event == MEASURE:
            self._measure()
        elif event == MEASURE_HOLD:
            if self.cont:
                self._end_continuous()
            else:
                self.cont = True         # next_at keeps the pause after the last reading
                self.cont_start = self.now
        elif event == ISO_HOLD:
            if not result:
                self.page = RESULT
            elif not self.reflected():
                self.page = COLOR
        elif result:
            if event == TURN:
                self._drive(n)
            elif event == PUSH:
                self._swap()
            elif event == ISO:
                self.iso_adjust = not self.iso_adjust

    def _drive(self, n):
        """Step the driven value, or ISO. Stops at the ends of the list."""
        s, k = self.s, self._stops()
        if self.iso_adjust:
            name, text = "iso", tb.ISO
        elif self.cine():
            name = s["cine_drive"]
            text = tb.ANGLE if name == "angle" else tb.FPS
        elif s["priority"] == "aperture":
            name, text = "ap", tb.APERTURE[k]
        else:
            name, text = "sh", tb.SHUTTER[k]
        label = name in ("ap", "sh")
        i = tb.index_of(text, s[name]) if label else tb.index_of_number(text, s[name])
        new = tb.label(text, clamp(i + n, 1, tb.count(text)))
        new = new if label else tb.number(new)
        if new != s[name]:
            s[name] = new
            self._changed()

    def _swap(self):
        """Exchange the driven and the solved value (cine: angle and fps)."""
        s = self.s
        if self.cine():
            s["cine_drive"] = "fps" if s["cine_drive"] == "angle" else "angle"
        else:
            solved = self._solve()
            name, lists = ("sh", tb.SHUTTER) if s["priority"] == "aperture" else ("ap", tb.APERTURE)
            if solved:
                text = lists[self._stops()]
                s[name] = tb.label(text, clamp(solved[0], 1, tb.count(text)))
            s["priority"] = "shutter" if name == "sh" else "aperture"
        self._changed()

    # Time

    def tick(self, now):
        self.now = now
        r = self.meter.poll(now)
        if r:
            self._result(r)
        if self.running is None and self.meter.lost() and now - self.tried_at >= RETRY:
            self._retry()
        if self.owed and self.running is None and self.page in (RESULT, COLOR):
            self._start("normal")

        if self.cont and now - self.cont_start >= CONT_LIMIT:
            self._end_continuous()
        if (self.cont and not self.asleep and self.page in (RESULT, COLOR)
                and self.profile() is not None and not self.meter.missing):
            self.last_input = now
            if self.running is None and now >= self.next_at:
                self._start("normal")

        if self.pending and self.s["last_on"] and not self.cont and (
                self.last_stored is None or now - self.last_stored >= LAST_EVERY):
            self.s["last"] = self.pending
            self.pending = None
            self.last_stored = now
            self._changed()
        if self.changed_at is not None and now - self.changed_at >= SAVE_AFTER:
            self.flush()

        if now // TOP_ROW != self.top_row:
            self.top_row = now // TOP_ROW
            if self.page in (RESULT, COLOR) and self._warnings():
                self.dirty = True

        limit = self.s["poff_s"] * 1000
        if (limit and not self.asleep and now - self.last_input >= limit
                and not (self.page == MATCH and self.step == MEASURING)):
            self.flush()
            self.asleep = True

    def _retry(self):
        self.tried_at = self.now
        self.dirty = True
        if self.meter.probe():
            self.meter.accepted = BOOT_STEP
            self.owed = self.held is None or self.held[0] == ERROR

    def flush(self):
        """Save now if something changed. A failed save waits for the next change."""
        if self.changed_at is not None:
            self.changed_at = None
            failed = self.store.failed
            self.store.save(self.s)
            if self.store.failed != failed:
                self.dirty = True

    def battery(self, volts):
        """Battery voltage or None."""
        if volts != self.volts:
            self.volts = volts
            self.dirty = True
