# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Photon contributors
"""BH1745 counts to lux and CCT."""

from math import exp


def lux_cct(r, g, b, c, sens):
    """True raw counts to (lux, CCT in kelvin or None).

    sens is gain * milliseconds / 160. Coefficients as in the GPL-3.0 bh1745
    component of ESPHome, which credits ROHM.
    """
    low = c < 0.16 * g
    lux = (0.202 * r + 0.766 * g if low else 0.159 * r + 0.646 * g) / sens
    total = r + g + b
    if total <= 0:
        return lux, None
    r, b = r / total, b / total
    if low:
        e = min(3.13 * b, 1)
        cct = (1 - e) * 12746 * exp(-2.911 * r) + e * 1637 * exp(4.865 * b)
    else:
        e = min(10.67 * b, 1)
        cct = (1 - e) * 16234 * exp(-2.781 * r) + e * 1882 * exp(4.448 * b)
    return lux, cct if cct > 0 else None
