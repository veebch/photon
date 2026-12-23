# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Photon contributors
"""addressof() returns the object itself, bytearray_at() a copy of it."""


def addressof(obj):
    return obj


def bytearray_at(obj, size):
    return bytes(obj[:size])
