# Builds

Every build that ran on body 1 or body 2, as a patch set. Rebuild one with
`python3 em1fwmod.py apply OLY_E_109_4600_0000_0000.BIN --patch <id> --patch <id> …` and compare the SHA-256.
Hashes marked **golden** are checked by `tests/test_em1fwmod.py`; the others were checked by hand on 2026-12-16.
Test results: `test-log.md`.

| Name | Body | First flashed | Patches | SHA-256 | Check |
|---|---|---|---|---|---|
| body1 | 1 | before 2026-11-28 | `focus-stacking`, `video-unlimited` | `f054725d1d01a58f4cdc978fc99bd39c4b3dfc83219c9d8e6ea168af332bd337` | golden (= the xdel file) |
| body2-cc | 2 | 2026-11-28 | body1 + `usb-color-creator` | `b9299bab34fb765e985cd1df5aa0e40aa70cc6d72ff2b8ebfcb3b8027ba69fad` | by hand |
| body2-pc | 2 | 2026-11-28 | body2-cc + `usb-partial-color` | `56071d3da47999b9a623924ca2d530af9135cfaa83d540458f2af83db46c592f` | golden |
| body2-base | 2 | 2026-12-07 | body2-pc + `sleep-15s` | `0a46b6cb13f34ed500d939371cee79216199f48e014306afdf58acd05d90bc4a` | golden |
| + backlight | 2 | 2026-12-16 | body2-base + `backlight-5s` | `ff01f77b2659af904584e5bca969c0a38e0a417dffaac4bdbebd8ce0c51c2e64` | golden |
| + buttons | 2 | 2026-12-16 | body2-base + `button-unlock-arrows` | `b6be91393960fde7a10f42fc3e533bde5a330a723ba99144b89590ea5cb5bd86` | golden |
| + vbat | 2 | 2026-12-16 | body2-base + `usb-d0de-vbat` | `46507fbe865464d176fa44c1a2a6b9e3f3f8dcacac7126891fbf026a07b54ca6` | golden |
| + bitrate | 2 | 2026-12-16 | body2-base + `bitrate-1080p-f75-n36` | `751039b931c98a4f0329a51075451f3ced35515728e1381d07130728805f1071` | golden |
| combo1 | 2 | 2026-12-16 | all nine patches | `28448adc7ebb0734801dbd7834b318da7ed81d6672c6068ffd4a751451dca741` | golden |
| combo1-osd | 2 | 2026-12-18 | combo1 + `osd-battery-percent-lv` | `e2480307bd66643aef24d5c0700f0541dedb04c55030c8a22a7203ad2b120898` | golden |
| 0.2.0-rc1 | 2 | 2026-12-29 | combo2-osd + `usb-shutter-count` + `usb-sensor-temp` + `fw-screen-build-tag` + `video-rotation-flag` (tag `9B0`); arrow menus still stock, see `test-log.md` | `7d64a70886c32144c3a28283aca021d6cc84a5ebc6e146fff5a05d8f15d23565` | golden |
| release-0.2.0 | 2 | 2026-12-29 | 0.2.0-rc1 with `button-unlock-arrows-27` and `osd-battery-percent-lv-b` in place of their predecessors: every patch current on that day except the dev-only one (tag `BF5`) | `7eda7843c145273c00b3160b43667d49ca41ef5153750a2a9ad6164d1c6c2e51` | golden |

Not flashed yet (hashes checked by tests, built from `patches.json` only):

