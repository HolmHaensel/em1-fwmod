# Decisions

Why something is in this repository or not. Newest first. Each entry: context, decision, reason.
Labels as in `test-log.md` (Confirmed / Secondary / Assumption).

## 2026-12-21: Colour wheel stage 1: table values from the app, no maths in the firmware

The camera only swaps table pointers and stores u16 fields sent over USB; E-M1 Capture computes the 12 sector
records. Two buffers, because the firmware re-sends a table only when its pointer changes. `d0b8` carries the
commands, `d0b2` stays free. Off by default, so a camera that never gets the USB switch behaves like stock. The
table copies come from the user's original at build time (`new_from_original` with `copy`), not from this repo.

## 2026-12-21: Colour-table test on Portrait before any colour-wheel code

- **Context:** the goal is a 12-sector colour wheel (saturation / lightness per hue) in place of Color Creator.
  The firmware holds an unused 12-sector table (decoded `0x607b28`) in the layout of the active tables; whether
  the E-M1 image processor takes it (12 enabled sectors instead of the stock 10) is not known.
- **Decision:** test id `test-hsl-color-table-portrait` (needs `--dev`): only the two table pointers of Portrait /
  e-Portrait change. Portrait because it uses the shared tables (its slots also serve seven scene-mode words, found after the build),
  so Natural stays as the reference in the same camera.
- **Reason:** 4 changed bytes and no code give the cheapest answer; a wrong result costs one re-flash. The stock
  uploader copies the 12 sector records as they are, so the expected look is clearly stronger colours in all hues
  and none of the stock per-hue corrections (Assumption, from reading the code; scale after the PEN-F notes).
- **Safety:** only Portrait and e-Portrait select the table. Flash with another Picture Mode set; if the camera
  misbehaves in Portrait, leave Portrait (or start in iAUTO / ART) and flash `restore`.

## 2026-12-21: Block RAM dump over USB as a new opcode, built on peek

- **Context:** peek reads one 32-bit word per PTP transaction (d0b6 = address, d0b7 = value), so a full RAM range
  is slow (hours for 1 MB). To dump whole regions a block transfer is needed. Static read of the firmware found the
  opcode-registration function (`0x6ea55f80`: d0 = opcode, d1 = direction, a0 = handler) and the Data-In sender
  (`0x6ea56100`: a0 = buffer, d0 = length), and the handler ABI (a0 = request, a1 = response) — the pieces a block
  opcode needs.
- **Decision:** new id `usb-dev-dump` (dev only, requires `usb-dev-peek`), never change the released peek. It adds
  `d0b8` (UINT32) = length and vendor opcode `0x949f` (Data-In), whose handler reads peek's armed address and the
  length, applies peek's RAM whitelist, caps the length at 0x10000, and streams the block through the firmware's
  own sender. The opcode is registered by redirecting the last init call of the PC-Control registration function
  (`0x6ea515fe`) to a cave wrapper that calls the original init and then registers the opcode — so no code is
  shifted and no existing opcode (all 0x9481–0x9495 are used by OM Capture) is touched.
- **Reason:** a block opcode is the only way to dump ranges at a useful speed (64 KiB per transaction). A new
  opcode and a new property avoid collisions; wrapping the init call avoids moving code. The idea of a USB memory
  read is after fujihack (GPL-3.0); no code, headers or tables were taken.
- **Safety:** read only (no write, no code execution), same whitelist as peek, length capped, dev only (needs
  `--dev`, never in a normal or golden build). om-emu has no USB host, so the end-to-end path is untested; Holm
  flashes and tests on body 2. Open edge: a block whose start is near a region's top can read a few bytes past the
  region (start-only check, like peek); the host tool keeps reads inside known RAM.
- **Update 2026-12-21 — parked, did not work on the camera.** Two camera builds on body 2 failed: the handler
  first passed the address instead of the payload length in d1 to the sender (fixed), but even with the length
  fix the IN endpoint stalls and the camera drops off USB. RE showed the sender is driven by a multi-state PTP
  data-phase machine (`0xa092f202`/`0xa092f1fc`/`0xa092f204`, dispatcher `0x6ea56320`..`0x6ea564d0`, async DMA via
  `0x6ea5681c`→`0x6db255b0`); the factory handlers go through it via setup our stub skips, and replicating it is
  high-effort, only verifiable by camera flashes that wedge the device. **Decision:** park the `0x949f` opcode and
  dump ranges host-side over `usb-dev-peek` instead (`peekdump` in the local `tools/usb_dump.py`, one word per PTP
  round-trip). **Reason:** peek is camera-tested and reliable; speed is acceptable for occasional RAM dumps and
  needs no new firmware. The `usb-dev-dump` patch stays in the repo marked not-working for a later, emulator-first
  attempt (extend om-emu to model the PTP data phase before touching the camera again).

## 2026-12-17: Successor patches instead of changing released ones

- **Context:** two fixes to released patches: the remaining-time display with Fine 75 shows about a third of the
  real time, and `button-unlock-arrows` drops four functions (Flash, Drive and two more) from → and ▼. Both found by
  a static read of the firmware (Gemini, 2026-12-17); offsets and old bytes checked against the original file.
- **Decision:** new ids `bitrate-1080p-f75-n36-rt52` and `button-unlock-arrows-33`; the old ids stay unchanged and
  are marked superseded. The tool refuses to combine a patch with its successor.
