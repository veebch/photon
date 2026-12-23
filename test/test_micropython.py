# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Photon contributors
"""Tests on a real MicroPython. Skipped unless these variables are set:

PHOTON_MPY       the 32-bit, single-precision binary of tools/build_mpy32.sh
PHOTON_UNITTEST  folder of micropython-lib that holds the `unittest` package
"""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
MPY = os.environ.get("PHOTON_MPY")


try:
    import mpy_cross
except ImportError:
    mpy_cross = None


@unittest.skipUnless(mpy_cross, "mpy-cross is not installed (pip install mpy-cross)")
class Compile(unittest.TestCase):
    def test_every_device_file_for_armv6m(self):
        sys.path.insert(0, ROOT)
        from tools.upload_pico import copy_project
        with tempfile.TemporaryDirectory() as folder:
            clean = Path(folder)
            copy_project(Path(ROOT), clean)
            files = sorted(clean.rglob("*.py"))
            self.assertGreater(len(files), 50)
            for f in files:
                p = subprocess.run([mpy_cross.mpy_cross, "-march=armv6m", str(f)], capture_output=True, text=True)
                self.assertEqual(p.returncode, 0, p.stderr)


@unittest.skipUnless(MPY, "PHOTON_MPY is not set")
class MicroPython(unittest.TestCase):
    def go(self, *args, binary=None, heap=None):
        env = dict(os.environ)
        env.pop("LD_PRELOAD", None)
        command = [binary or MPY]
        if heap:
            command += ["-X", "heapsize=" + heap]
        p = subprocess.run(command + list(args), capture_output=True, text=True, env=env)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        return p.stdout

    @unittest.skipUnless(os.environ.get("PHOTON_UNITTEST"), "PHOTON_UNITTEST is not set")
    def test_logic_in_single_precision(self):
        out = self.go(HERE + "/run_mpy.py", ROOT, os.environ["PHOTON_UNITTEST"],
                      "test_appendix_b", "test_logic", "test_sensor", "test_inputs", heap="4M")
        self.assertEqual(out.count("\nOK"), 4, out)

    def test_whole_program_in_192_kb(self):
        out = self.go(HERE + "/mpy_memory.py", ROOT, heap="192k")
        if os.environ.get("PHOTON_VERBOSE"):
            print(out)

    def test_same_screens_as_desktop_python(self):
        out = []
        for binary in (sys.executable, MPY):
            with tempfile.TemporaryDirectory() as folder:
                out.append(self.go(HERE + "/mpy_compare.py", ROOT, folder, binary=binary,
                                   heap=None if binary != MPY else "4M"))
        self.assertGreater(out[0].count("\n"), 150)
        self.assertEqual(out[0], out[1])

    def test_encoder_interrupt_needs_no_heap(self):
        self.go(HERE + "/mpy_irq.py", ROOT)


if __name__ == "__main__":
    unittest.main()
