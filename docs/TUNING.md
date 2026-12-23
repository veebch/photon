# Tuning

All values that you can change, what they mean, and how to set them with a reference meter beside Photon.
Change one thing at a time, and write down the old value. Upload again after every change.

(U) = not confirmed on hardware.

## Start here

1. Confirm the encoder and battery options in `config.py`.
2. Run MATCH for each optical state you use. This corrects the sensor tolerance and the dome.
3. Compare several light levels with the raw log below. If the difference to the reference meter is the same at every level, the EV offset is right. If it grows with the level, look at the range ladder. If it depends on the lamp type, look at the lux coefficients.

### Raw log

Set RAW LOG to ON in the SETUP tab, then on the computer:

```sh
python -m mpremote resume repl --capture raw.csv
```

Leave with Ctrl-]. Each reading is one line:

`status,profile,R,G,B,C,gain,ms,S,lux,cct,ev100_uncal,ev`

R, G, B and C are true counts, `S` = gain x ms / 160, `lux` and `cct` are uncorrected at the sensor, `ev100_uncal` is EV100 without the offset, `ev` is the shown EV with everything applied.

## Menu

| Value | Range | Effect | How to set it |
|---|---|---|---|
| EV offset | -6.0 to +6.0 | added to EV100 | MATCH against the reference meter in INCI, ISO 100, EX.C 0, ND 0. Positive gives a higher EV |
| CCT trim | -100 to +100 mired | shifts the CCT | MATCH, second step. Positive makes the reading warmer (lower kelvin) |
| P.OFF | 10 s to NEVER | screen off | taste |

## `config.py`

| Name | Unit | Effect | How to set it |
|---|---|---|---|
| `DOME` | | `none`: incident and reflected, bare. `fixed`: incident only. `removable`: all, with DOME: ON/OFF in the menu | how your case is built |
| `ENCODER_STEPS_PER_DETENT` (U) | signal changes | clicks per step | one click must move one step |
| `ENCODER_REVERSED` | | direction | clockwise must go to higher f-numbers |
| `LOW_GREEN_COUNTS` (U) | counts at S = 64 | LOW limit in the dark | in the dimmest light where Photon and the reference meter still agree within 0.3 EV, read G in the raw log; use about that value |
| `OLED_BAUD` | Hz | speed of the display | lower it if the picture is disturbed |
| `BATTERY`, `BOARD`, `SENSOR_ADDR` | | hardware | leave on the defaults unless something is wrong |

## Constants in the code

| Name | File | Unit | Effect | How to adjust it |
|---|---|---|---|---|
| lux coefficients 0.202, 0.766, 0.159, 0.646 | `sensor_math.py` | lux per count | lux | only if daylight and tungsten need different EV offsets; fit them to the raw log |
| 0.16 (C against G) | `sensor_math.py` | ratio | which set is used | lux has a small step here; leave it |
| CCT coefficients | `sensor_math.py` | | CCT | use the trim first |
| 2.5 in `base_ev100` and `shown_lux` | `calibration.py` | lx s | C / 100 with C = 250 | leave it; the offset does the same job |
| 8 / pi in `base_ev100` | `calibration.py` | | K = 12.5 and an even half-space | leave it; use the offset of REFL_BARE |
| `DEFAULT_EV` (U) | `calibration.py` | EV | offsets before calibration; +1.5 with a dome comes from one builder's case | your own dome value, to survive a lost settings file |
| `LADDER` | `bh1745.py` | gain, ms | sensitivity steps | keep S = gain x ms / 160 and the register values together |
| timeout `ms * 8 // 5 + 50` (U) | `bh1745.py` | ms | when a silent sensor becomes ERROR | raise it if ERROR appears with a working sensor |
| `HIGH` 60000, `UP_BELOW` 40000 | `meter.py` | counts | when to change the step | keep `UP_BELOW` well below `HIGH`, or the range can hunt |
| `DIM` 1000, `SAMPLES` 4 | `meter.py` | counts, readings | averaging in dim light | more samples: calmer and slower |
| `CTO` 159, `CTB` 137 | `colour.py` | mired | full gels of LIGHT | the data sheet of your gel brand |
| `WRATTEN` | `tables.py` | mired | filters of LENS | |
| 146 in `lens_text` | `colour.py` | mired | beyond this `>80A` or `>85B` | |
| 100 and 500 in `corrected_cct` | `calibration.py` | mired | BLUE and RED | |
| `CONT_PAUSE` 600, `CONT_LIMIT` 15 min | `state.py` | ms | continuous mode | |
| `SAVE_AFTER` 3000, `LAST_EVERY` 10000 | `state.py` | ms | flash writes | shorter means more wear |
| `DEBOUNCE` 30, `LONG` 600 | `inputs.py` | ms | buttons | raise the first if one press counts twice |
| 2.8 and 4.2 | `battery.py` | V | 0 % and 100 % | your cell |
| 3 x 3.3 / 65535; 2.5 to 5.6 (U) | `board.py` | V | battery voltage; hidden outside | compare BATTERY with a multimeter |

## Design choices

| Topic | Photon |
|---|---|
| Cine apertures | rounded once from the exact value |
| Flash | no flash mode |
| LIGHT readout | gel fraction in mired |
| LENS | nearest Wratten filter in mired |
| ISO | includes 0.5 and 2 |
| Frame rates | includes 29.97, 47.952, 59.94 |
| RED limit | below 2000 K |
| Out of range | LIM., OVER, LOW, ERROR |
| Reflected view | half-space |
| REFL and CINE.R | the same EV |

Other meters may make different choices, for example a difference of one step in cine mode or one third in LENS. Compare EV first: it does not depend on the stop system.
