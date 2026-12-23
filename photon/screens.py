# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Photon contributors
"""Draws the texts of state.App.view() on the 128x128 display.

Everything goes through _text() and _box(), so the layout tests can record it.
"""

import gui.fonts.font10 as font10
import gui.fonts.freesans20 as freesans20
import gui.fonts.quantico40 as quantico40
from gui.core.writer import CWriter

SMALL = 0   # font10, 17 px high
MIDDLE = 1  # freesans20, 20 px high
LARGE = 2   # quantico40, 40 px high; only 0-9 . - and space
FONTS = (font10, freesans20, quantico40)
HAS = "0123456789.- "

WIDTH = 128
BLACK = 0
VALUE_X = 20
LINES = 6
LINE = 17


class Screens:
    def __init__(self, ssd):
        self.ssd = ssd
        self.writers = tuple(CWriter(ssd, f, 0, 0, verbose=False) for f in FONTS)
        for w in self.writers:
            w.set_clip(True, True, False)
        rgb = ssd.rgb
        self.white = rgb(255, 255, 255)
        self.green = rgb(0, 255, 0)
        self.yellow = rgb(255, 255, 0)
        self.red = rgb(255, 60, 60)
        self.grey = rgb(110, 110, 110)
        self.bar = rgb(40, 40, 70)
        self.iso_box = rgb(100, 100, 40)

    def _wide(self, font, text):
        get = FONTS[font].get_ch
        n = 0
        for c in text:
            n += get(c)[2]
        return n

    def _text(self, font, text, x, y, fg, bg=BLACK):
        """Draws and returns the x after the text."""
        w = self.writers[font]
        CWriter.set_textpos(self.ssd, y, x)
        w.setcolor(fg, bg)
        w.printstring(text)
        return x + self._wide(font, text)

    def _box(self, x, y, w, h, color):
        self.ssd.fill_rect(x, y, w, h, color)

    def _right(self, font, text, y, fg, bg=BLACK, edge=WIDTH):
        self._text(font, text, edge - self._wide(font, text), y, fg, bg)

    def draw(self, v):
        self.ssd.fill(BLACK)
        page = v["page"]
        if page == "RESULT":
            self._header(v)
            self._result(v)
        elif page == "COLOR":
            self._header(v)
            self._color(v)
        elif page == "MENU" or page == "EDIT":
            self._menu(v)
        elif page == "MATCH":
            self._match(v)
        else:
            self._ask(v)
        self.ssd.show()

    def splash(self):
        self.ssd.fill(BLACK)
        self._text(MIDDLE, "photon", 25, 45, self.white)
        self._text(MIDDLE, "veeb.ch/", 25, 80, self.iso_box)
        self.ssd.show()

    def failure(self):
        self.ssd.fill(BLACK)
        self._text(MIDDLE, "STOPPED", 10, 30, self.red)
        self._text(SMALL, "restart Photon", 5, 70, self.white)
        self.ssd.show()

    def _header(self, v):
        if v["warning"]:
            self._text(SMALL, v["warning"], 0, 0, self.red)
            x = 100
        else:
            self._text(SMALL, v["mode"], 0, 0, self.white)
            if v["battery"]:
                self._right(SMALL, v["battery"], 0, self.grey)
            x = 58
        if v["cont"]:
            self._text(SMALL, ">>", x, 0, self.green)
        if v["busy"]:
            self._box(x + 21, 5, 6, 6, self.yellow)

    def _message(self, v):
        self._text(MIDDLE, v["message"][0], 5, 28, self.red)
        self._text(MIDDLE, v["message"][1], 5, 50, self.red)

    def _result(self, v):
        drive = v["drive"]
        if v["message"]:
            self._message(v)
        else:
            self._text(MIDDLE, "T", 0, 17, self.white)
            self._text(MIDDLE, "F/", 0, 47, self.white)
            if "angle" in v:
                x = self._text(SMALL, v["angle"], VALUE_X, 19,
                               self.green if drive == "angle" else self.white)
                x = self._text(SMALL, "/", x, 19, self.white)
                self._text(SMALL, v["fps"], x, 19, self.green if drive == "fps" else self.white)
            elif v["status"] and drive == "f":
                self._text(MIDDLE, v["status"], VALUE_X, 17, self.red)
            elif v["t"]:
                x = self._text(MIDDLE, v["t"], VALUE_X, 17,
                               self.green if drive == "t" else self.white)
                if v["t_digit"]:
                    self._text(SMALL, v["t_digit"], x, 20, self.yellow)
            if v["status"] and drive != "f":
                self._text(MIDDLE, v["status"], VALUE_X, 47, self.red)
            elif v["f"]:
                self._aperture(v["f"], v["f_digit"], self.green if drive == "f" else self.white)
        x = 0
        for text in (v["cal"], v["comp"], v["nd"]):
            if text:
                x = self._text(SMALL, text, x, 77, self.yellow) + 4
        if v["dome"]:
            self._text(SMALL, v["dome"], 0, 94, self.white)
        if v["last"]:
            self._text(SMALL, v["last"], 53, 94, self.yellow)
        self._right(SMALL, " iso ", 94, BLACK, self.red if v["iso_on"] else self.iso_box)
        room = WIDTH - self._wide(SMALL, v["iso"])
        if v["ev"]:
            x = self._text(SMALL, "EV" + v["ev"], 0, 111, self.white)
            if x + 2 + self._wide(SMALL, "@") + 2 <= room:  # EV at this ISO
                self._text(SMALL, "@", x + 2, 111, self.grey)
        self._text(SMALL, v["iso"], room, 111, self.yellow)

    def _aperture(self, text, digit, color):
        extra = self._wide(MIDDLE, digit) if digit else 0
        if all(c in HAS for c in text) and VALUE_X + self._wide(LARGE, text) + extra <= WIDTH:
            x = self._text(LARGE, text, VALUE_X, 37, color)
            if digit:
                self._text(MIDDLE, digit, x, 57, self.yellow)
        else:
            x = self._text(MIDDLE, text, VALUE_X, 47, color)
            if digit:
                self._text(SMALL, digit, x, 50, self.yellow)

    def _color(self, v):
        if v["message"]:
            self._message(v)
        else:
            self._text(SMALL, "CCT", 0, 19, self.grey)
            if v["status"]:
                self._text(MIDDLE, v["status"], 44, 17, self.red)
            elif v["cct"]:
                self._text(MIDDLE, v["cct"], 44, 17, self.white)
            self._text(SMALL, v["units"], 0, 39, self.grey)
            if v["light"]:
                self._text(MIDDLE, v["light"], 44, 37, self.white)
        if v["shift"]:
            self._right(MIDDLE, v["shift"], 57, self.green)
        self._text(SMALL, v["filter"], 0, 77, self.grey)
        self._right(SMALL, v["film"], 77, self.grey)
        x = 0
        for text in (v["cal"], v["last"]):
            if text:
                x = self._text(SMALL, text, x, 94, self.yellow) + 4
        if v["dome"]:
            self._text(SMALL, v["dome"], 0, 111, self.white)

    def _menu(self, v):
        self._text(SMALL, v["tab"], 0, 0, self.white)
        self._right(SMALL, v["number"], 0, self.grey)
        self._box(0, 18, WIDTH, 1, self.grey)
        first = max(0, v["row"] - LINES + 1)
        y = 21
        for i, (name, text) in enumerate(v["rows"][first:first + LINES], first):
            here = i == v["row"]
            bg = self.bar if here else BLACK
            if here:
                self._box(0, y, WIDTH, LINE, bg)
            self._text(SMALL, name, 0, y, self.white, bg)
            if text:
                self._right(SMALL, text, y, self.yellow if here and v["edit"] else self.green, bg)
            y += LINE
        if v["message"]:
            self._text(SMALL, v["message"], 0, 100, self.red)

    def _match(self, v):
        self._text(SMALL, v["title"], 0, 0, self.white)
        self._box(0, 18, WIDTH, 1, self.grey)
        if v["value"]:
            self._text(MIDDLE, v["value"], 20, 45, self.green)
        y = 40
        for line in v.get("lines", ()):
            self._text(MIDDLE, line, 5, y, self.red)
            y += 22
        if v["step"] in (1, 2):
            self._text(SMALL, "turn, then push", 0, 90, self.grey)
        if v["step"] < 3:
            self._text(SMALL, "hold: cancel", 0, 109, self.grey)

    def _ask(self, v):
        self._text(MIDDLE, v["lines"][0], 0, 15, self.white)
        self._text(MIDDLE, v["lines"][1], 0, 38, self.white)
        for text, x, on in ((" YES ", 5, v["yes"]), (" NO ", 72, not v["yes"])):
            self._text(MIDDLE, text, x, 80, BLACK if on else self.white,
                       self.green if on else BLACK)
