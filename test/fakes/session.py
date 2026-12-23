# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Photon contributors
"""Runs the real main.py on fake hardware with a script of timed inputs.

Works under desktop Python and under the MicroPython unix port.
"""

from world import Done, world

PUSH = 8
MEASURE = 15
ISO = 22
CW = ((6, 0), (7, 0), (6, 1), (7, 1))
CCW = ((7, 0), (6, 0), (7, 1), (6, 1))


class Session:
    """at() moves the script time; the other methods add inputs there."""

    def __init__(self, options=None):
        self.options = options or {}
        self.t = 0
        self.shots = {}
        self.texts = []
        self.draws = 0
        self.namespace = {"__name__": "__main__"}
        world.__init__()

    def at(self, ms):
        self.t = ms
        return self

    def wait(self, ms):
        self.t += ms
        return self

    def add(self, action):
        world.script.append((self.t, action))
        return self

    def turn(self, n):
        """One detent takes 12 ms, then a pause."""
        for _ in range(abs(n)):
            for pin, level in CW if n > 0 else CCW:
                self.add(lambda pin=pin, level=level: world.set_pin(pin, level))
                self.t += 3
        return self.wait(150)

    def press(self, pin, ms=100):
        self.add(lambda: world.set_pin(pin, 0))
        self.t += ms
        self.add(lambda: world.set_pin(pin, 1))
        return self.wait(250)

    def push(self):
        return self.press(PUSH)

    def hold(self):
        return self.press(PUSH, 700)

    def measure(self):
        return self.press(MEASURE)

    def light(self, *rgbc):
        return self.add(lambda: setattr(world.sensor, "light", rgbc))

    def shot(self, name):
        """Keep the texts on the screen at this time."""
        def keep():
            self.shots[name] = None if self.dark() else list(self.texts)
        return self.add(keep)

    def probe(self, action):
        return self.add(action)

    def dark(self):
        """True if the last on/off command was off."""
        for c in reversed(world.commands):
            if c == b"\xae":
                return True
            if c == b"\xaf" or len(c) > 1:
                return False
        return False

    def run(self, main, record=True):
        """Run main.py (its path) to the end of the script."""
        import config
        import photon.screens as screens

        saved = {}
        for name in self.options:
            saved[name] = getattr(config, name)
            setattr(config, name, self.options[name])

        def stop():
            raise Done()
        self.add(stop)
        Screens = screens.Screens
        draw, text = Screens.draw, Screens._text
        if record:
            def new_draw(s, v):
                self.next = []
                self.draws += 1
                draw(s, v)
                self.texts = self.next

            def new_text(s, font, string, *args):
                self.next.append(string)
                return text(s, font, string, *args)
            self.next = []
            Screens.draw, Screens._text = new_draw, new_text
        try:
            with open(main) as f:
                code = f.read()
            exec(code, self.namespace)
        except Done:
            pass
        finally:
            Screens.draw, Screens._text = draw, text
            for name in saved:
                setattr(config, name, saved[name])
        return self
