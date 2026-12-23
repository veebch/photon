# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Photon contributors
"""Knob and button logic, fed with pin levels and timestamps in ms."""

# Events for state.App.input()
TURN = 0
PUSH = 1
HOLD = 2
MEASURE = 3
MEASURE_HOLD = 4
ISO = 5
ISO_HOLD = 6

DEBOUNCE = 30
LONG = 600

NONE = 0
DOWN = 1
SHORT = 2
HELD = 3

# Index: previous state * 4 + new state, state = CLK * 2 + DT. Clockwise is
# 3-1-0-2-3 (CLK leads). A jump over two states is noise or a lost edge: 0.
_MOVES = (0, -1, 1, 0, 1, 0, 0, -1, -1, 0, 0, 1, 0, 1, -1, 0)


class Encoder:
    """update() runs in a hard pin interrupt: only small integers, no allocation."""

    def __init__(self, steps=4, reverse=False, state=3):
        self.steps = steps
        self.sign = -1 if reverse else 1
        self.state = state
        self.position = 0
        self.used = 0

    def update(self, clk, dt):
        new = clk * 2 + dt
        self.position += _MOVES[self.state * 4 + new]
        self.state = new

    def take(self):
        """Whole detents since the last call. Fractions wait for the next one."""
        position = self.position
        state = self.state
        moved = position - self.used
        size = abs(moved)
        n = size // self.steps
        if self.steps == 4 and state == 3 and size % 4 and position == self.position:
            # At rest with half a detent left: an edge was lost on the way
            n = (size + 2) // 4
            self.used = position
        elif n:
            self.used += n * self.steps if moved > 0 else -n * self.steps
        return n * self.sign if moved > 0 else -n * self.sign


class Button:
    """Active-low button. SHORT comes on release, HELD once while held."""

    def __init__(self):
        self.level = 1
        self.changed = 0
        self.down = False
        self.since = 0
        self.quiet = False   # nothing more from the present press

    def update(self, level, now):
        if level != self.level:
            # Low for the debounce time, but seen only once: the loop was drawing
            missed = level == 1 and not self.down and now - self.changed >= DEBOUNCE
            self.level = level
            self.changed = now
            return SHORT if missed else NONE
        if (level == 0) != self.down and now - self.changed >= DEBOUNCE:
            self.down = level == 0
            if self.down:
                self.since = self.changed
                self.quiet = False
                return DOWN
            return NONE if self.quiet else SHORT
        if self.down and not self.quiet and level == 0 and now - self.since >= LONG:
            self.quiet = True
            return HELD
        return NONE

    def new_press(self, level):
        return level == 0 and not self.down

    def swallow(self, now):
        """Treat the present press as used up."""
        self.level = 0
        self.changed = self.since = now
        self.down = self.quiet = True


class Controls:
    """Turns pin levels into App events. The order is push switch, Measure, ISO."""

    EVENTS = ((PUSH, HOLD), (MEASURE, MEASURE_HOLD), (ISO, ISO_HOLD))

    def __init__(self, encoder):
        self.encoder = encoder
        self.buttons = (Button(), Button(), Button())

    def poll(self, app, now, levels):
        n = self.encoder.take()
        if app.asleep:
            woke = n != 0
            for i in range(3):
                b = self.buttons[i]
                if b.new_press(levels[i]):
                    b.swallow(now)
                    woke = True
                else:
                    b.update(levels[i], now)
            if woke:
                app.wake(now)
            return
        if n:
            app.input(TURN, now, n)
        for i in range(3):
            e = self.buttons[i].update(levels[i], now)
            if e == DOWN:
                app.touch(now)
            elif e == SHORT:
                app.input(self.EVENTS[i][0], now)
            elif e == HELD:
                app.input(self.EVENTS[i][1], now)
