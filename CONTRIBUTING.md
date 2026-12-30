# Contributing

Thank you for helping. This page says how to work on the tool and the patches without the author having to explain it.
Addresses, free code space and tools: [`docs/developing.md`](docs/developing.md).

## Ground rules

1. **No firmware in the repository, issues or pull requests.** No `.BIN` file, no dump, no disassembly listing of
   the manufacturer's code beyond the few lines needed to explain a patch, and no camera graphics. A patch holds
   offsets, the old bytes it replaces and your new bytes. If you need stock data at build time, read it from the
   user's own file (`new_from_original` in `patches.json`).
2. **Only code you may share.** Contributions are under Apache-2.0 like the rest (`LICENSE`, section 5). Do not copy from
   projects without a licence or with one that does not fit; an idea is fine if you name the source in `origin` and
   `NOTICE`.
3. **Say what was tested and what was not.** "Not camera-tested" is an acceptable status, a wrong "camera-tested" is not.
4. **No private data.** Leave out serial numbers, and location data in photos and clips.
5. **You flash at your own risk**, on your own camera, never on somebody else's. Read `INSTALL.md` first and have the
   original file ready for the way back.

## Ways to help

| You have | You can |
|---|---|
| an E-M1 Mark I with 4.6 | test a patch and send a [camera test report](https://github.com/HolmHaensel/em1-fwmod/issues/new/choose); open tests are listed below |
| Python | improve the tool, the checks or the docs; no camera or firmware file needed |
| experience with firmware | propose a patch; open an issue first, so that nobody works on the same bytes |

Open camera tests (details in `docs/test-log.md`):

- `video-unlimited`: a clip longer than 29:59, for example in HD at a low bitrate. Nobody here has recorded one yet.
- `button-unlock-arrows-27`: the functions other than Peaking, AEL/AFL, Flash and Drive.
- `bitrate-1080p-f75-n36-rt52`: remaining time in 30p and 24p, 25p Normal, a slow card.
- `osd-battery-percent-lv-b`: with the HLD-7 grip.
- `usb-sensor-temp`: below 0 °C, and a comparison with a thermometer.
- The patches marked "body 2" in the README: any result from another body.

## Set up

Python 3.8 or later, nothing to install.

```sh
git clone https://github.com/<you>/em1-fwmod.git   # your fork
cd em1-fwmod
python3 -m unittest discover -s tests
```

Without the original firmware the tests on the real file are skipped; that is normal, and CI runs the same way. To run
them, download the original yourself (`INSTALL.md`, step 1), keep it outside the repository and name it:

```sh
EM1_FIRMWARE=/path/to/OLY_E_109_4600_0000_0000.BIN python3 -m unittest discover -s tests
```

## Add or change a patch

1. **Released patches are never edited.** Somebody may run them, and their builds must stay reproducible. A fix is a new
   entry with a new id; the old entry gets `superseded_by`.
   A test holds a digest of every patch of release 0.2.0.
2. Pick free code space in `docs/developing.md` and add your range to the table there, with the state `in main` (the
   table describes `patches.json` as it is after the merge). Tests fail if a patch uses the code area without a row, or if
   two patches that do not replace each other change the same bytes.
3. Add the entry to `patches.json`: `id`, `title` (what the user gets), `block` (0), `status`, `origin`, `edits`. Every
   edit has `decoded_offset`, `old`, `new` (same length) and a `note` that says what the bytes are. A debug tool gets
   `"dev_only": true`.
4. If the patch contains code, put the commented assembly source in the pull request. Nobody can review bare hex.
5. Build it alone and at the end of the `apply` command in `INSTALL.md`, step 2 (the current release set). Add both SHA-256 values to `golden` in `patches.json`; the key is the patch
   ids in the order given to `apply`, joined with `+`. The test for golden hashes then covers them by itself. If you
   do not have the firmware file, say so in the pull request.
6. If the patch writes to a table or a hook, add a test that only the intended bytes change; the tests in
   `tests/test_em1fwmod.py` show the pattern.
7. Update the patch table in `README.md`, `docs/builds.md`, `docs/test-log.md` and `CHANGELOG.md`.

An emulator run that calls your code directly with made-up arguments does not prove that a hook works. Reach the hook through the firmware's own path, or say that you did not.

## Test on a camera

- Change one thing at a time, and write down the SHA-256 and the build tag that `apply` prints.
- Check at least: the camera starts, takes a picture, records a short clip, starts again after power off, and
  the way back to the previous file works.
- Label each result as in `docs/test-log.md`: Confirmed, Secondary or Assumption. A result from your body is
  logged as Secondary with your name (or without, if you prefer), date and build.

## Pull requests

- Fork, one topic per branch, pull request against `main`. For a new patch or a larger change open an issue first.
- English for code, docs and commit messages. CI must be green.
- The author decides what is merged and whether to flash it on his own bodies. A patch without a camera test can be merged
  with that status, but does not go into a release build.
