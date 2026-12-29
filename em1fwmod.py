#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Holm Hänsel
"""Patch tool for the E-M1 (Mark I) firmware 4.6. It never touches a camera and never flashes anything.

It takes the ORIGINAL firmware file that you downloaded yourself, checks that it is exactly the expected build,
applies the chosen byte patches inside the decoded main block, repairs the block checksum and writes a NEW file.
This repository contains no firmware: only offsets, bytes and this script.

Container format (scrambled "OE" blocks, additive 32-bit checksum): reverse-engineered by Altsoph and mx3,
CHDK forum thread 2471, https://chdk.setepontos.com/d/2471-olympus-emjustylus-series-fw-analysis
(independently implemented here).

  python3 em1fwmod.py list
  python3 em1fwmod.py apply OLY_E_109_4600_0000_0000.BIN --patch focus-stacking [--out E1099999.BIN]
  python3 em1fwmod.py check some.BIN                       # container and checksum check only
"""
import argparse
import hashlib
import json
import os
import struct
import sys
import tempfile
from array import array
from pathlib import Path

HERE = Path(__file__).resolve().parent
DECODE_ORDER = (1, 3, 0, 2, 6, 4, 7, 5, 11, 10, 9, 8, 13, 14, 12, 15)
INVERT = bytes(i ^ 0xFF for i in range(256))


class PatchError(Exception):
    pass


def load_patches(path=HERE / "patches.json"):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def decode(data):
    if len(data) % 16:
        raise PatchError("payload is not a multiple of 16 bytes")
    out = bytearray(len(data))
    for out_i, in_i in enumerate(DECODE_ORDER):
        out[out_i::16] = data[in_i::16].translate(INVERT)
    return bytes(out)


def encode(data):
    if len(data) % 16:
        raise PatchError("payload is not a multiple of 16 bytes")
    out = bytearray(len(data))
    for in_i, out_i in enumerate(DECODE_ORDER):
        out[out_i::16] = data[in_i::16].translate(INVERT)
    return bytes(out)


def sum32(data):
    if len(data) % 4:
        raise PatchError("checksum data is not a multiple of 4 bytes")
    words = array("I")
    words.frombytes(data)
    if sys.byteorder != "little":
        words.byteswap()
    return sum(words) & 0xFFFFFFFF


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def read_block(data, offset=0):
    """(header, decoded payload, trailer, end offset) of the block at `offset`; checks signature and checksum."""
    if len(data) - offset < 64:
        raise PatchError("file too short for a firmware block")
    header = data[offset:offset + 32]
    if header[:2] != b"OE":
        raise PatchError("not an Olympus firmware container (signature OE missing)")
    size = struct.unpack_from("<I", header, 12)[0]
    end = offset + size + 64
    if not size or size % 16 or end > len(data):
        raise PatchError("invalid block size")
    trailer = data[end - 32:end]
    if header[:28] != trailer[:28]:
        raise PatchError("block header and trailer differ")
    payload = decode(data[offset + 32:end - 32])
    if (sum32(header) + sum32(payload) + sum32(trailer)) & 0xFFFFFFFF:
        raise PatchError("block checksum is wrong")
    return header, payload, trailer, end


def fix_checksum(header, payload, trailer):
    t = bytearray(trailer)
    t[28:32] = b"\0" * 4
    cs = -(sum32(header) + sum32(payload) + sum32(bytes(t))) & 0xFFFFFFFF
    struct.pack_into("<I", t, 28, cs)
    return bytes(t)


def check(data, spec):
    """Raise PatchError unless `data` is the expected original build."""
    digest = sha256(data)
    if digest != spec["source_sha256"]:
        raise PatchError("this is not the expected original %s %s firmware (%s)\n  expected SHA-256 %s\n  found    SHA-256 %s"
                         % (spec["model"], spec["firmware"], spec["source_file"], spec["source_sha256"], digest))
    header, _, _, _ = read_block(data)
    if header[2:4].hex() != spec["container"]["model_bytes"]:
        raise PatchError("model bytes in the file header do not match")


