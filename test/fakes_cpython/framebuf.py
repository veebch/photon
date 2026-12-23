# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Photon contributors
"""The part of MicroPython's framebuf that Photon uses, for desktop Python."""

RGB565 = 1
MONO_HLSB = 3
MONO_HMSB = 4


class FrameBuffer:
    def __init__(self, buffer, width, height, format, stride=None):
        self._b = memoryview(buffer) if not isinstance(buffer, bytes) else buffer
        self._w, self._h, self._f = width, height, format
        self._s = stride or width
        if format != RGB565:
            self._s = (self._s + 7) & ~7

    def pixel(self, x, y, c=None):
        if not (0 <= x < self._w and 0 <= y < self._h):
            return None
        if self._f == RGB565:
            i = (y * self._s + x) * 2
            if c is None:
                return self._b[i] | self._b[i + 1] << 8
            self._b[i] = c & 255
            self._b[i + 1] = c >> 8 & 255
            return None
        byte = self._b[(y * self._s + x) // 8]
        bit = x & 7 if self._f == MONO_HMSB else 7 - (x & 7)
        return byte >> bit & 1

    def fill(self, c):
        self.fill_rect(0, 0, self._w, self._h, c)

    def fill_rect(self, x, y, w, h, c):
        for j in range(max(0, y), min(self._h, y + h)):
            for i in range(max(0, x), min(self._w, x + w)):
                self.pixel(i, j, c)

    def blit(self, src, x, y, key=-1, palette=None):
        for j in range(src._h):
            for i in range(src._w):
                c = src.pixel(i, j)
                if palette is not None:
                    c = palette.pixel(c, 0)
                if c != key:
                    self.pixel(x + i, y + j, c)

    def scroll(self, dx, dy):
        raise AssertionError("the screen must never scroll")
