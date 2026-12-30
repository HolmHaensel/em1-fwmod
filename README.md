# E-M1 firmware patch tool

Byte patches for the **Olympus OM-D E-M1 (Mark I), firmware 4.6**, for use with the E-M1 Capture app.
This repository contains **no firmware**. It contains offsets, bytes and a script that patches the
original file **you** downloaded yourself.

## Read this first

- Modifying firmware can make a camera unusable. You do it at your own risk; there is no warranty of any kind.
- Tested so far on two E-M1 Mark I bodies with firmware 4.6, nothing else. Other camera models or firmware versions: do
  not use. Other E-M1 Mark I bodies are untested; if you want to test on yours, see `CONTRIBUTING.md`.
- The manufacturer's firmware licence restricts modifying firmware. Check what applies to you before you use this.
- This tool only writes a file. It never talks to a camera and never flashes anything.
- Not affiliated with or endorsed by OM Digital Solutions or Olympus. Names are used only to say which camera this is for.

## What it looks like

| Battery level in percent in live view (`osd-battery-percent-lv-b`) |
|---|
| ![Live view on the camera display with a green 41% at the top left](docs/img/battery-percent-live-view.jpg) |

Photo of the display of an E-M1 Mark I, 2026-12-29.

| The 27 choices for ▼ and → (`button-unlock-arrows-27`) | One choice as the camera shows it |
|---|---|
| ![Grid of the 27 functions the arrow buttons can take](docs/img/arrow-functions-27.png) | ![Menu screen "▼ Function" with Peaking selected](docs/img/arrow-function-peaking.png) |