def decode_osd_rle3(buf, offset):
    """Pixel indices of one OSD bitmap in format 3 (4-byte header, 10-bit run tokens packed 6 per 8 bytes)."""
    lines = (buf[offset] | (buf[offset + 1] & 0x0F) << 8) + 1
    width = (buf[offset + 1] >> 4 | buf[offset + 2] << 4) + 1
    if buf[offset + 3] != 3:
        raise PatchError("no format-3 bitmap at %#x" % offset)
    px, i = bytearray(), offset + 4
    while len(px) < width * lines:
        word = int.from_bytes(buf[i:i + 8].ljust(8, b"\0"), "little")
        used = 0
        while used < 6 and len(px) < width * lines:
            t = word >> (10 * used) & 0x3FF
            px.extend([t >> 2] * ((t & 3) + 1))
            used += 1
        i += 8 if used == 6 else (10 * used + 7) // 8
    if len(px) != width * lines:
        raise PatchError("bitmap at %#x does not decode cleanly" % offset)
    return width, lines, bytes(px)


def derived_new(data, edit):
    """Bytes of an edit whose content comes from the user's own original file (no firmware bytes in this repo)."""
    src = edit["new_from_original"]
    offset = 0
    for _ in range(src["block"] + 1):
        _, payload, _, end = read_block(data, offset)
        offset = end
    out = bytearray()
    for g in src["glyphs"]:
        w, h, px = decode_osd_rle3(payload, int(g["offset"], 16))
        if (w, h) != tuple(src["size"]):
            raise PatchError("glyph at %s is %dx%d, expected %dx%d" % (g["offset"], w, h, *src["size"]))
        colors = {int(k, 16): v for k, v in src["colors"][g["colors"]].items()}
        try:
            out += bytes(colors[c] for c in px)
        except KeyError:
            raise PatchError("glyph at %s uses an unexpected colour" % g["offset"])
    return bytes(out) + bytes.fromhex(src.get("tail", ""))


def build_tag(ids):
    """Three hex digits that name a patch set (its ids, in any order). `fw-screen-build-tag` shows them on the camera."""
    return hashlib.sha256("+".join(sorted(ids)).encode()).hexdigest()[:3].upper()


def tag_new(ids, edit):
    """Bytes of an edit that holds the build tag: prefix + tag as UTF-16LE text, zero-filled to the edit's length."""
    text = (edit["new_from_build"]["prefix"] + build_tag(ids)).encode("utf-16-le") + b"\0\0"
    return text.ljust(len(bytes.fromhex(edit["old"])), b"\0")


def apply(data, spec, ids, dev=False):
    """The patched file as bytes. Only block 0 changes; its checksum is repaired.
    Patches marked dev_only (debug tools, never for a normal camera) need dev=True."""
    check(data, spec)
    by_id = {p["id"]: p for p in spec["patches"]}
    dupes = sorted({i for i in ids if ids.count(i) > 1})
    if dupes:
        raise PatchError("patch given more than once: %s" % ", ".join(dupes))
    for i in ids:
        if i not in by_id:
            raise PatchError("unknown patch %r (have: %s)" % (i, ", ".join(by_id)))
        if by_id[i].get("dev_only") and not dev:
            raise PatchError("patch %s is a debug tool for development only (add --dev if you really want it)" % i)
    owner = {}
    for i in ids:
        for e in by_id[i]["edits"]:
            off = int(e["decoded_offset"], 16)
            for b in range(off, off + len(bytes.fromhex(e["old"]))):
                if owner.setdefault(b, i) != i:
                    raise PatchError("patches %s and %s change the same bytes; choose one" % (owner[b], i))
    header, payload, trailer, end = read_block(data)
    payload = bytearray(payload)
    for i in ids:
        p = by_id[i]
        if p["block"] != 0:
            raise PatchError("patch %s is not in block 0" % i)
        for e in p["edits"]:
            if "new_from_original" in e:
                new = derived_new(data, e)
            elif "new_from_build" in e:
                new = tag_new(ids, e)
            else:
                new = bytes.fromhex(e["new"])
            off, old = int(e["decoded_offset"], 16), bytes.fromhex(e["old"])
            if len(old) != len(new) or payload[off:off + len(old)] != old:
                raise PatchError("patch %s: the bytes at %#x are not what the patch expects" % (i, off))
            payload[off:off + len(new)] = new
    payload = bytes(payload)
    out = data[:32] + encode(payload) + fix_checksum(header, payload, trailer) + data[end:]
    read_block(out)  # the result must pass the same checks as an original
    return out


