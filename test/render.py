# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Photon contributors
"""Runs the real drawing code on the desktop, records it and writes PNG files."""

import os
import struct
import sys
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "fakes"), os.path.join(HERE, "fakes_cpython")]

import gui.core.writer  # noqa: E402

gui.core.writer.implementation = ("micropython", (1, 24, 1))  # asked for by CWriter

from machine import SPI, Pin  # noqa: E402
from drivers.ssd1351.ssd1351_16bit import SSD1351  # noqa: E402
from photon import screens  # noqa: E402

HEIGHTS = (17, 20, 40)


class Recorder(screens.Screens):
    """Screens that also notes every text and shape."""

    def __init__(self):
        super().__init__(SSD1351(SPI(0), Pin(17), Pin(20), Pin(21), 128))
        self.items = []

    def draw(self, v):
        self.items = []
        super().draw(v)

    def _text(self, font, text, x, y, fg, bg=0):
        end = super()._text(font, text, x, y, fg, bg)
        self.items.append(("text", text, x, y, end - x, HEIGHTS[font], font))
        return end

    def _box(self, x, y, w, h, color):
        super()._box(x, y, w, h, color)
        self.items.append(("box", "", x, y, w, h, None))

    def texts(self):
        return [i[1] for i in self.items if i[0] == "text"]

    def png(self, name, scale=3):
        w = h = 128
        buf = self.ssd.buffer
        rows = []
        for y in range(h):
            line = bytearray()
            for x in range(w):
                i = (y * w + x) * 2
                c = buf[i] << 8 | buf[i + 1]          # sent high byte first
                # The driver sets the display to blue, green, red (remap 0x74)
                rgb = bytes(((c & 31) * 255 // 31, (c >> 5 & 63) * 255 // 63, (c >> 11) * 255 // 31))
                line += rgb * scale
            rows.append(b"\0" + bytes(line))
        raw = b"".join(r for r in rows for _ in range(scale))

        def chunk(kind, data):
            body = kind + data
            return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

        head = struct.pack(">IIBBBBB", w * scale, h * scale, 8, 2, 0, 0, 0)
        with open(name, "wb") as f:
            f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", head)
                    + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def problems(items):
    """Layout errors: outside the screen, overlaps, missing characters."""
    out = []
    for kind, text, x, y, w, h, font in items:
        if x < 0 or y < 0 or x + w > 128 or y + h > 128:
            out.append("outside: %r at %d,%d size %dx%d" % (text, x, y, w, h))
        if font == screens.LARGE:
            bad = [c for c in text if c not in screens.HAS]
        else:
            bad = [c for c in text if not 32 <= ord(c) <= 126]
        if bad:
            out.append("not in font: %r" % text)
    for i, a in enumerate(items):
        for b in items[i + 1:]:
            if a[0] == "box" and a[4:6] == (128, 17):
                continue   # intended: menu text on the cursor bar
            if (a[2] < b[2] + b[4] and b[2] < a[2] + a[4]
                    and a[3] < b[3] + b[5] and b[3] < a[3] + a[5]):
                out.append("overlap: %r and %r" % (a[:6], b[:6]))
    return out