Both rendered in the [om-emu emulator](#emulator) from the release 0.2.0 build, not photos. The grid is a montage:
the camera shows one choice at a time.

## What it does

1. Checks that your input is exactly the original E-M1 4.6 file (SHA-256 `0fa4b14c…1339`) and has the E-M1 model bytes.
2. Checks every byte it is about to change.
3. Applies the chosen patches inside the decoded main block, repairs the block checksum, writes a **new** file.
4. Checks the result with the same container and checksum test as the original. It never overwrites your original
   and refuses to replace an existing output file unless you say `--force`.

## Use

```sh
python3 em1fwmod.py list
python3 em1fwmod.py apply OLY_E_109_4600_0000_0000.BIN --patch usb-color-creator --patch usb-partial-color \
  --patch sleep-15s
python3 em1fwmod.py check E1099999.BIN   # checks every block, names known builds
```

Python 3.8+, standard library only. Offline test: `python3 -m unittest discover -s tests` (the real-file tests run
only with the original firmware, named by `EM1_FIRMWARE` or in `../firmware/`; CI runs the rest).

## Emulator

[HolmHaensel/om-emu](https://github.com/HolmHaensel/om-emu) is a fork of flatpanda's
[om-emu](https://github.com/flatpanda/om-emu) (MIT) that starts the E-M1 firmware 4.6 on your computer, so you can look at the
menus and the Super Control Panel of a patched file without a camera. It needs node 22 and your own firmware file:
[how to run it, and what it cannot show](https://github.com/HolmHaensel/om-emu/blob/e109/docs/e109-fork.md).
A pass there does not mean that a file is safe to flash, and it does not replace a camera test.

## Contributing

Camera tests, fixes and new patches are welcome: start with [`CONTRIBUTING.md`](CONTRIBUTING.md). Addresses, free code space
and the disassembler: [`docs/developing.md`](docs/developing.md).

## Patches

Test results per patch: [`docs/test-log.md`](docs/test-log.md). Builds and hashes: [`docs/builds.md`](docs/builds.md).
Why something is in or out: [`docs/decisions.md`](docs/decisions.md). Changes: [`CHANGELOG.md`](CHANGELOG.md).

| Id | Effect | Origin | Status |
|---|---|---|---|
| `usb-color-creator` | Color Creator hue (0-29) and saturation (-4..+3) over USB (PTP `d0b4`, `d0b5`) | this project | camera-tested (two bodies, 4.6) |
| `usb-partial-color` | Partial Color hue (0-17) over USB (PTP `d0b3`) | this project | camera-tested (two bodies, 4.6) |
| `focus-stacking` | Focus Stacking with any lens: removes the lens list check (stock: listed lenses only; results with other lenses not verified) | **xdel** (see Credits) | camera-tested (two bodies, 4.6) |
| `video-unlimited` | video without the 29:59 limit (the 4 GB FAT32 file size limit still applies) | **xdel** (see Credits) | runs on two bodies (4.6); no clip over 29:59 recorded yet, so the limit removal is not verified |
| `sleep-15s` | Sleep offers 15 sec instead of 1 min (menu label included) | this project | camera-tested (two bodies, 4.6) |
| `backlight-5s` | LCD Backlight offers 5 sec instead of 8 sec (menu label included) | this project | camera-tested (two bodies, 4.6) |
| `button-unlock-arrows` | meant to open → and ▼ for the 29 button functions; **does not work as described**: a second table in the firmware hides every function it does not know (found 2026-12-29) | this project | superseded, kept to rebuild flashed files |
| `button-unlock-arrows-33` | second try with 33 functions; on the camera both menus still offered only the 8 stock functions | this project | superseded, never released |
| `button-unlock-arrows-27` | → and ▼ take 27 button functions (Peaking, ISO, WB, HDR, BKT, Preview, AEL/AFL, …). Left out on purpose: Magnify, MF, RAW, AF area Home and Multi Function, which block the controls for some seconds on these buttons | this project | camera-tested (body 2, 4.6: menus, Peaking, AEL/AFL, Flash, Drive; the other functions in the emulator only) |
| `bitrate-1080p-f75-n36` | 1080p movie bitrate cap Fine 24 → 75 Mbps, Normal 16 → 36 Mbps (measured: Fine about 37–58 Mbps sustained) | this project | camera-tested (two bodies, 4.6: 30p Fine and Normal on both; 24p, 25p Fine on one) |
| `bitrate-1080p-f75-n36-rt52` | successor of `bitrate-1080p-f75-n36`: same recording cap, but the remaining-time display counts Fine as 52 Mbps instead of 75 (52 is an estimate) | this project | camera-tested (body 2, 4.6: 8 GB card shows 19 min in Fine, 19.2 expected; one Fine 25p clip) |
| `fw-screen-build-tag` | Setup › Firmware shows the Body version as `4.6.XXX`; XXX is a 3-character tag of the patch set in this build (`apply` prints it), so you can tell which build a body runs. Display only: the version number, the updater and EXIF are unchanged; 68 bytes of code | this project (idea: Caduceus, see Credits) | camera-tested (body 2, 4.6) |
| `video-rotation-flag` | Movies recorded in portrait or upside down carry the rotation in the file (video track matrix), so players show them upright. Orientation is taken at the start of the recording; landscape clips are unchanged; the camera's own playback still shows portrait clips on their side; 125 bytes of code | this project (idea: Caduceus, see Credits) | camera-tested (body 2, 4.6) |
| `usb-sensor-temp` | sensor temperature over USB (PTP `d056`, low 16 bits = signed °C; stock `d056` says whether the level-gauge pitch is valid, read by no known app); 13 bytes of code | this project | camera-tested (body 2) |
| `usb-shutter-count` | release count over USB (every release, silent shutter included) (PTP `d05f`, UINT32, read only; stock `d05f` is a fixed 5000 no known app reads); 13 bytes of code | this project | camera-tested (body 2, 4.6) |
| `usb-dev-peek` | **dev only** (needs `--dev`): read camera RAM over USB, `d0b6` = address, `d0b7` = the 32-bit word there (RAM only, 4-aligned, else 0); a debug tool for finding new values, not for a normal camera | this project | camera-tested (body 2, 4.6) |
| `usb-d0de-vbat` | battery voltage over USB (PTP `d0de`, volts ≈ value × 0.002445); adds 35 bytes of code | this project | camera-tested (two bodies, 4.6) |
| `osd-battery-percent-lv-b` | Live view and Super Control Panel show the battery as `NN%` top left instead of the battery icon (green, red below 10 %; hidden with Info "image only"). Digits are read from your own firmware file at build time | this project (look inspired by the fenykl mod, see `patches.json`) | camera-tested (body 2, 4.6: display and viewfinder; over HDMI the camera goes straight to playback, where the patch draws nothing (seen 2026-12-29, as the manual says; dial on Movie)) |
| `osd-battery-percent-lv` | first version of the battery percent display; the number was once smeared across the top of the screen after leaving a menu | this project | superseded, never released |

Superseded patches stay only so that flashed builds can be rebuilt. A patch and its successor change the same bytes;
the tool refuses to combine them. Use the successor.

**Correction to release 0.1.0 (2026-12-29):** `button-unlock-arrows` was listed as camera-tested with "any of the 29
button functions". That was wrong. The firmware has a second table that maps the stored value of an arrow button to
the value in effect, and it knows only the stock functions, so the menu hides the others (in the emulator it offers
4 functions with that patch). How the wrong log entry of 2026-12-16 came about is not known. `button-unlock-arrows-27` extends
both tables. If you flashed 0.1.0, nothing is damaged: the buttons just offer fewer functions than promised.

With `bitrate-1080p-f75-n36` the camera estimates the remaining movie time on the card from 75 Mbps, so it shows
about a third less than the real time in Fine. `bitrate-1080p-f75-n36-rt52` changes only the table the estimate reads;
the recording cap is in a different table and stays at 75. 52 Mbps is a guess at the sustained Fine bitrate, not a
measurement: clips measured so far averaged 30–62 Mbps, so the display is a rough guide.

`button-unlock-arrows-27`: five functions of the other buttons are left out because on → and ▼ they block the
controls for a few seconds (Magnify seen on the camera, where it also did nothing; the other four in the emulator
only; probably the button release never arrives). With the arrow pad set to Direct Function, Off and AF Area can now
be chosen for → and ▼ too. Before going back to a firmware without this patch, set → and ▼ to Flash, Drive, ISO or WB.

The two USB patches rewrite unused rows of the USB property table and are independent of the two xdel patches.
The first five together build the file the author's second body ran until 2026-12-16. All patches that were
current on 2026-12-29 except the dev-only one build release 0.2.0 (`7eda7843…`, firmware screen `4.6.BF5`), which that
body runs since that day (checked by a test; the patch set is in `INSTALL.md`).

With `sleep-15s`, set Sleep to 3 min in the camera before flashing it and before going back, so that no stored
value is missing from the new list.

The same applies to `backlight-5s` (set LCD Backlight to 30 sec, 1 min or Hold). `bitrate-1080p-f75-n36-rt52`: use a
fast card; files still stop at 4 GB.
`usb-d0de-vbat` is a small code patch, not a table change: flash it with USB unplugged.

## Credits

`focus-stacking` and `video-unlimited` are not our work. The same bytes are in the patched E-M1 4.6 file from the
**xdel** collection of Olympus firmware files, http://xdel.ru/downloads/olympus-firmware/ (file `patched/e-m1_v46.rar`).
The original author is not known to us. If you know who made these patches, please tell us so we can credit them.
The container format was documented by Altsoph and mx3 (CHDK forum thread 2471).
The emulator is [om-emu](https://github.com/flatpanda/om-emu) by flatpanda (MIT); no code from it is in this repository.
The ideas of `fw-screen-build-tag` and `video-rotation-flag` come from the firmware-screen label and the vertical-video flag of [Caduceus](https://github.com/cakelesscoder/caduceus-ep7)
for the Olympus PEN E-P7 by cakelesscoder (Apache-2.0); the code here is our own, for the E-M1.
Thanks to **Ash**, an independent researcher, for tests on his own E-M1 Mark I bodies and for research notes
shared with this project, among them the report that `video-unlimited` still stops at the 4 GB file limit with no
next file. His results come from his bodies, not from the bodies the patches here were tested on.

## Licence

- Apache-2.0 (`LICENSE`, `NOTICE`): script, tests, docs and the patches marked "Own work".
- Not covered: `focus-stacking` and `video-unlimited` (xdel, terms unknown) and any Olympus firmware.

## Putting the file on the camera

Step by step, including the way back to the original firmware: [`INSTALL.md`](INSTALL.md).