- **Reason:** combo1 runs on both bodies and must stay rebuildable from `patches.json`; changing the old entries
  would change its hash. The successors are not camera-tested yet.
- **Table B:** only one place in the code reads it (decoded `0x4285ba`, the remaining-time estimate:
  bytes/s = (value × 1.03 + 1,536,000) / 8). The second literal (`0x425fb8`) is the end bound of the function table
  before it. Table A sets the real cap and stays at 75 / 36. Fine 52 is an estimate (about 0.7 × 75), not measured.
- **Buttons:** the four values go into the 8 bytes right before the 29-value list. These held the tail of the old
  → list, which after the patch nothing points to (literal scan of the main block). The 29-value list of the other
  buttons stays unchanged.

## 2026-12-16: No build scripts in the repository

- **Context:** every test build was made by a small local script.
- **Decision:** the scripts stay local. `patches.json` plus the golden hashes are the record; `builds.md` lists the
  patch set and hash of every flashed build.
- **Reason:** each kept build can be rebuilt with `em1fwmod.py apply` and is checked by a test against its hash.
  The scripts only repeat the same bytes, contain local paths, and one of them contains third-party code.

## 2026-12-16: Bitrate cap Fine 75 / Normal 36 Mbps

- **Context:** stock 1080p caps are Fine 24 and Normal 16 Mbps. The cap was raised in steps: Fine 36, 48, 56, 75,
  then Normal 36 (`test-log.md`).
- **Decision:** keep Fine 75 and Normal 36 (`bitrate-1080p-f75-n36`).
- **Reason:** no step showed an error, a dropped frame or a stop. The camera switches to H.264 level 5.0 by itself.
  The encoder stays far below 75 (sustained about 58 Mbps), so 75 works as "no cap" rather than a target, and 75 is a
  value the same table already uses for All-I. Normal 36 was the author's choice for yoga recordings.
- **Risk:** above about 63 Mbps an encoder constant may matter (Assumption); a slow card was not tested.

## 2026-12-16: `usb-d0de-vbat`, the first code patch

- **Context:** over USB the camera reports the battery only as 100 or 50 %. A finer reading needs the raw value,
  which no USB property gives.
- **Decision:** add 35 bytes of code in an unused `0xFF` area and point the getter of USB property `d0de` to it. The
  code returns the sum of four samples of the battery-voltage A/D channel.
- **Reason:** the smallest change that gives the raw value; it touches no table the camera uses elsewhere.
- **History:** the first stub read two bytes that turned out to be the battery thermistors (value did not follow the
  battery). A static read of the firmware found the real voltage channel; the second stub works (Confirmed).
- **Note:** a third-party patch uses the same code area (decoded `0x26ff0`), so the two cannot be combined.

## 2026-12-16: Auto Power Off 1 min not kept

- **Context:** a list patch like `sleep-15s` offered 1 min for Auto Power Off.
- **Decision:** not added.
- **Reason:** the menu showed "1 min", but the camera did not power off (Confirmed). A static read suggests Auto
  Power Off is armed only at sleep entry and the power-off path was not found (Assumption).

## 2026-12-16: The 4 GiB file stop is not patched

- **Context:** `video-unlimited` removes the 29:59 timer, but a clip stops just under 4 GiB with no next file
  (Confirmed on body 2, Secondary from Ash).
- **Decision:** no patch.
- **Reason:** the MOV writer uses 32-bit offsets, so files over 4 GiB are not possible. A split-to-next-file path
  exists in the firmware but is never used; enabling it would be research with a risk of broken files (Assumption,
  static read only).

## 2026-12-16: Repository public

- **Decision (author):** the repository goes public with E-M1 Capture 0.11. Own work under Apache-2.0; `focus-stacking` and `video-unlimited` stay credited to xdel and excluded from the licence (see `NOTICE`). The repository contains no firmware.

## 2026-12-14: Repository private; xdel patches stay

- **Decision (author):** the repository is private for now. `focus-stacking` and `video-unlimited` stay in
  `patches.json`, credited to the xdel collection and excluded from the licence.
- **Reason:** both are part of the builds that run on body 1 and body 2; the own patches do not need them
  (checked by tests).

## 2026-12-07: List patches need a stock value before flashing

- **Context:** `sleep-15s`, later `backlight-5s` and `button-unlock-arrows`, replace a value in a settings list.
- **Decision:** the README asks to set the setting to a value that exists in both lists before flashing either way.
- **Reason:** a stored value that is missing from the new list could leave the menu in an unknown state (Assumption;
  never tried on purpose).

## 2026-12-01: Licence

- **Decision:** Apache-2.0 for the script, tests, docs and own patches. Third-party bytes and all firmware are excluded
  (`NOTICE`).

## 2026-11-29: A third-party aperture-ring patch was checked and not added

- **Context:** a published third-party tool contains a patch for an aperture ring on adapted lenses.
- **Decision:** not added; built once offline for a check, never flashed.
- **Reason:** it is third-party code (about 3 KB) with unclear terms, and it was never tested on our bodies.

## 2026-11-29: Patch file, not patched firmware

- **Decision:** the repository holds offsets, old and new bytes, and a script. The user supplies the original
  firmware; the script checks its hash and every byte before it writes a new file.
- **Reason:** no manufacturer firmware is distributed, and a wrong input file cannot be patched by accident.
