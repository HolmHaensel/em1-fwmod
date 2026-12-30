# Changelog

One entry per day with a change. Patch ids as in `patches.json`. Test results: `docs/test-log.md`.
Builds and their hashes: `docs/builds.md`. Why something is in or out: `docs/decisions.md`.

## 2026-12-30

### Added
- `CONTRIBUTING.md`, `docs/developing.md` (addresses, code space in use, USB property record, disassembler), forms for
  issues and a pull request template. No patch changed.
- Tests that check `patches.json` without the firmware: complete entries, unchanged patches of release 0.2.0, no shared bytes except between a patch and its
  successor, golden hashes of known patches only, and the code-space table in `docs/developing.md`.
- README: section on the public emulator fork for the E-M1, with its limits.
- `EM1_FIRMWARE` names the original file for the real-file tests; one new test rebuilds every golden hash.

## 2026-12-29: release 0.2.0

Build of this release: every current patch except the dev-only one, SHA-256 `7eda7843…2e51`, firmware screen
`4.6.BF5`, flashed and tested on body 2. Patch set: `INSTALL.md`.

### Fixed
- `button-unlock-arrows-27` replaces `button-unlock-arrows` and `button-unlock-arrows-33`. Both old patches changed
  only the value list of → and ▼; a second table (stored value → value in effect) hid every new function from the
  menu. **The "camera-tested, any of the 29 functions" of release 0.1.0 was wrong.** The new patch puts the list and
  three maps of 27 values into free space at 0x2b000. Not offered: Magnify, MF, RAW, AF area Home and Multi Function,
  which block the controls on these buttons.
- `osd-battery-percent-lv-b` replaces `osd-battery-percent-lv`: the number could be drawn smeared across the top of
  the screen after leaving a menu. The line width is now the constant 896 (3 bytes of code changed).

### Changed
- `bitrate-1080p-f75-n36-rt52` is camera-tested: an 8 GB card shows 19 min in Fine (19.2 expected).
- Golden hashes for the first candidate (tag `9B0`) and the release build (tag `BF5`); a test checks the tables.

### Added
- `fw-screen-build-tag`: Setup › Firmware shows the Body version as `4.6.XXX`. XXX is a build tag: the first 3 hex
  digits of the SHA-256 of the sorted patch ids of the build, so every patch set has its own tag and a look at the
  camera says which build it runs. `apply` prints the tag. The call that hands the Body version text to the text
  setter goes to 68 bytes of own code at 0x27820, which appends the tag text (0x27864, written by the patcher).
  Display only: the version number, the updater and EXIF are unchanged. Camera-tested on body 2: the screen shows
  `4.6.474`. In the om-emu emulator a longer `-XXXX` form was cut off, so the tag has 3 characters.
- `video-rotation-flag`: a movie recorded in portrait or upside down gets the matching rotation in its video track
  (QuickTime matrix: 90° either way or 180°), so players show it upright. The orientation is the one stills use,
  read once when the recording starts; turning the camera while recording changes nothing. 125 bytes of own code
  at 0x2ac00, reached by a 5-byte jump at the end of the muxer's track setup. Landscape clips, the movie header,
  audio and timecode tracks are byte-for-byte stock. Camera-tested on body 2 in all four orientations.
- Edits can take their bytes from the build (`new_from_build`): the tag text.
- Golden hashes: the patch alone, combo1-osd-count-temp + it, and the same with `usb-dev-peek`.
- Golden hashes for `video-rotation-flag`: alone and on combo1-osd-count-temp-tag. Neither of these two builds was
  flashed; the camera test ran on a build that also holds `usb-dev-peek` and the colour-wheel patch.

## 2026-12-21

