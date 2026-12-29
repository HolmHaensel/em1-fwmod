# Test log

What was tried on a camera, per patch. All own tests ran on two Olympus OM-D E-M1 Mark I bodies with firmware 4.6:
**body 1** (runs `focus-stacking` + `video-unlimited`) and **body 2** (test body; every own patch was flashed there).
The author flashed every build; this tool never flashes. Build names and hashes: `builds.md`.

Evidence labels:
- **Confirmed**: seen on body 1 or body 2 (clips measured with ffprobe/ffmpeg; USB values read with gphoto2).
- **Secondary**: reported by someone else on another body, with source and date.
- **Assumption**: inferred, not measured.

Not tested anywhere so far: other bodies, other firmware versions, playback of the clips on the camera.

## 2026-12-21: note on body numbers

On 2026-12-21 the author found that body 1 shows no battery %: the OSD tests of 2026-12-17/18 and the peek tests
ran on body 2, not body 1 as first logged. Body 1 most likely still runs combo1
(its serial number was read in the 2026-12-16 tests). Entries above and below are corrected.

## 2026-12-21: USB block dump (dev only), emulator only

`usb-dev-dump` extends `usb-dev-peek`: `d0b6` = start address (peek's register), `d0b8` = length, vendor opcode
`0x949f` (Data-In) returns the block. No camera test yet. Checked in om-emu (which has no USB/PTP host, so the
stubs were run in isolation by the debugger's `call`, with the firmware's own addresses): the handler reads the
armed address and length, accepts 0x6xxxxxxx and 0xAxxxxxxx 4-aligned, refuses ROM (0x50000000) and misaligned
addresses (length → 0), caps the length at 0x10000, and reaches the Data-In sender (0x6ea56100) with a0 = address
and d0 = length; the length setter stores and the getter returns it; the init-call wrapper calls the original init
and then registers opcode `0x949f` (Data-In) → handler with d0 = 0x949f, d1 = 1, a0 = handler. Label: Assumption
(emulator, not the camera). A first build had `mov d0,a0` instead of `mov d1,a0` (a0 = length, not address); the
emulator caught it and it was fixed. Not tested: the real PTP data phase and opcode dispatch (not modelled in
om-emu), any camera, the full 64 KiB transfer, a block that crosses a region's top. Host tool: `tools/usb_dump.py`
(local, not in this repository).

## 2026-12-21: USB block dump camera test — FAILED at the data phase, body 2

Body 2 (serial checked), fw 1.00, flashed with the full body-2 stack + `usb-dev-dump` (`19a70312…`), USB.
`d0b6`/`d0b8` are both UINT32 rw and `d0b8` reads back a set length (all PASS). The first `0x949f`
transaction then fails: the command phase (opcode write) goes through, but the Data-In phase never arrives —
the host's bulk-in read returns `-1`, and the camera drops off the USB bus (later writes `-4` = no device,
needs a power cycle). So the opcode is dispatched (not rejected as unsupported) but the handler does not deliver
a PTP data phase the host can read. `usb-dev-peek` (single word via DevicePropValue) is unaffected. Conclusion:
the block-dump data-phase wiring (opcode direction / how the Data-In sender must be invoked) is wrong on real
hardware; the emulator could not catch it (no PTP host modelled). Needs static root-cause before the next camera
attempt; do not re-flash/retry blindly (each attempt wedges the camera).

## 2026-12-21: USB block dump — root cause found and fixed (static RE + hardware peek), body 2

Read-only follow-up on body 2 (serial checked), no `0x949f` re-issued. With `usb-dev-peek` (single word) the
installed stub and wrapper read back byte-for-byte as generated, and the opcode pool entry for `0x949f` is
correct: direction = 1 (Data-In), handler pointer = 0x6db1a070. So installation and registration are not the
problem. Static disassembly of the Data-In sender `0x6ea56100` and the working factory handler `0x9484`
(`0x6ea5084e`) then showed the real cause: the sender takes the **payload length in `d1`** — it forwards `d1`
to `0x6ea567c5`, which writes `length + 12` as the announced PTP container size for the data phase (`d3`, set
from `d0`, is the actual byte count pushed to the endpoint). The factory handler passes `d1 = length`; our
handler passed `d1 = address`, so the camera announced a container of `address + 12` bytes while sending only
`length` — the mismatch stalls the IN endpoint and drops the camera off USB. Fix (2 bytes): the handler now does
`mov d0,d1` (d1 = length) right before each call to the sender, in both the send and the empty-block paths.
Golden hashes and the body-2 build updated (peek+dump `efbba772…`, full stack+dump `39966367…`). Still to do:
camera re-test of the fixed build (read a known word as a block, the 64 KiB and range cases, peek cross-check).

## 2026-12-21: USB block dump re-test with the length fix — still FAILS, body 2

