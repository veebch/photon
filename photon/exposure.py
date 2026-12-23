# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Photon contributors
"""Exposure value, aperture and shutter solving, and exposure texts."""

from math import floor, log2

from photon.tables import AP_OFFSET, K, SH_OFFSET, WF


def exposure_value(ev100, iso, nd, thirds):
    """EV at the set ISO. nd in stops; thirds is the compensation times 3."""
    return ev100 + log2(iso / 100) - nd - thirds / 3


def tenths(x):
    """Tenths of a stop, cut off (floored). The 0.001 absorbs float noise."""
    return floor(10 * x + 0.001)


def ev_text(ev):
    q = tenths(ev)
    return "%s%d.%d" % ("-" if q < 0 else "", abs(q) // 10, abs(q) % 10)


def solve(ev, stops, aperture_driven, index, ap_count, sh_count):
    """Still modes. Returns (index of the solved value, W+F digit or None)."""
    digit = None
    if stops == WF:
        q = tenths(ev)
        t = q // 10
        digit = q - 10 * t
    else:
        t = floor(K[stops] * ev + 0.5)
    ap, sh = AP_OFFSET[stops], SH_OFFSET[stops]
    if aperture_driven:
        i, size = t - (index - ap) + sh, sh_count
    else:
        i, size = t - (index - sh) + ap, ap_count
    return _limit(i, size, digit)


def solve_cine(ev, fps, angle, stops, ap_count):
    """Cine modes: aperture for t = angle / 360 / fps, rounded once from the exact AV."""
    av = ev - log2(fps * 360 / angle)
    digit = None
    if stops == WF:
        q = tenths(av)
        t = q // 10
        digit = q - 10 * t
    else:
        t = floor(K[stops] * av + 0.5)
    return _limit(t + AP_OFFSET[stops], ap_count, digit)


def _limit(i, size, digit):
    if i < 1:
        return 0, None
    if i > size:
        return size + 1, None
    return i, digit


def thirds_text(n):
    """Exact compensation text: +1/3, -2-2/3, +4."""
    if n == 0:
        return "0"
    whole, rest = divmod(abs(n), 3)
    text = "-" if n < 0 else "+"
    if whole:
        text += str(whole)
    if rest:
        text += "%s%d/3" % ("-" if whole else "", rest)
    return text


def thirds_short(n):
    """Compensation to one decimal for the narrow marks row: +0.3, -2.7, +4."""
    q = floor(abs(n) * 10 / 3 + 0.5)
    text = "%s%d" % ("-" if n < 0 else "+", q // 10)
    return text + ".%d" % (q % 10) if q % 10 else text