### Added
- `usb-sensor-temp`: sensor temperature over USB as PTP `d056` (UINT32, read only; low 16 bits = signed °C). The
  value (0xa0a57918, what the firmware's `ccd_temp` debug command prints) was read on body 2 with `usb-dev-peek`:
  29 → 35 °C over 90 s of live view, updated every 10 s. Camera-tested on body 2: `d056` equals the peek value
  (29, 29, 30 in live view). °C not checked against a thermometer.
- `usb-shutter-count`: the camera's release counter over USB as PTP `d05f` (UINT32, read only). The counter
  (0x6099fd2c, the "R" value of the hidden maintenance page) was found with `usb-dev-peek` and went up by one per
  shot on body 2. Camera-tested on body 2: `d05f` equals the peek value and goes up by one per shot (silent shots count too).
  The value read after a re-flash was 2 lower than before it: the camera may not save every count at once.
- Golden hashes: `usb-shutter-count` alone, combo1 + `osd-battery-percent-lv` + it, and the same with `usb-dev-peek`.
- `usb-dev-peek` (dev only): read a 32-bit word of camera RAM over USB. PTP `d0b6` (UINT32, rw) takes the address,
  `d0b7` (UINT32, read only) returns the word; only 4-aligned addresses in 0x6xxxxxxx / 0xAxxxxxxx are read, anything
  else gives 0. Own code in 0x28e00..0x28fff. Read only: no write, no code execution. Camera-tested on body 2.
- Patches can be marked `dev_only`: `apply` refuses them unless `--dev` is given, and `list` says so.
- Golden hashes: `usb-dev-peek` alone and combo1 + `osd-battery-percent-lv` + it.

## 2026-12-18

### Added
- `osd-battery-percent-lv`: battery level as NN% top left in live view and the Super Control Panel, in place of the
  battery icon; green, red below 10 %; hidden when Info shows the image only. Code in an unused area of the main block
  (0x27400..0x277ff, font 0x28000..0x28d67). Camera-tested on body 2 (combo1 + this patch, `e2480307…`; first logged as body 1).
- Golden hashes: the patch alone, combo1 + it, combo2 + it.
- An edit can take its new bytes from the original file (`new_from_original`): the LV digits for
  `osd-battery-percent-lv` are decoded from block 1 of the user's file at apply time, so the repository holds no
  camera font data.

## 2026-12-17

### Added
- `bitrate-1080p-f75-n36-rt52`: successor of `bitrate-1080p-f75-n36`. Same recording cap (Table A, Fine 75 /
  Normal 36); Table B, read only by the remaining-time estimate, gets Fine 52 Mbps instead of 75. 52 is an estimate,
  not measured. Not camera-tested yet.
- `button-unlock-arrows-33`: successor of `button-unlock-arrows`. → and ▼ point to a 33-value list: the 4 arrow-only
  functions (Flash, Drive and two more) that the 29-value list lacked, then the unchanged 29-value list. 12 bytes. Not
  camera-tested yet.
- Golden hashes for each successor on the body-2 base and for all nine with both successors ("combo2", `03ae845e…`).
- `apply` refuses two patches that change the same bytes, with a clear message.
- `list` names the successor of a superseded patch.

### Changed
- `bitrate-1080p-f75-n36` and `button-unlock-arrows` are marked superseded; they stay unchanged so combo1 can be
  rebuilt.

## 2026-12-16: first public version

### Added
- `check` walks every block of the file and names the build when its hash is a known one.
- Command-line tests and a CI workflow (offline tests, Python 3.8 and 3.12).
- `INSTALL.md`: card, folder, copy step on a Mac, way back, what to check, what to do on a freeze.

### Fixed
- `apply --help` showed a literal `%s` for the default output name.
- A patch id given twice gave a confusing byte error; it is now refused with a clear message.
- A failed write no longer leaves a `.part` file behind.

### Added (earlier)
- Golden hash and test for `focus-stacking` + `video-unlimited`, the file body 1 runs (`f054725d…`).
- `CHANGELOG.md`, `docs/test-log.md`, `docs/decisions.md`, `docs/builds.md`.

## 2026-12-16

### Added
- `backlight-5s`, `button-unlock-arrows`, `bitrate-1080p-f75-n36`, `usb-d0de-vbat` (2995027). Each flashed alone on
  body 2 on top of the body-2 base, then all four together (`28448adc…`, "combo1").
- Golden hashes for each of the four on the body-2 base, for all nine together, and for the four alone.
- Credits: Ash, for tests on Ash's own bodies and research notes (62436b7).

### Changed
- `bitrate-1080p-f75-n36` status: 30p Fine and Normal, 25p Fine (cd3c2ae); 24p Fine and Normal (0524d1c).

## 2026-12-07

### Added
- `sleep-15s` (2f9f92b); golden hash for the five-patch body-2 base (`0a46b6cb…`).

### Changed
- `focus-stacking` described as Focus Stacking with any lens (removes the lens list check).

## 2026-12-01

### Changed
- Licence: Apache-2.0 for script, tests, docs and own patches; `focus-stacking`, `video-unlimited` and all
  firmware excluded (`NOTICE`) (c7ea429).

## 2026-11-29

### Added
- `em1fwmod.py` (`list`, `apply`, `check`), offline tests, `INSTALL.md` draft (58dd56c).
- Patches `focus-stacking`, `video-unlimited` (third-party, xdel), `usb-color-creator`, `usb-partial-color` (own).
