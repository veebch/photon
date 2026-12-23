# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Photon contributors
"""One long session; prints every screen as text plus a checksum of the pixels.

Run by test_micropython.py under desktop Python and under MicroPython: the output
must be the same (64-bit against 32-bit floats, fake against real framebuf).
"""

import binascii
import os
import sys

root, folder = sys.argv[1:3]
if sys.implementation.name == "micropython":
    sys.path[:0] = [root, root + "/test/fakes", root + "/test/fakes_mpy"]
else:
    sys.path[:0] = [root, root + "/test"]
    import render  # noqa: F401
    import utime
    sys.modules["time"] = utime

from photon import screens
from session import ISO, MEASURE, Session

os.chdir(folder)
old = screens.Screens.draw


def draw(self, view):
    old(self, view)
    print("%08x" % binascii.crc32(self.ssd.buffer), view["page"])


screens.Screens.draw = draw
for options in ({}, {"DOME": "removable"}):
    s = Session(options)
    s.light(1200, 1000, 300, 300).at(1500)
    s.push().turn(4).press(ISO).turn(7).press(ISO).press(ISO, 700)
    for row in range(10 if options else 9):          # step every MAIN row once
        s.hold().turn(row).push().turn(1).push().hold().measure().wait(400)
    s.press(ISO, 700).press(ISO, 700).hold().press(ISO)
    for row in range(6):
        s.push().turn(1).push().turn(1)
    s.press(ISO).turn(1).push().turn(-7).push().turn(1).push().turn(2).push()
    s.press(ISO).push().hold()
    s.light(9000 / 16, 10000 / 16, 4000 / 16, 2000 / 16).measure().wait(1000)
    s.light(0.9, 1.4, 0.6, 1).measure().wait(5000).push().push().wait(5000)
    s.run(root + "/main.py")
    with open("settings.json") as f:
        import json
        d = json.loads(f.read())
    for name in sorted(d):
        if name == "cal":
            print(name, [(p, sorted(d[name][p].items())) for p in sorted(d[name])])
        elif name == "last":
            print(name, d[name] and round(d[name]["lux"], 1))
        else:
            print(name, d[name])
