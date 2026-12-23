# Hardware checklist

Nothing below has been tested on hardware. Please fill in the result column.
Board, MicroPython version, case and date: ______________________

(U) marks a fact that the software assumes without confirmation.

## First start

| # | Test | Expected | Result |
|---|---|---|---|
| 1 | Upload with `tools/upload_pico.py` | Ends with "reset"; the splash appears, then the result page | |
| 2 | Picture | Upright, white text, yellow ISO, not blue; nothing cut off at the edges | |
| 3 | While Photon runs: `python -m mpremote resume repl`, Ctrl-C, then `import gc; gc.collect(); gc.mem_free()` | At least 16 KB. The host test with a 192 KB heap keeps 57 KB (U) | |
| 4 | Start 5 times | The result page follows the splash; no STOPPED page, no `MemoryError` over USB | |
| 5 | Knob, one click clockwise | The green value moves one step to a higher f-number (U) | |
| 6 | Ten slow and ten fast clicks | Ten steps each time | |
| 7 | Turn fast during a reading in dim light | No step is lost | |
| 8 | Turn during a save (3 s after a change) | A few lost steps are acceptable; no crash | |
| 9 | Measure, ISO and knob push, short and long | As in the user guide; one action per press | |
| 10 | LEDs on the sensor breakout | Stay off | |

## Sensor

| # | Test | Expected | Result |
|---|---|---|---|
| 11 | Raw log at a steady lamp, 10 readings | EV stays within 0.1 | |
| 12 | Move from dark to bright and back | Settles in one reading, no endless switching | |
| 13 | Bare sensor in bright sun | OVER (U). Note the EV just before it: about EV 14 at ISO 100 | |
| 14 | Strongly coloured light, red then blue | OVER at a lower level, never a wrap to a low value (U) | |
| 15 | Dark box | LOW within 2 s | |
| 16 | Dimmest light with a number | About 3 s, busy mark shown. Is `LOW_GREEN_COUNTS` = 50 right? (U) | |
| 16a | 20 readings in dim light, and 20 at a normal level | Never ERROR. If it appears with a working sensor, the timeout of 1.6 x nominal + 50 ms is too short (U) | |
| 17 | Unplug the sensor while running, press Measure | ERROR, then NO SENSOR; the menu still opens | |
| 18 | Plug it in again | Back within about 2 s, with a new reading | |
| 19 | Start without the sensor | NO SENSOR, the menu opens | |
| 20 | Dome on and off at the same light | Note the difference: is +1.5 a good start for your dome? (U) | |

## Power

| # | Test | Expected | Result |
|---|---|---|---|
| 21 | BATTERY against a multimeter on VSYS | Within 0.1 V | |
| 22 | The same on a W board | Within 0.1 V, or hidden (U). GP25 is driven high for this | |
| 23 | P.OFF 10 s | The screen goes black; the first input only wakes it | |
| 24 | Current with the screen on and off | Note both. Off still draws current | |
| 25 | Cut the power during a save, 10 times | Settings are the old or the new ones, never the defaults | |
| 26 | LAST on, reading, wait 15 s (it is stored at most every 10 s), power off and on | The reading is back with the LAST mark | |

## Side by side with a reference meter

Reference meter: INCI, ISO 100, EX.C 0, ND 0. Same place, same direction, steady light. Run MATCH first at about EV 10.
If it cuts its EV off instead of rounding, it reads about 0.05 low on average.

| # | Light | Ref. EV | Photon EV | Difference | Ref. CCT | Photon CCT |
|---|---|---|---|---|---|---|
| 27 | candle-like, EV 3 | | | | | |
| 28 | tungsten room, EV 6 | | | | | |
| 29 | LED room, EV 8 | | | | | |
| 30 | window, EV 10 | | | | | |
| 31 | overcast sky, EV 12 | | | | | |
| 32 | open shade, EV 13 | | | | | |
| 33 | sun with a dome, EV 15 | | | | | |
| 34 | grey wall, both in REFL | | | | - | - |
