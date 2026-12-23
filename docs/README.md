# Using Photon

Read [incident and reflected metering](#incident-vs-reflective-metering) first if you are new to light meters.

## Controls

| Input | Result page | In the menu |
|---|---|---|
| Turn the knob | change the green value | move, or change the value being edited |
| Push the knob | swap priority (cine: angle or fps) | edit the row, push again to finish |
| Hold the knob | open the menu | close the menu |
| Measure | new reading | close the menu and take a reading |
| Hold Measure | continuous readings on or off | |
| ISO | the knob now changes ISO (red box); press again to stop | next tab |
| Hold ISO | COLOR page and back (incident modes only) | |

"Hold" means 0.6 s. After the screen has gone off, the first input only wakes it.

## Result page

![Result](screens/result_wf.png) ![Cine](screens/cine.png) ![Colour](screens/color_light.png)

- **Green** is the value you set, white is the solved one. The small yellow digit (stop system W+F) means tenths of a stop towards less exposure.
- **EV 13.4 @ 100** is the exposure value at the ISO, ND and compensation you have set.
- **LIM.** means that the solved value is outside the list.
- A yellow square means that a reading is running. In dim light Photon averages four long exposures, which can take 3 seconds or more. **>>** means continuous mode.
- **CAL?** stays until you confirm an EV offset for the present optical state.
- **DOME / BARE** appears with a removable dome. Check it: a wrong setting shifts the result and nothing else warns you.
- Yellow **+0.3** and **ND1.5** show an active compensation or ND filter.
- **NOT SAVED** takes turns with the mode in the top row: the settings could not be written. Photon tries again at the next change.

Instead of a doubtful number you see a reason:

| Word | Meaning |
|---|---|
| OVER | Too bright. A bare sensor ends near EV 14 at ISO 100, so **full sun is out of range**. Use a dome |
| LOW | Too dark for a reliable reading |
| ERROR | The sensor did not answer, or the light changed too much during the reading |
| NO SENSOR | Not found on the bus. Photon tries again every 2 seconds and then takes a reading. If the values shown are still valid (LAST at power-on, for example), they stay, and NO SENSOR takes turns with the mode in the top row |
| REMOVE DOME | Reflected metering needs the bare sensor. Take the dome off and set DOME to OFF |

## COLOR page

Colour temperature (rounded to 50 K, approximate), lux or foot-candles, and the correction towards the film set in FILM.T:

- **DIFF**: light minus film in kelvin.
- **MIRED**: the filter shift. Positive means that the light is too blue and needs a warming filter.
- **LENS**: the nearest Wratten filter.
- **LIGHT**: the nearest fraction of a CTO or CTB gel.

RED is below 2000 K, BLUE is 10000 K and above. Both blank the correction.

## Modes

- **INCI**: hold the meter at the subject and point it at the camera.
- **REFL**: point the bare sensor at the subject. It averages everything in front of it, about half of the room. It is not a spot meter, so go close to the subject or a grey card.
- **CINE.I / CINE.R**: the same with frame rate and shutter angle. Photon solves the aperture.

`DOME` in `config.py` decides which modes exist: with a `"fixed"` dome there are no reflected modes, because the sensor would always see the dome. With a `"removable"` dome, Photon starts with DOME: ON; change the row in the menu whenever you take the dome off or put it on.

Changing between incident and reflected, or changing DOME, clears the reading.

## Menu

| Tab | Rows |
|---|---|
| MAIN | MODE, DOME (removable dome only), ISO, PRIO, STOPS, EX.C, ND, UNITS, FILM.T, FILTER |
| SETUP | VERSION, P.OFF, BATTERY, LAST, RAW LOG, RESET |
| CAL | optical state, EV offset, CCT trim (incident only), MATCH |

- **P.OFF** turns the **screen** off. The board still draws current: use the power switch.
- **LAST** shows the last reading again after power-on.
- **RAW LOG** prints every reading over USB as one CSV line, see [tuning](TUNING.md#raw-log).
- **RESET** restores the settings. It keeps the calibration and DOME.

## Calibration

BH1745 sensors differ by 15 to 20 %, and every dome differs. Each optical state (dome on, bare, reflected) has its own offset. Two ways to set it:

1. **EV offset**: edit the number.
2. **MATCH**: hold Photon and a reference meter in the same place, facing the same steady light. Push on MATCH and wait for four readings. Turn the knob to the EV that the reference shows, push, then turn to its colour temperature, or leave **SKIP**. Push again.

A star marks a value that is not saved yet. Leaving the tab asks whether to save it.

**Settings for the comparison:** INCI mode, ISO 100, EX.C 0, ND 0. If the reference cuts its EV off to one decimal instead of rounding, it reads about 0.05 low on average. After MATCH, Photon may show 0.1 less than the number you entered, because the offset is rounded to 0.1 and the EV text is cut off. That is not an error. For the reflected state, compare both meters on a large, evenly lit wall, because the reference may see a narrower angle than Photon, which sees a half-space.

## Good to know

- Settings are saved 3 seconds after a change and when the menu closes. Clicks of the knob can get lost during that short moment.
- If the knob counts the wrong way or moves by two or four, change `ENCODER_REVERSED` or `ENCODER_STEPS_PER_DETENT` in `config.py`.

## Incident vs Reflective metering

When photographing something (we'll call that something the **subject**) there are two types of light metering:

- Incident metering, measuring the light **falling** on the subject
- Reflective metering, measuring the light **reflecting** off the subject

A question you need to ask yourself when using reflective metering is "what the light is reflecting off?". A lump of coal under bright light will reflect more light than a snowball under dim light. Unless you factor in what the subject *is* to your choice of aperture/shutterspeed then you may run into issues with your exposure.

Incident metering isn't always better, but if you can physically get to where your subject is to take a measurement, and the light conditions are relatively constant (eg portraiture), then it's pretty foolproof.
