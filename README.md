# klipper-dwin-ui

[![Tests](https://github.com/andersevenrud/klipper-dwin-ui/actions/workflows/tests.yml/badge.svg)](https://github.com/andersevenrud/klipper-dwin-ui/actions/workflows/tests.yml)

A KlipperScreen-like interface for the stock **Ender 3 V2 display**, running
against Klipper through Moonraker. The display, knob and beeper work again,
without Marlin and without a Klipper fork.

![Home screen, menu, bed mesh, print preview and printing screen](docs/img/screens.png)

## Features

- **Home screen** with all your temperatures, a live graph and the
  toolhead position.
- **Printing screen** with the thumbnail, progress, time left, layer,
  temperatures and speed.
- **Start prints** from a preview with the thumbnail, browse folders, or
  reprint something recent.
- **Control the printer:** temperatures and presets, homing and moving,
  filament, fans and lights.
- **Tune** speed, flow, Z offset, pressure advance, speed and acceleration
  limits, and retraction, while printing or not.
- **Calibrate:** bed mesh, bed levelling screws, Z offset and PID tuning.
- **Cancel** the whole print, or just one object on the plate.
- **Pop-ups** for printer messages, macro questions, pauses and calibration
  results, also when they come from Mainsail or a macro.
- **Macros, restarts and power:** run your macros, restart Klipper or the
  host, and switch the printer's power if Moonraker controls it.
- **Shows what's wrong** when Klipper isn't ready, and offers a fix.
- **One knob:** turn, press, and hold to go back. See [Controls](#controls).
- **Sharper font, icons and a Klipper boot logo**, flashed once from a
  microSD card.

## What you need

- An Ender 3 V2 display, in the usual DWIN version with a microSD slot on
  the back. Some later units have a TJC clone panel instead; those can't
  take the font and icons, and haven't been tested.
- A Klipper host running Moonraker.
- One of:
  - **A Raspberry Pi Pico**, or any RP2040 board that runs CircuitPython.
    It plugs into the host over USB, so any host works.
  - **The Klipper host's own GPIO header**, if the host is a Raspberry Pi
    3, 4 or Zero 2 W with these pins free.
  - **An ESPHome DWIN bridge** on the same local network as the Klipper host.
- Dupont jumper wires.
- A microSD card of any size, to flash the font and icons.

## Wiring

Leave the stock cable plugged into the display and use its other end, the
one that normally goes into the mainboard. Push the dupont pins into its
holes:

![Pinout of the cable's mainboard-end plug](docs/img/plug-pinout.svg)

| Hole | Signal | Raspberry Pi Pico | Raspberry Pi GPIO |
|---|---|---|---|
| 10 | 5V | VBUS (pin 40) | 5V (pin 4) |
| 9 | GND | GND (pin 38) | GND (pin 6) |
| 3 | RX | GP0 (pin 1) | GPIO14 (pin 8) |
| 4 | TX | GP1 (pin 2) | GPIO15 (pin 10) |
| 8 | A | GP2 (pin 4) | GPIO17 (pin 11) |
| 7 | B | GP3 (pin 5) | GPIO27 (pin 13) |
| 5 | ENT | GP4 (pin 6) | GPIO22 (pin 15) |
| 6 | BEEP | GP5 (pin 7) | GPIO18 (pin 12) |
| 1, 2 | not used | | |

Plugs are easy to read mirrored. Before you power anything, check with a
multimeter that hole 9 connects to the display's `GND` pin and hole 10 to
its `VCC` pin.

## Install

### 1. Install dwinui on the Klipper host

```sh
cd ~ && git clone https://github.com/andersevenrud/klipper-dwin-ui.git
~/klipper-dwin-ui/install/install.sh
```

The installer sets up:
- a virtualenv;
- a config file at `~/printer_data/config/dwinui.conf`, which you can edit
  in Mainsail/Fluidd;
- the `dwinui` service;
- permission for Moonraker to restart the service. Moonraker picks this up
  the next time it restarts; the installer tells you when that's needed.

On hosts with Python older than 3.11, the installer downloads a private
Python 3.11 runtime with uv into `~/.local/share/dwinui/python` (or under
`XDG_DATA_HOME`). The system Python is unchanged. If an earlier attempt
created `~/dwinui-env` with an older Python, the installer keeps it and
uses `~/dwinui-env-py311` for the service instead.

### 2. Connect the display

Do one of these, matching how you wired the display.

#### Option 1: Raspberry Pi Pico over USB

1. Install [CircuitPython](https://circuitpython.org/board/raspberry_pi_pico/)
   on the Pico (tested with 10.3.1).
2. Copy `firmware/rp2040/boot.py` and `firmware/rp2040/code.py` to the
   `CIRCUITPY` drive.
3. Unplug the Pico, then plug it into the Klipper host. It shows up as
   `/dev/dwin`, which the default config already uses.

#### Option 2: The Raspberry Pi's GPIO header

```sh
~/klipper-dwin-ui/install/setup-pi-gpio.sh
sudo reboot
```

Then set the backend in `dwinui.conf`:

```ini
[display]
backend: pi
beeper_pwm: /sys/class/pwm/pwmchip0
```

#### Option 3: ESPHome bridge over Wi-Fi

Put the Klipper host and the ESPHome DWIN bridge on a network that passes IPv4
mDNS between them. In `dwinui.conf`, set:

```ini
[display]
backend: wifi
id: living_room_display
beep_on_click: false
```

Use the ID under `dwin:` in your ESPHome YAML. Give each bridge a unique ID.
dwinui browses `_dwin._tcp.local.` and matches the `dwin_display_id` TXT
record. It connects to the advertised address and port and discovers them
again after a disconnect. The serial port and baud settings apply to the
wired backends. Leave `beep_on_click` off when the ESPHome bridge plays its
own clicks. Printer notification tones still travel over the bridge.

With an ESPHome bridge that advertises a buzzer volume setting, use
**System → Buzzer volume** on the display. Changes use the same persistent
setting as the ESPHome volume slider.

On an existing installation, rerun `install/install.sh` after updating
the checkout to install the discovery dependency. The installer preserves
your config. After editing it, restart `dwinui` and check its journal for
`connected to Wi-Fi display` and `display handshake ok`.

### 3. Flash the font, icons and boot logo

This gives you the font, icons and Klipper boot logo you see in the
screenshots. Without it, dwinui uses the display's built-in font and shows
no icons. The pack goes onto the display itself, once, from a microSD card.
Creality's icons stay on the display, so stock firmware still works
afterwards.

> To skip this step, see [Without the asset pack](#without-the-asset-pack).

1. **Download
   [DWIN_SET.zip](https://github.com/andersevenrud/klipper-dwin-ui/releases/download/assets/DWIN_SET.zip)**
   and unzip it.
2. **Prepare a microSD card:**
   - Give it a single FAT32 partition of 8 GB or less, with 4 KB clusters
     (MBR partition table). On a bigger card, leave the rest unpartitioned.
     Larger partitions and bigger clusters are a common reason a flash
     fails.
   - Copy only the `DWIN_SET` folder to the card's root, and put nothing
     else on the card.
3. **Flash it:**
   - With the display unpowered, insert the card into the slot on the back
     of the display.
   - Power up. The screen turns **blue** while flashing, then **orange**
     when done.
   - Power off and remove the card.

### 4. Start it

```sh
sudo systemctl restart dwinui
journalctl -u dwinui -f        # look for "display handshake ok"
```

If the knob turns the wrong way, set `invert_encoder: true` under
`[display]`. Everything else in `dwinui.conf` (preheat presets, dimming,
feed rates) is commented.

Settings you change on the display itself are remembered across restarts.
That covers brightness, the jog step and the extrude length and speed.
They're stored in Moonraker's database and take priority over
`dwinui.conf`. **System → Reset display settings** goes back to the config
file.

### Updates

Add this to `moonraker.conf` to update dwinui from Mainsail/Fluidd:

```ini
[update_manager dwinui]
type: git_repo
path: ~/klipper-dwin-ui
origin: https://github.com/andersevenrud/klipper-dwin-ui.git
primary_branch: main
virtualenv: ~/dwinui-env
requirements: requirements.txt
managed_services: dwinui
```

Set `virtualenv` to the path printed by the installer if it differs from
`~/dwinui-env`.

### Uninstall

```sh
~/klipper-dwin-ui/install/uninstall.sh
```

This removes the service, the udev rule, the Moonraker service entry and
the virtualenv. It leaves your `dwinui.conf`, `moonraker.conf` and the
repository alone, and tells you what's left for you to delete.

## Controls

Everything works with the knob: **turn** it, **press** it, or **hold** it
down for about half a second (600 ms).

| Where | Turn | Press | Hold |
|---|---|---|---|
| Home screen | scroll the sensor list, if it has more sensors than fit | open the menu | — |
| Menu and lists | move the highlight | open or select it | go back |
| Editing a value (orange row) | change it; spin fast for bigger steps | save | cancel without saving |
| Jogging or Z offset (`◀▶` row) | move immediately | done | done |
| Dialogs | choose a button | confirm the choice | close |
| Printing screen | — | open the menu | — |
| After a print | — | choose Home or Reprint | — |

- **Holding:** it acts as soon as you've held long enough, so you don't need
  to let go first.
- **Going back without holding:** every list has a **← Back** row, and the
  menu has a **Back** tile.
- **Dimmed display:** after two minutes idle the backlight dims. The next
  turn or press only wakes it up, so nothing gets selected by accident.

You can change these in `dwinui.conf` under `[display]`:
- `long_press_ms`: how long to hold;
- `invert_encoder`: flips the turning direction;
- `dim_timeout`: idle time before dimming, in seconds; `0` turns dimming
  off.

## Font and icon pack

### Without the asset pack

If the display still has its stock files, set this in `dwinui.conf` and
restart dwinui:

```ini
[display]
custom_assets: false
```

dwinui then uses the display's built-in font and shows no icons. Symbols
fall back to plain characters: `←` becomes `<` and `°` a space.
Without this setting, those symbols show up as unrelated stock glyphs, and
icons may come out as garbage.

### Going back to stock

Flash the
[stock files](https://github.com/mriscoc/Ender3V2S1/tree/Ender3V2S1-Bugfix/display%20assets/stock)
the same way, then set `custom_assets: false`. Your printer's original
firmware works either way, because the pack leaves Creality's icons in
place.

### Building the pack yourself

In a clone of this repo, on any computer with Python 3.11 or newer:

```sh
pip install -e '.[sim]'
python tools/build_assets.py      # -> build/DWIN_SET
```

The script downloads the font and icon sources and checks them against
fixed checksums. The GitHub Action runs the same script to make the
download.

## More

[docs/technical.md](docs/technical.md) covers:
- the display protocol and the bridge protocol;
- the full connector pinout and where it comes from;
- the asset pack format;
- the architecture;
- the simulator, which lets you try the UI in a browser without hardware.

## License

MIT, see [LICENSE](LICENSE).

The asset pack is built from third-party work that isn't stored in this
repository; `tools/build_assets.py` downloads it:
- [Terminus Font](https://terminus-font.sourceforge.net/) (SIL Open Font
  License 1.1);
- [Tabler Icons](https://tabler.io/icons) (MIT);
- the [Klipper](https://github.com/Klipper3d/klipper) logo, used for the
  boot splash.

The print preview screenshot shows
[#3DBenchy](https://www.3dbenchy.com/) by Creative Tools (CC BY-ND 4.0).
