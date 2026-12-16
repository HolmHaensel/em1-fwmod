# E-M1 firmware patch tool (draft, local only)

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
python3 em1fwmod.py apply OLY_E_109_4600_0000_0000.BIN --patch focus-stacking --patch video-unlimited \
  --patch usb-color-creator --patch usb-partial-color
python3 em1fwmod.py check E1099999.BIN
```

Python 3.8+, standard library only. Offline test: `python3 tests/test_em1fwmod.py` (the real-file tests run only
if the original firmware is in `../firmware/`).

## Patches

Test results per patch: [`docs/test-log.md`](docs/test-log.md). Builds and hashes: [`docs/builds.md`](docs/builds.md).
Why something is in or out: [`docs/decisions.md`](docs/decisions.md). Changes: [`CHANGELOG.md`](CHANGELOG.md).

| Id | Effect | Origin | Status |
|---|---|---|---|
| `usb-color-creator` | Color Creator hue (0-29) and saturation (-4..+3) over USB (PTP `d0b4`, `d0b5`) | this project | camera-tested (one body, 4.6) |
| `usb-partial-color` | Partial Color hue (0-17) over USB (PTP `d0b3`) | this project | camera-tested (one body, 4.6) |
| `focus-stacking` | Focus Stacking with any lens: removes the lens list check (stock: listed lenses only; results with other lenses not verified) | **xdel** (see Credits) | camera-tested (two bodies, 4.6) |
| `video-unlimited` | video without the 29:59 limit (the 4 GB FAT32 file size limit still applies) | **xdel** (see Credits) | runs on two bodies (4.6); no clip over 29:59 recorded yet, so the limit removal is not verified |
| `sleep-15s` | Sleep offers 15 sec instead of 1 min (menu label included) | this project | camera-tested (one body, 4.6) |
| `backlight-5s` | LCD Backlight offers 5 sec instead of 8 sec (menu label included) | this project | camera-tested (one body, 4.6) |
| `button-unlock-arrows` | the → and ▼ buttons can take any of the 29 button functions | this project | camera-tested (one body, 4.6) |
| `bitrate-1080p-f75-n36` | 1080p movie bitrate cap Fine 24 → 75 Mbps, Normal 16 → 36 Mbps (measured: Fine about 37–58 Mbps sustained) | this project | camera-tested (one body, 4.6: 30p, 24p, 25p Fine) |
| `usb-d0de-vbat` | battery voltage over USB (PTP `d0de`, volts ≈ value × 0.002445); adds 35 bytes of code | this project | camera-tested (one body, 4.6) |

The two USB patches rewrite unused rows of the USB property table and are independent of the two xdel patches.
The first five together build the file the author's second body ran until 2026-12-16; all nine together build
the file it runs now (both checked by a test). The four newest patches were flashed one at a time before they were
combined, and none of them needs the xdel bytes.

With `sleep-15s`, set Sleep to 3 min in the camera before flashing it and before going back, so that no stored
value is missing from the new list.

The same applies to `backlight-5s` (set LCD Backlight to 30 sec, 1 min or Hold) and `button-unlock-arrows`
(set → and ▼ to ISO, WB, AF Area or Off). `bitrate-1080p-f75-n36`: use a fast card; files still stop at 4 GB.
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

Not written yet. The author has to describe the way he flashed it himself, step by step, including how to go back
to the original firmware. Do not publish without that section.

## Open before publishing

1. **xdel:** permission or terms for the two third-party patches, and the original author if it can be found. Until then
   the two patches can be taken out (the USB patches work without them, only Focus Stacking with unlisted lenses and unlimited video need them).
2. ~~Licence for the code~~: Apache-2.0 (2026-12-01).
3. Flashing and restore instructions (`INSTALL.md`, to be completed by the author).
4. Legal check of the firmware licence before the repository is made public.
