# Installing the patched firmware (DRAFT: sections marked [HOLM] are still to be filled in)

Read the warnings in `README.md` first. You flash at your own risk. This tool only writes a file; putting it on
the camera is a separate step that you do yourself.

## 0. Before you start

- Camera: Olympus OM-D E-M1 (Mark I) with **firmware 4.6**. Check in the camera menu. Any other body or firmware: stop here.
- Fully charged battery. [HOLM: minimum charge you used / recommend]
- A memory card [HOLM: needed? which format/size?]
- Keep a copy of the **original** firmware file. You need it for step 4.

## 1. Get the original firmware

Download `OLY_E_109_4600_0000_0000.BIN` yourself from the manufacturer's own update service.
[HOLM: exact source/link or tool you used; this repository does not host it]

Check it:

```sh
python3 em1fwmod.py check OLY_E_109_4600_0000_0000.BIN
shasum -a 256 OLY_E_109_4600_0000_0000.BIN
# expected: 0fa4b14cb6361eddfbe6f9e94b4f5e3ded428a522fda79d2ce747bab34b21339
```

## 2. Build the patched file

```sh
python3 em1fwmod.py apply OLY_E_109_4600_0000_0000.BIN \
  --patch focus-stacking --patch video-unlimited \
  --patch usb-color-creator --patch usb-partial-color
```

Leave out `focus-stacking` and `video-unlimited` if you only want the USB features (they are third-party patches, see
`README.md` Credits). The tool refuses to run if the input is not the exact original and never changes the input file.
It writes `E1099999.BIN` in the current folder. [HOLM: is the file name `E1099999.BIN` required by the camera? Why?]

## 3. Put it on the camera  [HOLM: write the steps exactly as you did them]

[HOLM: how the camera was connected, which program or menu starts the update, where the file goes, what the camera
shows during the update, how long it takes, what NOT to do (power, cable)]

## 4. Go back to the original firmware  [HOLM: confirm]

The original file (same name the camera expects) is flashed the same way as in step 3. Test the way back
**before** you rely on it. [HOLM: did you restore once? how long did it take?]

## 5. Check that it worked

- The camera boots and shoots normally; a short movie records.
- With the E-M1 Capture app over USB the Color Creator hue/saturation and the Partial Color ring appear when
  Picture Mode is Color Creator or Partial Color. Writes are only done with `--allow-write` and your OK.

## If something goes wrong

[HOLM: what you saw when it failed, if ever; what the camera does when an update is interrupted]
