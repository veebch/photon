# Testing

```sh
python3 -m unittest discover -s test
```

needs only Python 3.9 or newer. The tests use fake hardware; nothing here replaces the
[hardware checklist](/docs/HARDWARE_CHECKLIST.md).

| File | Covers |
|---|---|
| `test_appendix_b.py` | the reference values for EV, solving, cine, filters, units, sensor and calibration |
| `test_logic.py` | value lists, properties, texts |
| `test_sensor.py` | driver and auto-range against a register-level fake BH1745 |
| `test_inputs.py` | knob and buttons |
| `test_state.py` | every page and input, menu, MATCH, saving, LAST, screen off |
| `test_settings.py` | damaged files, migration, failed writes, `config.py` |
| `test_screens.py` | text width, overlaps and fonts for every value |
| `test_sessions.py` | the real `main.py` with timed inputs |
| `test_hardware.py` | pins, buses, options, colours, failure page |
| `test_upload_pico.py`, `test_battery.py` | uploader and battery |
| `test_micropython.py` | see below; skipped if the tools are missing |

`PHOTON_PNG=1 python3 -m unittest discover -s test` also rewrites `docs/screens/`.

## With a real MicroPython

`pip install mpy-cross` lets the tests compile every device file for the RP2040.
`tools/build_mpy32.sh WORKDIR` builds a 32-bit, single-precision MicroPython and prints two
`export` lines. With these set, the tests also run the logic in single precision, compare every
screen with desktop Python, and run the whole program in a 192 KB heap.
`PHOTON_VERBOSE=1` prints the free memory at every step.

## Ideas

Insert plots comparing results from photon with consumer meters and a Nikon D850 and a grey card.
