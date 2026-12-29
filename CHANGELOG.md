# Changelog

One entry per day with a change. Patch ids as in `patches.json`. Test results: `docs/test-log.md`.
Builds and their hashes: `docs/builds.md`. Why something is in or out: `docs/decisions.md`.

## 2026-12-21

### Added
- `usb-colour-wheel-stage1` (test only, needs `--dev`): Color Creator mode can use an own 12-sector colour table
  set over USB (`d0b8`: write sector field, swap buffer, on/off); off by default, values lost at power-off.
  Emulator-checked, not camera-tested (`docs/test-log.md`).
- `em1fwmod.py`: `new_from_original` can copy a range of the user's original (`copy`), so table copies stay out of
  the repository.
- `test-hsl-color-table-portrait` (test only, needs `--dev`): the two hue-sector table pointers of Picture Mode
  Portrait / e-Portrait (decoded `0x614034` sRGB, `0x614068` AdobeRGB) point to the unused 12-sector table at
  decoded `0x607b28` (stock bytes, unchanged; all 12 sectors enabled). No code. Purpose: one camera test that shows
  whether the image processor takes this table, before any colour-wheel code is written. Seven scene-mode words
  share these slots and change too. Camera-tested on body 2 (`docs/test-log.md`).
- `usb-dev-dump` (dev only): read a block of camera RAM over USB, extends `usb-dev-peek`. PTP `d0b6` (as in peek)
  takes the start address, `d0b8` (UINT32, rw) takes the length, and vendor opcode `0x949f` (Data-In) returns the
  block in the PTP data phase. Same RAM whitelist as peek (4-aligned, 0x6xxxxxxx / 0xAxxxxxxx), length capped at
  0x10000 (64 KiB) per transaction; the host script loops over a range. The opcode is registered without shifting
  code, by wrapping the last init call of the PC-Control opcode registration function (`0x6ea515fe`). Own code in
  0x29000..0x290ff. Read only: no write, no code execution. Requires `usb-dev-peek`. Emulator-tested (om-emu, stub
  logic via direct call). Camera test (body 2, 2026-12-21): the first build failed at the `0x949f` data phase;
  root cause found (the handler passed the address, not the payload length, in `d1` to the Data-In sender) and
  a first fix applied (handler now sets `d1 = length` before the sender call). Golden hashes updated accordingly.
  Re-test on body 2 (build `39966367…`): the fix changed the symptom but the data phase still stalls — not
  working yet, likely a missing data-phase setup step; no more trial-flashing until a focused RE closes it.
  Details in `docs/test-log.md`.
- Golden hashes: `usb-dev-peek` + `usb-dev-dump`, and the full body-2 stack + it.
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