| Name | Patches | SHA-256 |
|---|---|---|
| + buttons-33 | body2-base + `button-unlock-arrows-33` | `b00648f9a0d11ce9a34acb2b70a50181abae3373a2783f7c7d615b4cf4358c33` |
| + bitrate-rt52 | body2-base + `bitrate-1080p-f75-n36-rt52` | `20955e3dc77ee2504b69f3ad4142db7dc3e8297cbed50de367b2cea61b9ffbfd` |
| combo2 | combo1 with both successors | `03ae845e23dfe11fdf105df840a76696094b20677747c5368368a63cc4ba4d91` |
| combo2-osd | combo2 + `osd-battery-percent-lv` | `21df0d7c0af79994377819802b05746ec6d8b5c65e44e4c551d0f68e0b5e8368` |
| osd alone | `osd-battery-percent-lv` on the original | `7176524a56162ac6a46105914b8daf9f6817420ac321cd434ffa05ce0ca25e55` |
| combo1-osd-peek (dev) | combo1-osd + `usb-dev-peek` (`--dev`) | `1a7c589dcf46b331bed9c6f919e2150c76872bca8e24e05950809a2b374e1634` |
| peek alone (dev) | `usb-dev-peek` on the original (`--dev`) | `498f621ed1e4ac4b4ebbd4853b1b3620036c4adf67fe840fca670a3a88d67e68` |
| combo1-osd-count | combo1-osd + `usb-shutter-count` | `5d2991713843898002b37481d12ffb1b3954815aef20fe947ac9ecbeb64559b7` |
| combo1-osd-peek-count (dev) | combo1-osd + `usb-dev-peek` + `usb-shutter-count` (`--dev`) | `548daae0d102016a18ea0c9b62fd117ca0ffb9e906cec7218ceb984b4b2fb46c` |
| count alone | `usb-shutter-count` on the original | `5005d83e47e613a34db0fb55b602d67a8f39dc65325b9ff677e1a7b11d79d96a` |
| combo1-osd-count-temp | combo1-osd-count + `usb-sensor-temp` | `1e0d1aa4bf1162c8ac10c25ffd316bb14faeefe8db0e06fe182ece4a83669c09` |
| combo1-osd-peek-count-temp (dev) | combo1-osd-peek-count + `usb-sensor-temp` (`--dev`) | `2d7ac4377b3e607e0f958f4defcf9744cfa47d3c237de58562d8abb2b939e079` |
| temp alone | `usb-sensor-temp` on the original | `2c12e84d4071bdccfc8aa9fef16884a730042cef328641ddaceaea91fd22fa1f` |
| tag alone | `fw-screen-build-tag` on the original (tag `ACE`) | `97efaefde2fdd6f88f2a6cb186f5bf28317e54ab75fb4e97ef098ae490b99d26` |
| combo1-osd-count-temp-tag | combo1-osd-count-temp + `fw-screen-build-tag` (tag `8BB`) | `1b45cc42ec2cd35892d8c7e1fa4d5da666364ee72553beb8e7d315e9bf3806a2` |
| combo1-osd-peek-count-temp-tag (dev) | combo1-osd-peek-count-temp + `fw-screen-build-tag` (`--dev`, tag `FEC`) | `312c737f75f7d77bbb49ec0dc337c642d3aea1d9b6d7e9b4240dff8358b57f56` |
| rotation alone | `video-rotation-flag` on the original | `1a944c75f58a1432e16a7eef0ab1efe5b44a0ff5ac60995cc664a8b8e441b1d0` |
| combo1-osd-count-temp-tag-rotation | combo1-osd-count-temp-tag + `video-rotation-flag` (tag `3F3`) | `4dd7a76ebbd3fbf16f990edcfc9904417569dd70fcaa2fdebd0594d4e8c78082` |

combo1-osd-peek differs from the camera-tested peek build only in a 4-byte test marker on `d0b2` (not in this
repository). combo2 differs from combo1 only in 12 bytes of Table B (Fine 30p/25p/24p) and in the button-list bytes (checked by a test).

Body 2 runs release-0.2.0 since 2026-12-29 (combo1 from 2026-12-16, test builds in between). The way back for body 2 is body2-base (set Sleep, LCD Backlight, → and ▼ to a
value from the stock list first, see `README.md`).

## Not reproducible from this repository

Two candidates between 0.2.0-rc1 and release-0.2.0, flashed on body 2 on 2026-12-29 or only built: tag `FBD`
(`34b64f77…`, flashed: 33 values in own tables, 32 offered, Magnify blocked the controls) and tag `1D6` (`140c86f8…`,
not flashed: 26 values, without Underwater). Their arrow-button bytes are not in `patches.json`. Body 2 also ran builds
with the colour-wheel patch, which is not in main (`41592eef…`, `642ea56b…`).

Test builds whose bytes are not in `patches.json` (`decisions.md`, "No build scripts"): Fine 36 (`78abcbfb…`),
48 (`07f9a0fd…`), 56 (`59db19f5…`), 75 (`86d3d575…`), F 56 / N 36 (`2a02072c…`), Auto Power Off 1 min
(`9c0a450d…`), first `d0de` stub (`3d7d3148…`). All were flashed on body 2 on 2026-12-16 and replaced the same day.
