# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Photon contributors
"""Value lists and index arithmetic.

Lists are kept as space-separated text because one string needs far less RAM than
a tuple of strings. Index 1 is the first entry; index 0 and count + 1 mean LIM.
"""

STOPS = ("WHOLE", "W+F", "HALF", "THIRD")
WF = 1

_APW = "0.7 1 1.4 2 2.8 4 5.6 8 11 16 22 32 45 64 90 128 180 256 360 512 720 1k"
_SHW = (
    "1h 30m 15m 8m 4m 2m 1m 30s 15s 8s 4s 2s 1s 2 4 8 15 30 60 125 250 500 "
    "1k 2k 4k 8k"
)
APERTURE = (
    _APW,
    _APW,
    "0.7 0.85 1 1.2 1.4 1.7 2 2.4 2.8 3.4 4 4.8 5.6 6.7 8 9.5 11 13 16 19 22 27 "
    "32 38 45 55 64 77 90 109 128 154 180 218 256 308 360 436 512 616 720 860 1k",
    "0.7 0.8 0.9 1 1.1 1.2 1.4 1.6 1.8 2 2.2 2.5 2.8 3.2 3.6 4 4.5 5 5.6 6.3 7.1 "
    "8 9 10 11 13 14 16 18 20 22 25 29 32 36 40 45 51 57 64 72 81 90 102 114 128 "
    "144 161 180 203 228 256 287 323 360 406 456 512 575 645 720 813 912 1k",
)
SHUTTER = (
    _SHW,
    _SHW,
    "1h 45m 30m 23m 15m 12m 8m 6m 4m 3m 2m 1.5m 1m 45s 30s 22.5s 15s 12s 8s 6s "
    "4s 3s 2s 1.5s 1s 0.7s 2 3 4 6 8 12 15 22 30 45 60 90 125 180 250 375 500 "
    "750 1k 1.5k 2k 3k 4k 6k 8k",
    "1h 50m 40m 30m 25m 20m 15m 13m 10m 8m 6m 5m 4m 3.2m 2.5m 2m 1.6m 1.3m 1m "
    "50s 40s 30s 25s 20s 15s 13s 10s 8s 6s 5s 4s 3.2s 2.5s 2s 1.6s 1.3s 1s 0.8s "
    "0.6s 0.5s 0.4s 0.3s 4 5 6 8 10 13 15 20 25 30 40 50 60 80 100 125 160 200 "
    "250 320 400 500 640 800 1k 1.25k 1.6k 2k 2.5k 3.2k 4k 5k 6.4k 8k",
)

# index = K * AV + AP_OFFSET, index = K * TV + SH_OFFSET, by stop system
K = (1, 1, 2, 3)
AP_OFFSET = (2, 2, 3, 4)
SH_OFFSET = (13, 13, 25, 37)

ISO = (
    "0.5 1 2 3 4 5 6 8 10 12 16 20 25 32 40 50 64 80 100 125 160 200 250 320 400 "
    "500 640 800 850 1000 1250 1600 2000 2500 3200 4000 5000 6400 8000 10000 "
    "12800 16000 20000 25600 32000 40000 51200 64000 80000 102400 128000 160000 "
    "204800 256000 320000 409600 512000 640000 819200 1024000"
)
# The list of the original Photon, only used to read an old lastisoindex.txt
OLD_ISO = (
    "0.5 1 2 3 4 5 6 8 10 12 16 20 25 32 40 50 64 80 100 125 160 200 250 320 400 "
    "500 640 800 1000 1250 1600 2000 2500 3200 4000 5000 6400 8000"
)
FPS = (
    "1 2 3 4 6 8 10 12 14 15 16 18 20 23.976 24 25 29.97 30 32 36 40 47.952 48 50 "
    "59.94 60 64 72 75 90 96 100 120 125 128 150 180 200 240 250 256 300 360 375 "
    "500 625 750 1000"
)
ANGLE = (
    "1 2 3 4 5 6 7 8 9 10 11 11.25 12 15 17 20 22 22.5 25 30 35 40 43.2 45 50 55 "
    "60 65 69 70 72 75 80 85 86.4 90 95 100 105 108 110 115 120 125 130 135 140 "
    "144 145 150 155 160 165 170 172 172.8 175 180 185 190 195 200 205 210 215 "
    "216 220 225 230 235 240 245 250 255 260 262 265 270 288 316 358"
)

EXC = tuple(range(-9, 10)) + tuple(range(12, 61, 3))  # compensation in thirds
FILM = tuple(range(2000, 7001, 100))

WRATTEN = (
    ("80A", -131), ("80B", -112), ("80C", -81), ("80D", -56), ("82C", -45),
    ("82B", -32), ("82A", -21), ("82", -10), ("NONE", 0), ("81", 9), ("81A", 18),
    ("81B", 27), ("81C", 35), ("81D", 42), ("81EF", 53), ("85C", 81), ("85", 112),
    ("85B", 131),
)


def count(text):
    return len(text.split())


def label(text, index):
    """Label of a list index; LIM. outside the list."""
    items = text.split()
    return items[index - 1] if 1 <= index <= len(items) else "LIM."


def index_of(text, name):
    """1-based index of a label, or 0."""
    items = text.split()
    return items.index(name) + 1 if name in items else 0


def number(name):
    return float(name) if "." in name else int(name)


def index_of_number(text, value):
    """1-based index of a numeric entry, or 0. Tolerant of 32-bit floats."""
    for i, name in enumerate(text.split()):
        x = number(name)
        if abs(x - value) <= 1e-5 * x:
            return i + 1
    return 0


def shutter_text(name):
    """'125' is shown as 1/125; entries in h, m, s and LIM. stay as they are."""
    return name if name[-1] in "hms." else "1/" + name


def convert(index, old, new, offset, size):
    """Nearest index in another stop system. A tie goes to the higher index."""
    a, b = K[old], K[new]
    i = (2 * b * (index - offset[old]) + a) // (2 * a) + offset[new]
    return max(1, min(size, i))


def number_label(text, value):
    """Label of a number that is in the list (no float formatting)."""
    return label(text, index_of_number(text, value))
