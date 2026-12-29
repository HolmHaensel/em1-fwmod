# E-M1 firmware patch tool

Byte patches for the **Olympus OM-D E-M1 (Mark I), firmware 4.6**, for use with the E-M1 Capture app.
This repository contains **no firmware**. It contains offsets, bytes and a script that patches the
original file **you** downloaded yourself.

## Read this first

- Modifying firmware can make a camera unusable. You do it at your own risk; there is no warranty of any kind.
- Tested so far on two E-M1 Mark I bodies with firmware 4.6, nothing else. Other bodies, other firmware: do not use.
- The manufacturer's firmware licence restricts modifying firmware. Check what applies to you before you use this.
- This tool only writes a file. It never talks to a camera and never flashes anything.
- Not affiliated with or endorsed by OM Digital Solutions or Olympus. Names are used only to say which camera this is for.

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
only if the original firmware is in `../firmware/`; CI runs the rest).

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
| `button-unlock-arrows` | the → and ▼ buttons can take any of the 29 button functions | this project | camera-tested (two bodies, 4.6) |
| `button-unlock-arrows-33` | successor of `button-unlock-arrows`: → and ▼ take any of 33 functions (the 29 plus Flash, Drive and the two other arrow-only ones), so the stock settings stay valid | this project | **not camera-tested** |
| `bitrate-1080p-f75-n36` | 1080p movie bitrate cap Fine 24 → 75 Mbps, Normal 16 → 36 Mbps (measured: Fine about 37–58 Mbps sustained) | this project | camera-tested (two bodies, 4.6: 30p Fine and Normal on both; 24p, 25p Fine on one) |
| `bitrate-1080p-f75-n36-rt52` | successor of `bitrate-1080p-f75-n36`: same recording cap, but the remaining-time display counts Fine as 52 Mbps instead of 75 (52 is an estimate) | this project | **not camera-tested** (recording bytes as the camera-tested patch) |
| `usb-sensor-temp` | sensor temperature over USB (PTP `d056`, low 16 bits = signed °C; stock `d056` says whether the level-gauge pitch is valid, read by no known app); 13 bytes of code | this project | camera-tested (body 2) |
| `usb-shutter-count` | release count over USB (every release, silent shutter included) (PTP `d05f`, UINT32, read only; stock `d05f` is a fixed 5000 no known app reads); 13 bytes of code | this project | camera-tested (body 2, 4.6) |
| `usb-dev-peek` | **dev only** (needs `--dev`): read camera RAM over USB, `d0b6` = address, `d0b7` = the 32-bit word there (RAM only, 4-aligned, else 0); a debug tool for finding new values, not for a normal camera | this project | camera-tested (body 2, 4.6) |
| `usb-dev-dump` | **dev only** (needs `--dev`, requires `usb-dev-peek`): read a block of camera RAM over USB, `d0b6` = start address, `d0b8` = length, vendor opcode `0x949f` returns the block in the data phase (same RAM whitelist as peek, 64 KiB cap per transaction); a debug tool for dumping whole ranges, not for a normal camera | this project | emulator-tested (om-emu); camera (body 2, 2026-12-21): not working yet — the length-in-d1 fix changed the symptom but the data phase still stalls; needs more RE (data-phase setup path) |
| `test-hsl-color-table-portrait` | **test only** (needs `--dev`): Picture Mode Portrait and e-Portrait (and seven scene-mode words that share their slots) use the unused 12-sector colour table at decoded `0x607b28` (two pointers, no code); shows whether the image processor takes this table | this project | camera-tested (body 2, 2026-12-21): boots, Portrait changes as predicted; test build only |
| `usb-colour-wheel-stage1` | **dev only** (needs `--dev`): in Color Creator mode the camera can use an own 12-sector colour table; sector values are set over USB (`d0b8`), off until switched on, lost at power-off. Not together with `usb-dev-dump` | this project | not camera-tested (emulator only) |
| `usb-d0de-vbat` | battery voltage over USB (PTP `d0de`, volts ≈ value × 0.002445); adds 35 bytes of code | this project | camera-tested (two bodies, 4.6) |

`button-unlock-arrows` and `bitrate-1080p-f75-n36` are superseded by their `-33` and `-rt52` successors and stay only
so that the flashed builds can be rebuilt. A patch and its successor change the same bytes; the tool refuses to combine
them. Use one or the other.

With `bitrate-1080p-f75-n36` the camera estimates the remaining movie time on the card from 75 Mbps, so it shows
about a third of the real time in Fine. `bitrate-1080p-f75-n36-rt52` changes only the table the estimate reads
(static read of the firmware; the recording cap is in a different table and stays at 75). 52 Mbps is a guess at the
sustained Fine bitrate, not a measurement: clips measured so far averaged 30–62 Mbps, so the display is a rough guide.

With `button-unlock-arrows` some functions on → and ▼ (Flash, Drive and two more) were lost, and a body set to the
stock Flash or Drive had to be changed before flashing. `button-unlock-arrows-33` adds these four back. A static read
suggests that a few of the 29 functions (among them the values 2009, 44, 684, and 568 on →) can be chosen but do
nothing when the button is pressed (Assumption, applies to both versions).

The two USB patches rewrite unused rows of the USB property table and are independent of the two xdel patches.
The first five together build the file the author's second body ran until 2026-12-16; all nine together build
the file it runs now (both checked by a test). The four newest patches were flashed one at a time before they were
combined, and none of them needs the xdel bytes.

With `sleep-15s`, set Sleep to 3 min in the camera before flashing it and before going back, so that no stored
value is missing from the new list.

The same applies to `backlight-5s` (set LCD Backlight to 30 sec, 1 min or Hold) and `button-unlock-arrows`
(set → and ▼ to ISO, WB, AF Area or Off). With `button-unlock-arrows-33` no change is needed before flashing it; before
going back to a firmware without it, set → and ▼ to Flash, Drive, ISO, WB, AF Area or Off (a stock value). `bitrate-1080p-f75-n36`: use a fast card; files still stop at 4 GB.
`usb-d0de-vbat` is a small code patch, not a table change: flash it with USB unplugged.

## Credits

`focus-stacking` and `video-unlimited` are not our work. The same bytes are in the patched E-M1 4.6 file from the
**xdel** collection of Olympus firmware files, http://xdel.ru/downloads/olympus-firmware/ (file `patched/e-m1_v46.rar`).
The original author is not known to us. If you know who made these patches, please tell us so we can credit them.
The container format was documented by Altsoph and mx3 (CHDK forum thread 2471).
Thanks to **Ash**, an independent researcher, for tests on his own E-M1 Mark I bodies and for research notes
shared with this project, among them the report that `video-unlimited` still stops at the 4 GB file limit with no
next file. His results come from his bodies, not from the bodies the patches here were tested on.

## Licence

- Apache-2.0 (`LICENSE`, `NOTICE`): script, tests, docs and the patches marked "Own work".
- Not covered: `focus-stacking` and `video-unlimited` (xdel, terms unknown) and any Olympus firmware.

## Putting the file on the camera

Step by step, including the way back to the original firmware: [`INSTALL.md`](INSTALL.md).
