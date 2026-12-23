# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Photon contributors
"""Whole program on a 32-bit, single-precision MicroPython with a small heap.

    micropython -X heapsize=192k test/mpy_memory.py ROOT

Opens every page, edits, matches, saves and reloads, and prints the free memory
after gc.collect() at every step. Exit code 1 below 16 KB.
"""

import gc
import os
import sys

root = sys.argv[1]
sys.path[:0] = [root, root + "/test/fakes", root + "/test/fakes_mpy"]

from session import ISO, MEASURE, Session

gc.collect()
fakes = gc.mem_free()
seen = []


def probe(s, name):
    def note():
        gc.collect()
        seen.append((name, gc.mem_free()))
        s.shot(name)
    s.add(note)


def script(options):
    s = Session(options)
    s.light(1200, 1000, 300, 300)
    s.at(1500)
    probe(s, "result")
    s.press(ISO, 700)
    probe(s, "color")
    for tab in range(3):
        s.hold()
        for _ in range(tab):
            s.press(ISO)
        probe(s, "menu %d" % tab)
        s.push().turn(3).push()
        s.hold()
    s.press(ISO, 700)
    s.hold().turn(2).push().turn(5)
    probe(s, "edit ISO")
    s.push().press(ISO).turn(3).push().turn(1).push().press(ISO)
    s.turn(1).push().turn(2).push().turn(1).push().turn(1).push().turn(1).push().wait(1500)
    probe(s, "MATCH")
    s.push().turn(1).push().hold()
    probe(s, "SAVE?")
    s.push().press(MEASURE, 700).wait(5000)
    probe(s, "continuous")
    s.press(MEASURE, 700).light(5, 8, 3, 3).measure().wait(4000)
    probe(s, "dim average")
    s.wait(65000)
    probe(s, "screen off")
    s.push().wait(100)
    probe(s, "awake")
    return s


start = os.getcwd()
os.chdir("/tmp")
for name in ("settings.json", "settings.tmp"):
    try:
        os.remove(name)
    except OSError:
        pass
for turn in range(2):
    s = script({"DOME": "removable"} if turn else {})
    s.run(root + "/main.py", record=False)
    print("run", turn + 1, "file", os.stat("settings.json")[6], "bytes")
    for name, free in seen:
        print("  %-14s %6d free" % (name, free))
    low = min(f for _, f in seen)
    if turn == 0:
        lowest = low
    lowest = min(lowest, low)
    del seen[:]
# Damaged files must not stop the start, whatever memory they ask for
for bad in ("[", '{"a":', "x"):
    with open("settings.json", "w") as f:
        for _ in range(12000):
            f.write(bad)
    s = Session({})
    s.light(1200, 1000, 300, 300).at(1500).shot("start")
    s.run(root + "/main.py")
    if "EV8.3" not in s.shots["start"]:
        print("no reading with a damaged file:", bad)
        lowest = 0
print("free with only the fakes loaded:", fakes)
print("lowest:", lowest)
sys.exit(0 if lowest >= 16384 else 1)
