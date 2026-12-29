# Test log

What was tried on a camera, per patch. All own tests ran on two Olympus OM-D E-M1 Mark I bodies with firmware 4.6:
**body 1** (runs `focus-stacking` + `video-unlimited`) and **body 2** (test body; every own patch was flashed there).
The author flashed every build; this tool never flashes. Build names and hashes: `builds.md`.

Evidence labels:
- **Confirmed**: seen on body 1 or body 2 (clips measured with ffprobe/ffmpeg; USB values read with gphoto2).
- **Secondary**: reported by someone else on another body, with source and date.
- **Assumption**: inferred, not measured.

Not tested anywhere so far: other bodies, other firmware versions, playback of the clips on the camera.

## 2026-12-29: release 0.2.0, body 2

Three builds were flashed by the author on body 2 this day; the first was the first build with both successor
patches of 2026-12-17 and the first one without `usb-dev-peek` since 2026-12-21. Body confirmed by its serial number
over USB. Menu and display results are what the author saw and reported; two findings came with photos.

| Build | What | Result | Label |
|---|---|---|---|
| 0.2.0-rc1 (`4.6.9B0`) | USB: `d0de`, `d05f`, `d056`, `d0b3`–`d0b5`; `d0b6`–`d0b8` | 7.66 V, 29966, 25 then 26 after a clip, present; stock form again (no peek, no colour wheel) | Confirmed |
| 0.2.0-rc1 | remaining time and one Fine clip | see `bitrate-1080p-f75-n36-rt52` | Confirmed |
| 0.2.0-rc1 | → Function and ▼ Function menus (`button-unlock-arrows-33`) | 8 entries each, as stock: the patch had no effect | Confirmed |
| 0.2.0-rc1 | battery percent after leaving the button menu | once drawn as four smeared groups across the top (photo); clean again later, also next to the Wi-Fi icon | Confirmed |
| candidate `4.6.FBD` | arrow menus with own value list and maps, 33 values | 32 entries each; Peaking on → works; Magnify on ▼ shows no frame and blocks the controls for a few seconds | Confirmed |
| candidate `4.6.FBD` | battery percent with the fixed line width | clean on the display, after the button menu and in the viewfinder (42 %) | Confirmed |
| release-0.2.0 (`4.6.BF5`) | firmware screen | `4.6.BF5` | Confirmed |
| release-0.2.0 | → and ▼ menus, Peaking and AEL/AFL, then Flash and Drive, power off and on, battery percent after the button menu | all as expected ("ja alles da", one answer to the four questions) | Confirmed (author's summary, not counted by us) |

Cause of the stock menus: besides the value list, each arrow button has a rule that maps the stored value to the
value in effect, depending on the arrow pad setting (Off, AF Area, Direct Function). Its maps hold only the stock
values, and the menu hides a value without a map entry. Found in the om-emu emulator, where the stock firmware offers
8 functions, `button-unlock-arrows` 4, `button-unlock-arrows-33` 8, and own maps the full list. In the emulator
Magnify, MF, RAW, AF area Home and Multi Function leave MENU dead after one press on an arrow button; they are not in
`button-unlock-arrows-27`. Emulator only: the 22 other new functions pressed once each; Drive, ISO, WB, Flash and
Underwater cannot be run there, with the stock firmware either.

Cause of the smeared number (Assumption): the patch took the line width from the layer record; with 720 instead of
896 the emulator draws exactly the four groups of the photo. Which code leaves 720 there was not found, and the
value was not read on the camera. `osd-battery-percent-lv-b` uses the constant 896.

HDMI (2026-12-29, after the release): with the cable in, the camera goes straight to playback and shows no
battery percent there. Expected: the patch draws only in live view and the Super Control Panel, and the manual
says HDMI is playback only. The dial was on Movie.

USB with the release build (4.6.BF5, body 2, 2026-12-29, read through the running app): live view runs,
release count 29966 (`usb-shutter-count`), sensor temperature 29 (`usb-sensor-temp`), battery 7.55 V
(`usb-d0de-vbat`). USB only; these values are not available over Wi-Fi.

Not tested: a held arrow button, the arrow functions not named above on the
camera, body 1.

## 2026-12-29: rotation flag for movies, body 2

Body 2 flashed by the author with the build of the entry below + `video-rotation-flag` (`642ea56b…`; like that
build it holds the colour-wheel patch and cannot be rebuilt from main). Setup › Firmware shows `4.6.04B`, the tag
`apply` printed. Clips of about 5 s, Movie dial position, read from the card over USB and measured with ffprobe and
an atom dump:

| Camera held | Video track matrix | Shown upright by ffmpeg |
|---|---|---|
| landscape | identity (stock) | yes |
| portrait, shutter button down | 90° clockwise | yes |
| portrait, shutter button up | 90° counter-clockwise | yes |
| upside down | 180° | yes |
| landscape at the start, turned to portrait while recording | identity | start orientation counts |
| lens pointing at the ceiling | identity | no orientation to detect |

All files decode completely; audio and timecode tracks are as in clips of the build before; two stills (landscape,
portrait) carry their EXIF orientation as before. The author played the clips in the camera without a hang; the
camera's own playback ignores the flag and shows portrait clips lying on their side, as before. Label:
Confirmed. Before the flash: stock clips of the same body carry the identity matrix at this place, and a copy with
the 90° matrix written by hand plays upright in ffmpeg and the macOS preview; in the om-emu emulator the track setup
was entered with a made-up track object for every orientation value (a synthetic call: the emulator records no
movies). Not tested: clips over 4 GB, other movie formats and frame rates than the one set, other players and editors, body 1. Works the same over USB and Wi-Fi transfer by
design (the flag is in the file); the Wi-Fi transfer itself was not tried.

## 2026-12-29: build tag on the firmware screen, body 2

Body 2 flashed by the author with combo1-osd-peek-count-temp + `usb-colour-wheel-stage1` + `fw-screen-build-tag`
(`41592eef…`; the colour-wheel patch is not in this repository's main branch yet, so this hash cannot be rebuilt
from it). Menu › Setup › Firmware shows Body `4.6.474`; 474 is the tag `apply` printed for this patch set, and the
build differs from the one flashed before (`85a81059…`) only in the 82 bytes of this patch. Label: Confirmed (read
off the screen by the author). Not tested: other tags on a camera (the widest, `DDD`, only in the emulator), body 1,
a lens with its own version row, the EVF.

## 2026-12-29: build tag on the firmware screen: emulator

Before the camera test: in the om-emu emulator (model E109, patched block 0 of two builds:
the patch alone and combo1-osd-peek-count-temp + it), Menu › Setup › Firmware opens and the Body row shows the
version text followed by `.ACE` / `.FEC`, unclipped; OK returns to the menu, MENU to live view, no CPU fault reported.
The emulator shows the version as `0.0`, so the camera's `4.6` in front of the tag is an Assumption, as is the width
of the text on the real screen (the widest tag, `DDD`, just fits in the emulator; `-XXXX` was cut off on both sides).
To test on a camera: Menu › Setup › Firmware shows `4.6.XXX` with the tag `apply` printed; Lens row unchanged; the
camera still accepts a firmware file (restore).

## 2026-12-21: note on body numbers

On 2026-12-21 the author found that body 1 shows no battery %: the OSD tests of 2026-12-17/18 and the peek tests
ran on body 2, not body 1 as first logged. Body 1 most likely still runs combo1
(its serial number was read in the 2026-12-16 tests). Entries above and below are corrected.

## 2026-12-21: sensor temperature over USB, body 2

Body 2 flashed by the author with combo1 + `osd-battery-percent-lv` + `usb-dev-peek` + `usb-shutter-count` +
`usb-sensor-temp` (`2d7ac437…`). `d056` reports UINT32, read only; its low 16 bits (signed) equal the word at
0xa0a57918 read by peek: 29 (idle), 29 (10 s later), 30 (live view). `d05f` still equals the peek counter (29823;
no drop across this flash). Label: Confirmed. Assumption: the unit is °C (not compared with a thermometer).
Not tested: the patch without `usb-dev-peek`, body 1, values below 0 °C.

## 2026-12-21: release count over USB, body 2

Body 2 flashed by the author with combo1 + `osd-battery-percent-lv` + `usb-dev-peek` + `usb-shutter-count`
(`548daae0…`). `d05f` reports UINT32, read only, range form; value 29822 = the word at 0x6099fd2c read by peek.
One silent single shot: 29822 → 29823 (`d05f` and peek). Label: Confirmed. Note: before this flash peek had read
29824, after it 29822; the camera may keep the latest counts only in RAM for a while (Assumption). Not tested:
the patch without `usb-dev-peek`, body 1, a power cycle.

## 2026-12-21: USB peek (dev only), body 2

Body 2 flashed by the author with combo1 + `osd-battery-percent-lv` + `usb-dev-peek` plus one extra test edit (a
marker on `d0b2` to prove the flash took; not in this repository). Selftest over USB (PC mode):
`d0b2` marker present; `d0b6`/`d0b7` report UINT32; reading the patch's own code word gives the expected value
(0xa01c85fc); a ROM address and a misaligned address read 0; the sum of the four battery ADC words read by peek
(3286) matches `d0de` (3283). Label: Confirmed. Not tested: the build without the marker, body 2, long sessions.
Note: the update file must be in `DCOLYMP/E1099999.BIN` on the card; three earlier attempts with the file in the
card root did nothing (the camera kept the old firmware).

## 2026-12-18: battery % on screen, body 2 (was logged as body 1)

Body 2 flashed by the author from combo1 to combo1 + `osd-battery-percent-lv` (`e2480307…`). In live view and the Super
Control Panel the battery level shows as NN% top left (stock battery icon off). No flicker (an earlier draft that first
cleared the box and then drew it flickered on body 1). Info button: the number disappears at "image only" and comes back
at the next level; SCP always shows it. LV Info settings at default. Label: Confirmed. Not tested: other LV Info settings,
EVF, the HLD-7 grip with this build, how close the percent follows the camera's own level, body 2.

## 2026-12-16: all nine patches on body 1

Body 1 flashed by the author from `focus-stacking` + `video-unlimited` (`f054725d…`) to all nine patches (combo1, `28448adc…`).
Camera boots; first USB connect without a freeze. Menus: Sleep 15 sec, LCD Backlight 5 sec, → and ▼ freely assignable,
Focus Stacking present (author). USB read-only: `d0de` 3184 / 3182 at battery display 100 % (≈ 7.75 V, a pack not quite full);
rows `d0b3` (0–17), `d0b4` (0–29), `d0b5` (−4…+3) present. Movies, 1080p 29.97p: FHD Fine 11 s, level 5.0, average
62.3 Mbps (per second median 60.5, max 72.2); FHD Normal 16.5 s, level 4.1, average 36.2 Mbps (median 36.5, max 38.9);
both decode fully. Label: Confirmed. Note: the Fine clip runs above the 58 Mbps seen on body 2 and above the
~63 Mbps encoder constant for short stretches, without errors.

Same day, body 2: flashed back from combo1 to the untouched original (`0fa4b14c…`) from an 8 GB FAT32 card, OK held at
power-on, about 1:15 min, lamp blinks when done; stock menus again (Sleep 1 min, Backlight 8 sec). Label: Confirmed.

## focus-stacking

| Date | Body | Build | What | Result | Label |
|---|---|---|---|---|---|
| before 2026-11-28 (not recorded) | 1 | body 1 file | Focus Stacking in the menu | present and works | Confirmed |
| 2026-11-29 | 2 | body2-pc | Mode A, f/22, M.Zuiko 14-42 EZ, step 5, over USB | 8 frames + merged JPG, 17.8 s | Confirmed |
| 2026-12-16 | 2 | each body-2 build | still in the menu after each flash | present | Confirmed |

Not checked: sharpness of the merged picture; which lenses the stock firmware lists.

## video-unlimited

| Date | Body | Build | What | Result | Label |
|---|---|---|---|---|---|
| not recorded | 1 and 2 | body 1 file, body2-pc | 29:59 limit gone | no clip longer than 29:59 found; the longest on the body-2 card (2026-12-16) is 14:28 | Assumption (patch bytes match the xdel file; not verified) |
| 2026-12-16 | 2 | f75n36 | FHD Fine 30p, left untouched ≥ 15 min | one file, 14:28 min, 4,205,465,180 B; the camera stopped by itself just under 4 GiB, no second file | Confirmed |
| 2026-12-13 (reported) | Ash's bodies | same 12 bytes | 1080 24p, external power | stopped at about 21 min with one 4 GB file, no next file | Secondary (Ash, research notes 2026-12-13) |

The 4 GiB file stop stays. At 1080p bitrates a clip reaches 4 GiB before 30 min, so the patch can only matter at
lower bitrates (HD). A recording longer than 30 min has not been made on our bodies yet.

## usb-color-creator, usb-partial-color

| Date | Body | Build | What | Result | Label |
|---|---|---|---|---|---|
| 2026-11-28 | 2 | body2-cc, then body2-pc | E-M1 Capture over USB, Picture Mode Color Creator, mode P | hue and saturation read and set; WB reads AUTO | Confirmed |
| 2026-11-28 | 2 | body2-pc | Partial Color | colour Blue set, read back, visible in live view | Confirmed |
| 2026-11-29 | 1 | body 1 file | read-only USB | stock rows (no colour rows), as expected | Confirmed |

The set handler has no range check (found in an emulator run, 2026-11-24): a client must clamp hue 0–29 and
saturation −4…+3. Label: Confirmed (emulator), not tried on the camera with values out of range.

## sleep-15s

| Date | Body | Build | What | Result | Label |
|---|---|---|---|---|---|
| 2026-12-07 | 2 | body2-base | Sleep menu | shows "15sec" | Confirmed |
| 2026-12-16 | 2 | apo1m test build | timing by hand | sleep after about 15 s (lens retracts) | Confirmed |

## backlight-5s

| Date | Body | Build | What | Result | Label |
|---|---|---|---|---|---|
| 2026-12-16 | 2 | body2-base + backlight-5s | menu and timing | menu "5sec"; screen dims after about 5 s; Focus Stacking, Sleep 15 s and USB colour rows still there | Confirmed |

The updater read the file from an exFAT card (238 GB).

## button-unlock-arrows

| Date | Body | Build | What | Result | Label |
|---|---|---|---|---|---|
| 2026-12-16 | 2 | body2-base + button-unlock-arrows | → and ▼ set to Off before the flash, then assigned | logged as "both take any of the 29 functions"; **withdrawn 2026-12-29**: the menu cannot have offered 29 (see "release 0.2.0" above); what was really seen is not known | Withdrawn |

## button-unlock-arrows-33

Flashed 2026-12-29 in 0.2.0-rc1: both menus offer the 8 stock functions. Superseded.

## button-unlock-arrows-27

See "2026-12-29: release 0.2.0" above.

## bitrate-1080p-f75-n36-rt52

| Date | Body | Build | What | Result | Label |
|---|---|---|---|---|---|
| 2026-12-29 | 2 | release-0.2.0 | remaining time in FHD Fine 25p, empty 8 GB card | 19 min; 19.2 expected from 52 Mbps, about 13 from 75 | Confirmed (display read by the author) |
| 2026-12-29 | 2 | release-0.2.0 | one FHD Fine 25p clip, 20.2 s, static subject, over USB | 31.8 Mbps average, 36.1 peak per second, level 5.0, full decode, no rotation in landscape | Confirmed |

The clip is below the 37–58 Mbps of the clips in the table below; the subject did not move. Level 5.0 is what the
camera picks above 50 Mbps, so the 75 Mbps cap is very likely active (Assumption until a clip with motion is measured).
Not tested: 30p and 24p remaining time, Normal.

## bitrate-1080p-f75-n36

The cap was raised step by step on body 2 (builds on the body-2 base). Video bitrate measured from the clips.

| Date | Build | Clip | Average | Peak (per second) | H.264 level | Label |
|---|---|---|---|---|---|---|
| 2026-12-16 | Fine 36 | FHD F 25p, 2:06 min | 34.4 Mbps | – | – | Confirmed |
| 2026-12-16 | Fine 48 | FHD F 25p, 2:08 min | 37.6 Mbps | 49.3 Mbps | 4.1 | Confirmed |
| 2026-12-16 | Fine 56 | FHD F 25p, 2:03 min | 41.1 Mbps | 59.2 Mbps | 5.0 | Confirmed |
| 2026-12-16 | Fine 75 | FHD F 25p, 2:33 min | 44.3 Mbps | 65.4 Mbps | 5.0 | Confirmed |
| 2026-12-16 | Fine 75 | 10:04 min, real use | 30.4 Mbps | 71.9 Mbps | 5.0 | Confirmed |
| 2026-12-16 | F 56 / N 36 | FHD N 30p, 1:07 min | 36.1 Mbps | 43.0 Mbps | 4.1 | Confirmed |
| 2026-12-16 | F 56 / N 36 | FHD F 30p, 1:09 min | 55.4 Mbps | 59.4 Mbps | 5.0 | Confirmed |
| 2026-12-16 | F 75 / N 36 | FHD F 30p, 14:28 min (4 GiB test above) | 37.2 Mbps | 47.6 Mbps | – | Confirmed |
| 2026-12-16 | combo1 | FHD F 30p, 4 s | 38.6 Mbps | – | 5.0 | Confirmed |
| 2026-12-16 | combo1 | FHD N 30p, 4.5 s | 33.2 Mbps | – | 4.1 | Confirmed |
| 2026-12-16 | combo1 | FHD F 24p, 21 s | 30.7 Mbps | – | 5.0 | Confirmed |
| 2026-12-16 | combo1 | FHD N 24p, 16 s | 30.6 Mbps | – | 4.1 | Confirmed |

All clips: every frame present, full decode without errors. With an art filter the cap applies too (Fine 56:
47.3 Mbps average over 22 s). The camera picks H.264 level 5.0 by itself above 50 Mbps. The encoder stays well
below 75 Mbps (sustained about 58 Mbps); a fixed encoder constant 63000 may be the reason (Assumption, from a static
read of the firmware). Not tested: 25p Normal, HD sizes, 60p, a slow card.

## usb-d0de-vbat

| Date | Body | Build | What | Result | Label |
|---|---|---|---|---|---|
| 2026-12-16 | 2 | first stub (rejected, see `decisions.md`) | `d0de` read six times with full, near-empty, body and grip batteries | value did not follow the battery; the stub ran but read the battery thermistors | Confirmed |
| 2026-12-16 | 2 | body2-base + usb-d0de-vbat | `d0de` with full, near-empty, body and grip batteries; multimeter at rest | value follows the battery; body and grip read the same scale | Confirmed |
| 2026-12-16 | 2 | same | calibration, 3 points + 1 check | V ≈ value × 0.002445 (zero offset); check: 7.96 V measured, 7.96 V from the formula | Confirmed (readings under light load, multimeter at rest) |
| 2026-12-16 | 2 | combo1 | `d0de` | 3227, 3225 ≈ 7.89 V, display 100 % | Confirmed |

Flashed with USB unplugged. Open: low-battery cutoff value, whether the value updates live while connected.

## combo1 (all nine patches)

| Date | Body | What | Result | Label |
|---|---|---|---|---|
| 2026-12-16 | 2 | flash, boot, menus, clips and `d0de` above | works ("ok klappt", author) | Confirmed |

## Builds that were tried and not kept

| Date | Body | Build | Result | Label |
|---|---|---|---|---|
| 2026-12-16 | 2 | Auto Power Off list 1/30/60/240 min (decoded `0x5c9bb0`, labels `0xe16370`, `0xe17814`) | menu shows "1 min"; no power-off seen (after 4 min a half-press still woke the camera) | Confirmed |
| 2026-12-16 | 2 | Fine 36, 48, 56, 75 and F 56 / N 36 | steps toward the kept cap, results in the bitrate table | Confirmed |
| 2026-12-16 | 2 | first `d0de` stub (25 bytes at decoded `0x26ff0`) | read the wrong values, see above | Confirmed |

The bytes of these builds are not in `patches.json` (`decisions.md`).
