# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Photon contributors
"""Run test modules under a MicroPython unix binary.

    micropython test/run_mpy.py ROOT UNITTEST_DIR test_module ...
"""

import sys

root = sys.argv[1]
sys.path[:0] = [root, root + "/test", root + "/test/fakes", sys.argv[2]]

import unittest

failed = 0
for name in sys.argv[3:]:
    result = unittest.main(name)
    failed += result.failuresNum + result.errorsNum
sys.exit(1 if failed else 0)