Body 2 (serial checked), fw 1.00, flashed with the fixed build (`39966367…`; the handler now carries
`mov d0,d1` before the sender, confirmed in the build). `d0b6`/`d0b8` still PASS. The first `0x949f` block now
fails differently: the host's first bulk-in read returns `-1` (endpoint stall) **immediately**, instead of
the earlier pattern of one oversized packet. So the length fix was right in direction (it changed the behaviour)
but did not produce a readable data phase; the camera stalls the IN endpoint and drops off USB again. Deeper
static RE of the sender path (`0x6ea56100` → announce `0x6ea567c5`, push `0x6ea5681c`, buffer check
`0x6ea56ae8`) shows it should accept our inputs (length in d1/d3, a 0x6xxxxxxx buffer passes the `&0x40000000`
check). The remaining difference from the working factory handler `0x9484`: it calls `0x6ea48770` before the sender.
Follow-up RE: that chain `0x6ea48770` → `0x6ea49187` → `0x6db21606` (with d1 = -1) turns out to be a debug/trace
logger, **not** data-phase arming, so it is not the missing piece. The real orchestration is a multi-state
machine in the PTP dispatcher (`0x6ea56320`..`0x6ea564d0`) around `0xa092f202` / `0xa092f1fc` / `0xa092f204` /
`0xa092f1f6`, entangled with the async DMA enqueue in `0x6ea5681c` → `0x6db255b0`; replicating it for an
arbitrary RAM block is high-effort and can only be verified by camera flashes that wedge the device. Decision:
park the `0x949f` block opcode and use a **host-side range dump over `usb-dev-peek`** instead (one 32-bit word
per PTP round-trip, d0b6/d0b7; added as `peekdump` in the local `tools/usb_dump.py`). Slow but reliable, needs no
new firmware, and runs on the already camera-tested peek build. The flashed build is otherwise harmless
(peek/shutter/temp/OSD work); only the dump opcode is dead.

## 2026-12-21: host-side RAM range dump over peek (peekdump) — works, body 2

Body 2 (serial checked), fw 1.00, USB, on the flashed build `39966367…`. Verified the `peekdump` fallback in the
local `tools/usb_dump.py` (loops `usb-dev-peek` d0b6/d0b7, one 32-bit word per PTP round-trip, no data phase).
The known stub word at `0x6DB19E20` read back `0xA01C85FC` as expected; a 256-byte dump from `0x60000000`
cross-checked word-for-word against single peeks (all OK); a 4 KiB dump via the CLI completed cleanly. The camera
stayed on the USB bus throughout (unlike the `0x949f` attempts) — the peek path is robust. Speed ~97 words/s
(~0.4 KiB/s): fine for occasional RAM dumps (64 KiB ≈ 3 min, 1 MiB ≈ 45 min), not for bulk. This is the agreed
replacement for the parked `usb-dev-dump` block opcode.

## 2026-12-21: colour-table test on Portrait, body 2

Body 2 (serial read over USB) flashed by the author with the body-2 stack + `test-hsl-color-table-portrait`
(`13f2f782…`). Boots; `d056`, `d05f` answer. Over USB, M, 1/8 s f/3.5 ISO 200, LN JPEG, no live view: Natural,
Portrait, Natural, Portrait, same framing. Portrait saves and the camera stays responsive. Portrait is brighter
(mean level 0.71 → 0.75) and more saturated (mean HSV saturation 0.058 → 0.081), the same in both pairs. Label:
Confirmed for "runs and differs from Natural". **Open:** no stock Portrait frame of the same scene, so the
difference is not yet attributed to the table; the frames were out of focus, bright and had little colour.
Not tested: AdobeRGB, e-Portrait, live view, movie, RAW.

## 2026-12-21: colour wheel stage 1 (dev only), emulator only

`usb-colour-wheel-stage1`, no camera test yet. Checked in om-emu's CPU core on the stock block and on the full
body-2 stack: the firmware's own table selector was run for 70 mode words × colour space × HDR type × live-view
HDR type (2,800 cases). Switched off: every result equals stock. Switched on: mode word 9 returns the own slot
(buffer A), with an HDR type set it keeps the stock HDR slot, all other mode words equal stock. Setter: writes land
only in the inactive buffer; odd offsets, offsets from 336 and unknown commands change nothing; swap changes the
active slot; off restores stock. Run-time writes stay inside the state words and the two buffers. Label:
Assumption (emulator). Not tested: the upload of the table to the image processor, whether the colour stage runs in
Color Creator mode, the PTP layer (same record form as `usb-dev-peek`, which works on body 2), any camera.

## 2026-12-21: colour-table test on Portrait, with a stock reference (body 1)

Same scene (pens, scissors), same lens, M, 1/15 s f/3.5 ISO 200, S-AF, AWB, LN JPEG, over USB, two Natural and two
Portrait frames per body. Body 1 (stock tables, sRGB): Portrait has less saturation than Natural in every hue bin
(ratio 0.72–0.90, all pixels 0.79) and the same brightness. Body 2 (test build, AdobeRGB, converted to sRGB for
the numbers): Portrait has more saturation in every hue bin (ratio 1.11–1.41, all pixels 1.29) and is brighter
(neutral areas 0.78 → 0.83). Label: Secondary — the direction is opposite on the two bodies in all eight hue
bins with enough pixels, so the image processor very likely applies the table with all 12 sectors. Limits: two
bodies, two colour spaces (body 2 uses the AdobeRGB pointer), framing not identical. A strict check is the same
series on body 2 after flashing `restore`. Not tested: sRGB on body 2, e-Portrait, live view, movie, RAW.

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
| 2026-12-16 | 2 | body2-base + button-unlock-arrows | → and ▼ set to Off before the flash, then assigned | both take any of the 29 functions; other patches still there | Confirmed |

## button-unlock-arrows-33

Not flashed yet. To test (author): flash with → = Flash and ▼ = Drive set (stock defaults), check a clean boot; both
menus show 33 entries; → as Flash opens the flash menu, then as Magnify or Peaking; ▼ as Drive opens the drive menu,
then as AEL/AFL or One-Touch WB; optional: one of 2009, 44, 684 to see whether it does nothing.

## bitrate-1080p-f75-n36-rt52

Not flashed yet. To test (author): remaining time in FHD Fine 30p/25p/24p on a known card (64 GB: expected about
154 min instead of about 108 with `bitrate-1080p-f75-n36`, Assumption from the formula); Normal unchanged; one short
Fine clip to check that the recorded bitrate is as with `bitrate-1080p-f75-n36`.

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
