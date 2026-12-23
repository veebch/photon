# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Photon contributors
"""CCT, filter and lux texts."""

from math import floor

from photon.tables import WRATTEN

FILTERS = ("DIFF", "MIRED", "LENS", "LIGHT")
CTO = 159  # mired shift of a full CTO gel
CTB = 137  # and of a full CTB gel, as a positive number


def round50(cct):
    return 50 * floor(cct / 50 + 0.5)


def cct_text(cct):
    """cct is a number, "RED", "BLUE" or None."""
    if cct is None:
        return ""
    return cct if isinstance(cct, str) else "%dK" % round50(cct)


def mired_shift(film, cct):
    """Positive: the light is too blue for the film and needs a warming filter."""
    return 1e6 / film - 1e6 / cct


def diff_text(film, cct):
    d = round50(cct) - film
    return "0K" if d == 0 else "%+dK" % d


def mired_text(m):
    q = floor(m * 10 + 0.5)
    return "%s%d.%d" % ("-" if q < 0 else "+", abs(q) // 10, abs(q) % 10)


def lens_text(m):
    if m < -146:
        return ">80A"
    if m > 146:
        return ">85B"
    return min(WRATTEN, key=lambda f: abs(f[1] - m))[0]


def light_text(m):
    gel = "CTO" if m > 0 else "CTB"
    n = floor(8 * abs(m) / (CTO if m > 0 else CTB) + 0.5)
    if n == 0:
        return "0 CT"
    if n > 16:
        return ">2 " + gel
    whole, rest = divmod(n, 8)
    text = str(whole) if whole else ""
    if rest:
        d = 8
        while rest % 2 == 0:
            rest //= 2
            d //= 2
        text += "%s%d/%d" % ("-" if whole else "", rest, d)
    return text + " " + gel


def filter_text(kind, film, cct):
    if kind == "DIFF":
        return diff_text(film, cct)
    m = mired_shift(film, cct)
    if kind == "MIRED":
        return mired_text(m)
    return lens_text(m) if kind == "LENS" else light_text(m)


def light_level_text(v):
    """Lux or foot-candles."""
    q = floor(v * 10 + 0.5)
    if q < 1000:
        return "%d.%d" % (q // 10, q % 10)
    q = floor(v + 0.5)
    if q < 1000:
        return str(q)
    q = floor(v / 100 + 0.5)
    if q < 100:
        return "%d.%dk" % (q // 10, q % 10)
    return "%dk" % floor(v / 1000 + 0.5)
