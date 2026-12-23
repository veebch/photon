# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Photon contributors
"""Optical profiles, calibration and MATCH arithmetic."""

from math import floor, log2, pi

INC_DOME = "INC_DOME"
INC_BARE = "INC_BARE"
REFL_BARE = "REFL_BARE"
PROFILES = (INC_DOME, INC_BARE, REFL_BARE)

EV_LIMIT = 60      # cal_ev in tenths
MIRED_LIMIT = 100
DEFAULT_EV = {INC_DOME: 1.5, INC_BARE: 0.0, REFL_BARE: 0.0}


def base_ev100(lux, profile):
    """EV100 before calibration from lux at the sensor (lux > 0)."""
    if profile == REFL_BARE:
        return log2(8 * lux / pi)   # K = 12.5, sensor sees an even half-space
    return log2(lux / 2.5)          # C = 250


def shown_lux(ev100):
    return 2.5 * 2 ** ev100


def corrected_cct(raw, shift):
    """CCT after the mired trim: a number, "RED", "BLUE" or None."""
    if raw is None or raw <= 0:
        return None
    d = 1e6 / raw + shift
    if d <= 100:
        return "BLUE"
    if d > 500:
        return "RED"
    return 1e6 / d


def match_ev(reference, base):
    """New EV offset, or None if it is out of range."""
    q = floor(10 * (reference - base) + 0.5)
    return q / 10 if abs(q) <= EV_LIMIT else None


def match_mired(reference, raw):
    """New CCT trim, or None if it is out of range."""
    s = 5 * floor((1e6 / reference - 1e6 / raw) / 5 + 0.5)
    return s if abs(s) <= MIRED_LIMIT else None


def reference_start(cct):
    """First CCT offered by MATCH."""
    if cct == "RED":
        return 2000
    if cct == "BLUE":
        return 10000
    return max(2000, min(10000, 50 * floor(cct / 50 + 0.5)))
