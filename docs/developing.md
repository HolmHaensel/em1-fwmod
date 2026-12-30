# Developing patches

What you need to know about the file and the camera before you write a patch. Rules and steps: `../CONTRIBUTING.md`.

## Addresses

`decoded_offset` in `patches.json` counts from the start of the **decoded** payload of block 0 (the main program). The file on
disk is scrambled, so an offset in a hex editor is something else.

    address in the camera = decoded_offset + 0x6daf1020

Example: the code at decoded `0x27800` runs at `0x6db18820`. Numbers are little-endian: a pointer to that code is
stored as `20 88 b1 6d`.

Write the decoded block to a file outside the repository:

```sh
python3 - /path/to/OLY_E_109_4600_0000_0000.BIN /path/to/block0.bin <<'EOF'
import sys, em1fwmod
data = open(sys.argv[1], "rb").read()
open(sys.argv[2], "wb").write(em1fwmod.read_block(data)[1])
EOF
```

## Disassembler

The processor is a Panasonic MN103 (AM33). GNU binutils can read it, but the usual packages leave the target out, so
build it from the binutils source (checked with 2.42):

```sh
./configure --target=mn10300-elf --disable-nls --disable-ld --disable-gprofng --disable-werror
make MAKEINFO=true all-binutils all-gas
./binutils/objdump -D -b binary -m am33-2 --adjust-vma=0x6daf1020 \
  --start-address=0x6db18820 --stop-address=0x6db18830 /path/to/block0.bin
```

`-D` reads data as code too: start at an address you know is an instruction.

The emulator named in the test log is [om-emu](https://github.com/flatpanda/om-emu). The E-M1 port used here is
not published yet; ask in an issue if you need it. The emulator does not show everything: the stock battery icon and
flicker were only visible on the camera.

## Free code space

Unused `0xFF` bytes in block 0 that patches use for own code. Take a free range, keep a gap to the neighbours and
add a row. A test compares the "in main" rows with `patches.json`.

| From | To (exclusive) | Used by | State |
|---|---|---|---|
| `0x26ff0` | `0x27013` | `usb-d0de-vbat` | in main |
| `0x27400` | `0x27800` | `osd-battery-percent-lv`, `osd-battery-percent-lv-b` | in main |
| `0x27800` | `0x2780d` | `usb-shutter-count` | in main |
| `0x27810` | `0x2781d` | `usb-sensor-temp` | in main |
| `0x27820` | `0x27870` | `fw-screen-build-tag` | in main |
| `0x28000` | `0x28d68` | `osd-battery-percent-lv`, `osd-battery-percent-lv-b` | in main |
| `0x28e00` | `0x28e4e` | `usb-dev-peek` | in main |
| `0x29000` | `0x290e1` | block memory dump, pull request 8 (parked) | branch |
| `0x29100` | `0x2abd4` | colour wheel experiment | branch |
| `0x2ac00` | `0x2ac7d` | `video-rotation-flag` | in main |
| `0x2b000` | `0x2b17a` | `button-unlock-arrows-27` | in main |
| `0x2b200` | `0x2b7e1` | live view over HDMI experiment | branch |

Before you use a range that is not listed, check that your original file holds only `0xFF` there. The `old` bytes of the edit
make the tool check it again. Other tools for this camera may use the same space: a third-party patch uses `0x26ff0`.

## USB (PTP) property table

Many patches change one 40-byte record of this table. Fields known so far (`usb-shutter-count` is a small example):

| Offset | Size | Meaning |
|---|---|---|
| `0x00` | 2 | property code, for example `0xd05f` |
| `0x04` | 4 | update handler |
| `0x08` | 4 | handler that builds the description |
| `0x0c` | 4 | getter |
| `0x10` | 4 | setter, 0 = cannot be written |
| `0x14` | 2 | id of the camera setting |
| `0x18` | 4 | pointer to the value list or range |
| `0x1c` | 2 | number of entries |
| `0x24` | 1 | PTP data type (4 = UINT16, 6 = UINT32) |
| `0x26` | 1 | 0 = read only, 1 = read and write |
| `0x27` | 1 | form: 1 = range, 2 = list |

Records for `0xd05f`, `0xd0b3` and `0xd0b6` start at decoded `0x102d5d0`, `0x102deb8` and `0x102df30`. The properties `d0b6` to
`d0b9` are in use by the stock firmware; `usb-dev-peek` takes two of them, which is one reason why it is dev only.

These patches are reached over USB only; the camera's Wi-Fi interface does not offer the properties.

## Reading camera memory

`usb-dev-peek` (needs `--dev`) reads one 32-bit word of RAM at a time: write the address to `d0b6`, read `d0b7`. That is how the
release counter and the sensor temperature were found. It cannot write and cannot run code.
