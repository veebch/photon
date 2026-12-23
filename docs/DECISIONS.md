# Decisions

## Design note

- `main.py` runs one loop: input, state, compute, draw if something changed.
- All logic lives in `photon/` modules that do not import `machine`, `framebuf` or
  `micropython`, so desktop Python can run them. The hardware sits in
  `photon/board.py` (pins, display, battery), `photon/bh1745.py` (sensor registers)
  and `photon/screens.py` (drawing).
- `photon/state.py` owns the settings and the held reading. It returns plain text in
  a dictionary (`view()`), and `screens.py` only places that text.
- A reading is stored as lux at the sensor plus uncorrected CCT. Calibration, ISO, ND,
  compensation and stop system are applied when it is shown.
- Apertures and shutter speeds are solved on list indices, never on printed numbers.

## Memory trial (milestone 1)

MicroPython 1.24.1 unix port, 32-bit, single precision, 192 KB heap, `gc.collect()`
before each number:

| Step | Free bytes |
|---|---|
| start | 190144 |
| display driver and 32 KB buffer | 149840 |
| `Writer` | 143792 |
| three fonts | 131648 |
| one page drawn | 130928 |

That left enough room to continue without precompiled modules.

## Bugs of the old `main.py`, confirmed in the source at `ad7c6be`

| Bug | Lines |
|---|---|
| Redraw test always true: `button_current_state` is `""`, `button_last_state` is `False` | 285-286, 332, 355 |
| Values read before they are updated, so the screen is one step behind | 328-330 against 334-353 |
| `lastcounter=counter` can block one direction | 332, 354 |
| Handlers sleep, print, read I2C and write a file | 89-130 |
| No encoder transition table | 66-86 |
| `eval()` on shutter strings, up to 87 times per redraw | 201, 205 |
| Nearest stop chosen on a linear scale; out of range is clamped silently | 201, 207 |
| `except: EV = -10`; a missing sensor stops the program at the first reading | 142-143, 217 |
| Two exposures per reading | 134-135 |
| Default aperture index 26 is f/10 | 315 |
| GP8 and GP15 swapped in the comments | 226-227 |

## Decisions where the specification left room

| Topic | Decision |
|---|---|
| Marks row | CAL?, dome, compensation and ND need about 180 px in `font10`. They are split over two rows. Compensation is shown there to one decimal (+0.3), in the menu exactly (+1/3) |
| T row | `freesans20`, so the W+F digit can be smaller. Cine values use `font10` |
| NOT SAVED, NO SENSOR | They take turns with mode and battery in the top row, 1.5 s each. There is no room for both at once, and neither the mode nor active compensation may be hidden for good |
| EV and ISO | Shown as "EV 13.4 @ 100". The @ is left out beside a 7-digit ISO |
| PRIO row | Shows aperture or shutter, and angle or fps in the cine modes. Editing it is the same action as the knob push |
| ND, EX.C labels | ND as density, as in the value list |
| Menu cursor | Stops at the ends of the tab |
| YES/NO | Every detent changes the choice |
| EV 100 reference in MATCH | Limited to -20.0 to +40.0, reference CCT to 2000 to 10000 K |
| MATCH out of range | Checked after the last step, so the table of inputs stays as specified |
| MATCH without a CCT | The CCT step is left out |
| Light with only blue counts | The lux formula gives 0, so there is no EV. Shown as LOW |
| OVER | Does not count as an accepted step; the next reading starts from the last accepted one |
| Bus error or timeout | ERROR; the sensor is searched for every 2 s, also after boot. NO SENSOR appears when a search fails. When it is found, a due reading is taken by itself, once the RESULT or COLOR page is open |
| NO SENSOR while a reading is held | The reading stays, and NO SENSOR takes its turn in the top row. This also settles LAST against the message at boot |
| Reading while a menu is open | A reading that was already running is finished and kept |
| Sensor timeout | 1.6 x nominal + 50 ms of time in which the sensor could be polled. A gap between two polls counts for 50 ms at most, so a flash write cannot cause an ERROR |
| End of a MATCH measurement | Restarts the P.OFF time, or the screen would go off at once |
| CCT trim edited without a change | Not a change, so no question. The EV offset always asks, as specified |
| A bad `ev` in the file | Gets its default, and `calibrated` becomes false: the default is not a confirmed value |
| `poff_s` for NEVER | 0 |
| Settings file gone but a complete `settings.tmp` present | The temp file is used |
| Lost encoder edges | With 4 steps per detent, a half-finished detent is completed when the knob is at rest |
| Colour of the EV text | The old program coloured it with the raw RGB counts. It is white now, because dark colours were unreadable |
| `state.py` split in three | Compiling it in one piece needed 81 KB and failed with a 192 KB heap. Now 37 KB at most |
| Import order | Display first, then the logic, then fonts and drawing |
| Uploader | Copies from a clean temporary folder, because `mpremote cp -r` would take `__pycache__` along |
| Very short presses | A press that is seen in only one poll, because the loop was drawing, counts if it lasted at least 30 ms |
| Encoder interrupt | `hard=True`, so it runs during drawing. A test proves that it needs no heap |
| Agents | Sensor and screens were written by the lead: the interfaces were quicker to fix than to hand over. One separate reviewer checked the result |

## Memory of the finished program

32-bit, single-precision MicroPython 1.24.1, 192 KB heap, real `main.py` with fake hardware
(`test/mpy_memory.py`): lowest free memory after `gc.collect()` 57 KB over every page, editing,
MATCH, saving and a second start; the program also runs with a 168 KB heap. On the device itself:
UNVERIFIED.

## Independent review

A separate reviewer got the specification and the code, without this file. It reproduced six
defects by running code. All were real and are fixed, each with a regression test:

1. A flash save just before a reading used up the sensor timeout and gave a false ERROR.
2. A sensor lost in use was not searched for until the next Measure push.
3. LAST could be stored while continuous mode was still on.
4. No busy mark in continuous mode.
5. No reading after the sensor was found during MATCH.
6. Swapping priority under NO SENSOR used a reading that was not visible.

It also changed the code in eleven places without any test failing. The tests now catch these
changes. Two suspicions were followed: short presses during drawing, and a fallback that could
delete the good settings file. The fallback is gone, because both file systems of the rp2 port
replace a file on rename.

Rejected: nothing. Kept as it is: four CCT values out of 40,000 round the other way in 32-bit
floats, at exact ties of the 50 K rounding.

## Second check of the release

Two separate checkers got the specification and the code, without this file: one for metering
and behaviour, one for hardware access, display, uploader and documents. They found no wrong
metering value, pin or register, and no overlap. These errors were reproduced and fixed:

1. NOT SAVED hid the mode and battery, and NO SENSOR hid NOT SAVED. The texts now take turns.
2. Measure push on a failed MATCH started a reading if the sensor had come back.
3. The first reading of continuous mode did not wait 600 ms after the last one.
4. A very large or deeply nested `settings.json` stopped every start with a `MemoryError`.
5. An error while importing a module left the splash on the screen instead of STOPPED.
6. The checklist waited too short for LAST, had no row for the sensor timeout, and the guide did
   not say what `DOME` does to the modes.

Tests were added for the wiring, the options, the colours, the failure page and the uploader's
`main()`, because wrong code there had gone unnoticed.

Rejected: a bad `ev` in the file resets `calibrated` as well. By the letter of R8.1 the flag would
survive, but then a default offset would be shown as a calibrated one.
