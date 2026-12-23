![Action Shot](/images/actionshot1.jpg)

 [![Instagram](https://img.shields.io/github/stars/veebch?style=flat&logo=github&logoColor=black&labelColor=white&color=ffed53)](https://www.instagram.com/v_e_e_b/)

# Photon: an open-source incident light meter 

Photon reproduces the some of the functionality of more expensive tools, using a few inexpensive/readily available parts. It measures ambient light (incident, and reflected as a wide-area average), solves aperture and shutter in whole, half or third stops, has cine modes with frame rate and shutter angle, and shows the colour temperature with filter suggestions.

See the [features](#features).

There is soldering involved, but don't let that put you off, [it's easy](https://www.youtube.com/watch?v=Qps9woUGkvI).

COMING SOON: Custom sensor with [Flash Mode](https://www.veeb.ch/projects/flash-aaahhh-ahhhhhh)

## Background

An incident light-meter can be an essential tool in photography (especially film photography with old cameras). The sophisticated computation baked-in to modern cameras devotes a lot of effort guessing 'how much light is falling on the subject?". If you have the option of getting to the subject and taking a reading, no guessing is required and everything becomes a lot easier. A more in-depth description in the video below:

[![IMAGE ALT TEXT HERE](/images/video.png)](https://www.youtube.com/watch?v=xju3yHBka7Q)

## Components

- Raspberry Pi Pico           (or Pico Lipo, so you don't need to add the separate power shim)
- OLED Screen                 ([Waveshare 128x128 full colour](https://www.amazon.de/-/en/gp/product/B07DB5YFGW/ref=ppx_yo_dt_b_asin_title_o08_s00?ie=UTF8&psc=1))
- LiPo Power shim             ([Pimoroni LiPo Pico shim](https://shop.pimoroni.com/products/pico-lipo-shim?variant=32369543086163) - only if you a using a Pi Pico)
- Rotary encoder              (adjust settings and change priority mode) ([example](https://www.reichelt.com/ch/de/entwicklerboards-drehwinkel-encoder-ky-040-debo-encoder-p282545.html?PROVID=2808))
- Two momentary switches      (1x [keyboard switch](https://keyboardsexpert.com/types-of-keyboard-switches/) and 1x **6x6mm** microswitch to measure light and set iso adjust mode respectively)
- Light Sensor                ([Pimoroni BH1745](https://shop.pimoroni.com/products/bh1745-luminance-and-colour-sensor-breakout?variant=12767599755347))             
- LiPo/LiIon battery



# Assembly

## Hardware

If you're using one, solder the power shim to the pico following the Pimoroni instructions. Connect the Lipo/LiIon battery to the shim. 

Then connect the rest of the components to the GPIO pins as described in the tables below. (**VCC and GND are also connected to the pico for all except the switch**) 

![Action Shot](/images/picopinout.png)

### Light Sensor

| [Pico GPIO](https://www.elektronik-kompendium.de/sites/raspberry-pi/bilder/raspberry-pi-pico-gpio.png) | BH1745 |
|-----------|------|
|   4       | SDA  |
|   5      | SCL  |


### OLED

| [Pico GPIO](https://www.elektronik-kompendium.de/sites/raspberry-pi/bilder/raspberry-pi-pico-gpio.png) | OLED | Pin Number |
|-----------|------|------|
|   19       | DIN/MOSI  | 25 | 
|   18      | CLK/SCK  | 24 |
|   17      | CS  |  22 |
|   20       | DC  |  26   |
|   21      | RST  |   27  |


### Rotary Encoder:

| [Pico GPIO](https://www.elektronik-kompendium.de/sites/raspberry-pi/bilder/raspberry-pi-pico-gpio.png) | Rotary Encoder |
|-----------|----------------|
|   6       | CLK            |
|   7        | DT             |
|   8       | SW             |

### The Two Switches

Connect one end of the switch to GND, and the other to:

| [Pico GPIO](https://www.elektronik-kompendium.de/sites/raspberry-pi/bilder/raspberry-pi-pico-gpio.png) | Switches |
|-----------|----------------|
|   15       |       Measure (Keyboard Switch)      |
|   22       |       ISO   (6x6mm switch)  |


### Enclosure Assembly

Once you've tested that things are working, squeeze the parts into an enclosure. If you have access to a 3D printer, there are stl files in the [cases](/cases) directory.

## Software

Install a current MicroPython `uf2` image for your board from [micropython.org](https://micropython.org/download/) on the Pico. The Pimoroni image also works, but it is no longer needed: Photon now has its own driver for the light sensor.

Clone this repository to your computer using the commands (from a terminal):

```
cd ~
git clone https://github.com/veebch/photon.git
cd photon
```

Connect the Pico with a data-capable USB cable in normal MicroPython mode. On macOS or Linux, prepare the local upload environment once:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
```

Upload Photon and restart the Pico:

```sh
.venv/bin/python tools/upload_pico.py
```

The uploader normally detects the only connected MicroPython board. If more than one serial device is connected, select the Pico explicitly:

```sh
.venv/bin/python -m mpremote devs
.venv/bin/python tools/upload_pico.py --port /dev/cu.usbmodem101
```

Linux port names commonly look like `/dev/ttyACM0`. Close Thonny, serial monitors, and other programs using the Pico before uploading. To inspect the commands without changing the board, add `--dry-run`.

All required files are copied to the Pico, which is then reset so `main.py` starts. It will also autorun after later power cycles. An upload keeps the settings and the calibration on the Pico.

Before the first upload, look at [`config.py`](/config.py): it says whether your Photon has a dome, which board it uses and how the knob counts.

## Using the Light Meter 

The [user guide](/docs/README.md) explains the controls, pages and calibration. [Tuning](/docs/TUNING.md) lists every constant that you can adjust.

## Features

| Feature | Details |
|---|---|
| Incident metering | EV = log2(lux / 2.5), C = 250 |
| Reflected metering | Bare sensor without a dome, averaging about half of the room. Not a spot meter |
| Aperture and shutter priority | Push the knob |
| Stop systems | Whole, whole + tenths, half and third stops. A digit after the solved value means tenths towards less exposure |
| ISO | 0.5 to 1,024,000 |
| Exposure compensation | -3 to +20 (EX.C) |
| ND filters | 0.0 to 3.0 |
| Cine modes | Frame rate and shutter angle, rounded once from the exact value |
| Colour temperature | From the BH1745, roughly 2000 to 10000 K |
| Filters and gels | FILM.T with DIFF, MIRED, LENS (Wratten) and LIGHT (CTO/CTB fraction) |
| Light level | Lux and foot-candles |
| Continuous reading | Next reading 0.6 s after the last one ended; stops after 15 minutes |
| Last reading at power-on | LAST in the SETUP tab |
| Settings memory | `settings.json` in the flash of the Pico |
| Calibration | One set of offsets for each optical state, plus MATCH against a reference meter |
| Battery | Level and voltage from VSYS |

### Limitations

- No flash metering: one BH1745 result covers at least 160 ms and there is no trigger input or sync output.
- No flicker or infrared detection, and no green/magenta tint.
- P.OFF turns off the screen only; use the power switch to cut the power.

## Tests

```sh
python3 -m unittest discover -s test
```

[`test/README.md`](/test/README.md) describes the optional tests with a real MicroPython.

## Press

### German 
- https://heise.de/-9611848

## Contributing to the code

If you look at this, find it interesting, and know you can make it better then please fork the repository and use a feature branch. Pull requests are welcome and encouraged... in a nutshell:

1.    Fork it
2.    Create your feature branch (git checkout -b feature/fooBar)
3.    Commit your changes (git commit -am 'Add some fooBar')
4.    Push to the branch (git push origin feature/fooBar)
5.    Create a new Pull Request

If that all looks a bit too programmy, and if you have some photography expertise that you think could be embedded in the code then raise an issue on GitHub or [contact us](https://www.veeb.ch/contact).

## Licence

GNU GENERAL PUBLIC LICENSE Version 3.0

# Appendix
## Calculation of Values

The BH1745 counts become [illuminance](https://en.wikipedia.org/wiki/Illuminance) $E$ in lux with the coefficients of the [ESPHome bh1745 component](https://esphome.io/components/sensor/bh1745/), which credits ROHM. The [exposure value](https://en.wikipedia.org/wiki/Exposure_value) at ISO 100 is

$$EV_{100}=\log_2 {{E} \over {2.5}} + \text{offset}$$

for incident light ([calibration constant](https://en.wikipedia.org/wiki/Light_meter#Calibration_constants) $C = 250$) and $\log_2 (8E/\pi) + \text{offset}$ for reflected light ($K = 12.5$, evenly lit half-space). Then

$$EV=EV_{100} + \log_2 {{ISO}\over{100}} - \text{ND} - \text{compensation}$$

Aperture and shutter are solved on the positions in their lists, in whole, half or third stops, so that $2\log_2 N - \log_2 t = EV$. In the cine modes $t = \text{angle}/360/\text{fps}$.