def write_new(path, data, force=False):
    path = Path(path)
    if path.exists() and not force:
        raise PatchError("%s exists already (use --force to replace it)" % path)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), suffix=".part")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def check_all(data, spec):
    """Check every block of a container. Returns (block count, model bytes, what the file is)."""
    if not data:
        raise PatchError("the file is empty")
    offset, count, model = 0, 0, None
    while offset < len(data):
        header, _, _, offset = read_block(data, offset)
        model = model or header[2:4].hex()
        count += 1
    digest = sha256(data)
    if digest == spec["source_sha256"]:
        known = "the original %s" % spec["source_file"]
    else:
        names = [k for k, v in spec.get("golden", {}).items() if v == digest]
        known = ("a known build: %s" % names[0].replace("+", " + ")) if names else "not a known build"
    return count, model, known


def main(argv=None):
    spec = load_patches()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list", help="show the patches")
    a = sub.add_parser("apply", help="write a patched copy of the original firmware")
    a.add_argument("original")
    a.add_argument("--patch", action="append", required=True, help="patch id (repeatable)")
    a.add_argument("--out", help="output file (default: %s in the current folder)" % spec["default_output_name"])
    a.add_argument("--force", action="store_true", help="replace an existing output file")
    a.add_argument("--dev", action="store_true", help="allow patches marked dev only (debug tools)")
    c = sub.add_parser("check", help="check container and checksum of a firmware file")
    c.add_argument("file")
    args = ap.parse_args(argv)
    try:
        if args.cmd == "list":
            print("%s, firmware %s, original SHA-256 %s" % (spec["model"], spec["firmware"], spec["source_sha256"]))
            for p in spec["patches"]:
                print("  %-16s %s [%s]" % (p["id"], p["title"], p["status"]))
                if p.get("superseded_by"):
                    print("  %-16s superseded by %s; kept to rebuild flashed files" % ("", p["superseded_by"]))
                if p.get("dev_only"):
                    print("  %-16s dev only: a debug tool, apply needs --dev; never in a normal build" % "")
            return 0
        data = Path(getattr(args, "original", None) or args.file).read_bytes()
        if args.cmd == "check":
            count, model, known = check_all(data, spec)
            print("container OK: %d block(s), checksums OK, model bytes %s\n  SHA-256 %s\n  %s"
                  % (count, model, sha256(data), known))
            return 0
        out_path = Path(args.out or spec["default_output_name"])
        if out_path.resolve() == Path(args.original).resolve():
            raise PatchError("the output must not be the input file")
        out = apply(data, spec, args.patch, args.dev)
        write_new(out_path, out, args.force)
        print("wrote %s\n  SHA-256 %s\n  changed bytes in the file: %d\n  build tag %s%s"
              % (out_path, sha256(out), sum(1 for x, y in zip(data, out) if x != y), build_tag(args.patch),
                 "" if "fw-screen-build-tag" in args.patch else " (not shown on the camera: fw-screen-build-tag is not in this build)"))
        return 0
    except (PatchError, OSError) as e:
        print("error: %s" % e, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
