# Installing the patched firmware

Read the warnings in `README.md` first. You flash at your own risk. This tool only writes a file; putting it on
the camera is a separate step that you do yourself.

## 0. Before you start

- Camera: Olympus OM-D E-M1 (Mark I) with **firmware 4.6**. Check in the camera menu. Any other body or firmware: stop here.
- A fully charged battery.
- A memory card formatted in the camera. Both worked for the author: an SDXC card (exFAT) and an 8 GB SD card (FAT32).
  If the card has no `DCOLYMP` folder yet, create it.
- Keep a copy of the **original** firmware file. You need it for step 4.

## 1. Get the original firmware

Download `OLY_E_109_4600_0000_0000.BIN` yourself from the manufacturer's own update service.
The author fetched it from OM Digital Solutions' own update server. This repository does not host it and never
will: the manufacturer's licence does not allow passing it on.

Check it:

```sh
python3 em1fwmod.py check OLY_E_109_4600_0000_0000.BIN
shasum -a 256 OLY_E_109_4600_0000_0000.BIN
# expected: 0fa4b14cb6361eddfbe6f9e94b4f5e3ded428a522fda79d2ce747bab34b21339
```

## 2. Build the patched file

```sh
python3 em1fwmod.py apply OLY_E_109_4600_0000_0000.BIN \
  --patch usb-color-creator --patch usb-partial-color --patch usb-d0de-vbat \
  --patch usb-shutter-count --patch usb-sensor-temp --patch osd-battery-percent-lv-b \
  --patch sleep-15s --patch backlight-5s --patch button-unlock-arrows-27 --patch bitrate-1080p-f75-n36-rt52 \
  --patch fw-screen-build-tag --patch video-rotation-flag \
  --patch focus-stacking --patch video-unlimited
python3 em1fwmod.py check E1099999.BIN   # names the build if it is one the author flashed
```

Pick only the patches you want; `python3 em1fwmod.py list` shows them all. Each patch can be applied on its own. The combination
above is the release 0.2.0 build (`7eda7843…`, firmware screen `4.6.BF5`), camera-tested on the author's second body.

Leave out `focus-stacking` and `video-unlimited` if you only want the USB features (they are third-party patches, see
`README.md` Credits). The tool refuses to run if the input is not the exact original and never changes the input file.
It writes `E1099999.BIN` in the current folder. Keep that name: it is the name the camera's card update looks for
(`E109` is the model code of the E-M1 Mark I).

## 3. Put it on the camera

1. With `sleep-15s` in the file you flash, or already on the camera: set **Sleep to 3 min** first, so no stored value
   is missing from the new list. Do the same before you go back to the original.
   With `button-unlock-arrows-27` on the camera: before you go back to the original or to a file without it, set →
   and ▼ (Button Function) to Flash, Drive, ISO or WB.
2. Copy `E1099999.BIN` into the folder `DCOLYMP` at the top of the card. On a Mac, stop macOS from adding a hidden
   `._E1099999.BIN` file:

   ```sh
   COPYFILE_DISABLE=1 cp -X E1099999.BIN /Volumes/<card>/DCOLYMP/
   rm -f /Volumes/<card>/DCOLYMP/._E1099999.BIN
   ```

3. Unplug the USB cable. Put the card and a full battery in the camera.
4. Hold the **OK** button and turn the camera on. The update runs from the card.
5. When the indicator lamp blinks, the update is finished (about 1:15 min). Turn the camera off and on again.
6. Do not open the battery or card door and do not turn the camera off while the update runs.

## 4. Go back to the original firmware

Copy the untouched original `OLY_E_109_4600_0000_0000.BIN`, rename the copy to `E1099999.BIN` and flash it the same
way as in step 3. Keep the previous patched file as well, so you can go back one step instead of all the way.

Tested 2026-12-16 on the author's second body: from the nine-patch file back to the untouched original. The update
took about 1:15 min; afterwards the camera started normally and the menus showed the stock values again (Sleep 1 min,
LCD Backlight 8 sec).

## 5. Check that it worked

- The camera boots and shoots normally; a short movie records.
- `python3 em1fwmod.py check` on your file names the build if it is one the author flashed.
- With the E-M1 Capture app over USB the Color Creator hue/saturation and the Partial Color ring appear when
  Picture Mode is Color Creator or Partial Color. Writes are only done with `--allow-write` and your OK.
- `usb-d0de-vbat`: E-M1 Capture 0.11 or later shows the battery voltage and percent over USB.
- `sleep-15s`, `backlight-5s`: the new choices are in the camera menus. `button-unlock-arrows-27`: with the arrow pad
  set to Direct Function, → Function and ▼ Function offer 27 entries.
- `fw-screen-build-tag`: Setup › Firmware shows `4.6.BF5` for the release 0.2.0 patch set.
- `osd-battery-percent-lv-b`: live view shows the battery as `NN%` top left.
- `bitrate-1080p-f75-n36-rt52`: record 1080p Fine with a fast card; files still stop just under 4 GB.

## If something goes wrong

- `usb-d0de-vbat` is a small code patch. If the camera freezes when you plug in USB: take the battery out, then flash
  the previous file or the original (step 4) with USB unplugged.
- Open an issue with your camera's firmware version, the patch ids and the SHA-256 that `check` printed.
