import hashlib
import json
import os
import re
import struct
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import em1fwmod as m

ROOT = Path(__file__).resolve().parents[2]
ORIGINAL = Path(os.environ.get("EM1_FIRMWARE") or ROOT / "firmware" / "OLY_E_109_4600_0000_0000.BIN")
FLASHED = ROOT / "out" / "fw" / "em1_4600_pc" / "E1099999_pc.BIN"
BODY1 = ROOT / "download" / "em1_v46" / "E1099999.bin"  # xdel patched file, runs on body 1

if os.environ.get("EM1_FIRMWARE") and not ORIGINAL.is_file():
    raise SystemExit("EM1_FIRMWARE: no such file: %s" % ORIGINAL)
CODE_SPACE = range(0x26ff0, 0x2efe0)  # the unused 0xFF area of block 0, see docs/developing.md

# Digest of the edits of every patch in release 0.2.0. Never change a line: a fix is a new patch id.
RELEASED = {
    "focus-stacking": "aa75997ba11ee09a",
    "video-unlimited": "c8f66c665c4348ce",
    "usb-color-creator": "3b3216282a7abab7",
    "usb-partial-color": "52a523064f72d2ab",
    "sleep-15s": "ed4a44c02ba3b05b",
    "backlight-5s": "1127b02e5a699648",
    "button-unlock-arrows": "ebba8b1474fe20ba",
    "button-unlock-arrows-33": "3dc733a278f13694",
    "button-unlock-arrows-27": "1016679485110409",
    "bitrate-1080p-f75-n36": "052d78326ae85411",
    "bitrate-1080p-f75-n36-rt52": "943ac3e1b31554cc",
    "usb-d0de-vbat": "88902b90f231f227",
    "osd-battery-percent-lv": "faaa6a1dec4beb6d",
    "osd-battery-percent-lv-b": "ea2fc24391bd9a6e",
    "usb-dev-peek": "5e80709b9e3e1bc5",
    "usb-shutter-count": "29e5be1960a0eeea",
    "usb-sensor-temp": "7f008ad899b06ed6",
    "fw-screen-build-tag": "e9acaf91b1967827",
    "video-rotation-flag": "a292967748539b91",
}


def edits_digest(patch):
    keys = ("decoded_offset", "old", "new", "new_from_original", "new_from_build")
    edits = [[e[k] for k in keys if k in e] for e in patch["edits"]]
    return hashlib.sha256(json.dumps(edits, sort_keys=True).encode()).hexdigest()[:16]


def tiny_image(payload):
    """A one-block container in the same format, built from a decoded payload."""
    header = bytearray(32)
    header[:2] = b"OE"
    header[2:4] = bytes.fromhex("1090")
    struct.pack_into("<I", header, 12, len(payload))
    trailer = m.fix_checksum(bytes(header), payload, bytes(header))  # trailer = header with the checksum filled in
    return bytes(header) + m.encode(payload) + trailer


def tiny_spec(image):
    return {"model": "T", "firmware": "0", "source_file": "tiny.BIN", "source_sha256": m.sha256(image),
            "container": {"signature": "OE", "model_bytes": "1090"},
            "patches": [{"id": "p", "title": "p", "block": 0, "edits": [{"decoded_offset": "0x20", "old": "0001", "new": "ffee"}],
                         "status": "test"}]}


class TinyContainer(unittest.TestCase):
    def setUp(self):
        self.payload = bytes(range(64)) * 2  # 128 bytes, bytes 0x20/0x21 are 0x20 0x21 ...
        self.payload = self.payload[:0x20] + b"\x00\x01" + self.payload[0x22:]
        self.image = tiny_image(self.payload)
        self.spec = tiny_spec(self.image)

    def test_roundtrip_and_checksum(self):
        _, payload, _, _ = m.read_block(self.image)
        self.assertEqual(payload, self.payload)

    def test_apply_changes_only_the_patch_and_keeps_a_valid_checksum(self):
        out = m.apply(self.image, self.spec, ["p"])
        _, payload, _, _ = m.read_block(out)  # raises if the checksum is wrong
        self.assertEqual(payload[0x20:0x22], b"\xff\xee")
        self.assertEqual(payload[:0x20] + payload[0x22:], self.payload[:0x20] + self.payload[0x22:])

    def test_build_tag_names_the_patch_set_and_is_written_as_text(self):
        self.assertEqual(m.build_tag(["b", "a"]), m.build_tag(["a", "b"]))  # the order of the ids does not matter
        self.assertNotEqual(m.build_tag(["a"]), m.build_tag(["a", "b"]))
        self.assertRegex(m.build_tag(["a"]), "^[0-9A-F]{3}$")
        spec = tiny_spec(self.image)
        spec["patches"][0]["edits"] = [{"decoded_offset": "0x20", "old": self.payload[0x20:0x2c].hex(),
                                        "new_from_build": {"prefix": "."}}]
        _, payload, _, _ = m.read_block(m.apply(self.image, spec, ["p"]))
        self.assertEqual(payload[0x20:0x2c], ("." + m.build_tag(["p"])).encode("utf-16-le") + b"\0\0\0\0")

    def test_wrong_original_is_refused(self):
        spec = dict(self.spec, source_sha256="0" * 64)
        with self.assertRaises(m.PatchError):
            m.apply(self.image, spec, ["p"])

    def test_unexpected_bytes_are_refused(self):
        spec = tiny_spec(self.image)
        spec["patches"][0]["edits"][0]["old"] = "abcd"
        with self.assertRaises(m.PatchError):
            m.apply(self.image, spec, ["p"])

    def test_unknown_patch_is_refused(self):
        with self.assertRaises(m.PatchError):
            m.apply(self.image, self.spec, ["nope"])

    def test_broken_checksum_is_refused(self):
        bad = bytearray(self.image)
        bad[40] ^= 0xFF
        with self.assertRaises(m.PatchError):
            m.read_block(bytes(bad))

    def test_output_is_not_overwritten_without_force(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "x.BIN"
            m.write_new(p, b"a")
            with self.assertRaises(m.PatchError):
                m.write_new(p, b"b")
            m.write_new(p, b"b", force=True)
            self.assertEqual(p.read_bytes(), b"b")

    def test_a_dev_only_patch_needs_dev(self):
        self.spec["patches"][0]["dev_only"] = True
        with self.assertRaises(m.PatchError):
            m.apply(self.image, self.spec, ["p"])
        _, payload, _, _ = m.read_block(m.apply(self.image, self.spec, ["p"], dev=True))
        self.assertEqual(payload[0x20:0x22], b"\xff\xee")

    def test_a_patch_given_twice_is_refused(self):
        with self.assertRaises(m.PatchError) as e:
            m.apply(self.image, self.spec, ["p", "p"])
        self.assertIn("more than once", str(e.exception))

    def test_patches_that_change_the_same_bytes_are_refused(self):
        spec = tiny_spec(self.image)
        spec["patches"].append({"id": "q", "title": "q", "block": 0, "status": "test",
                                "edits": [{"decoded_offset": "0x21", "old": "0122", "new": "0000"}]})
        with self.assertRaises(m.PatchError) as e:
            m.apply(self.image, spec, ["p", "q"])
        self.assertIn("same bytes", str(e.exception))

    def test_no_part_file_is_left_when_writing_fails(self):
        with tempfile.TemporaryDirectory() as d:
            real = m.os.replace
            m.os.replace = lambda a, b: (_ for _ in ()).throw(OSError("disk full"))
            try:
                with self.assertRaises(OSError):
                    m.write_new(Path(d) / "x.BIN", b"a")
            finally:
                m.os.replace = real
            self.assertEqual(list(Path(d).iterdir()), [])

    def test_check_walks_every_block(self):
        two = self.image + tiny_image(bytes(64))
        count, model, known = m.check_all(two, self.spec)
        self.assertEqual((count, model, known), (2, "1090", "not a known build"))
        self.assertEqual(m.check_all(self.image, self.spec)[2], "the original tiny.BIN")
        with self.assertRaises(m.PatchError):
            m.check_all(b"", self.spec)
        bad = bytearray(two)
        bad[-1] ^= 1  # break the checksum of the second block only
        with self.assertRaises(m.PatchError):
            m.check_all(bytes(bad), self.spec)


class CommandLine(unittest.TestCase):
    """main() with the real patches.json and small files; no firmware needed."""

    def run_main(self, *argv):
        from contextlib import redirect_stderr, redirect_stdout
        import io
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = m.main(list(argv))
        return code, out.getvalue(), err.getvalue()

    def test_list_names_every_patch(self):
        code, out, _ = self.run_main("list")
        self.assertEqual(code, 0)
        for p in m.load_patches()["patches"]:
            self.assertIn(p["id"], out)

    def test_check_reports_blocks(self):
        payload = bytes(128)
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "t.BIN"
            f.write_bytes(tiny_image(payload))
            code, out, _ = self.run_main("check", str(f))
        self.assertEqual(code, 0)
        self.assertIn("1 block(s)", out)
        self.assertIn("not a known build", out)

    def test_apply_refuses_a_file_that_is_not_the_original(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "t.BIN"
            f.write_bytes(tiny_image(bytes(128)))
            code, _, err = self.run_main("apply", str(f), "--patch", "sleep-15s", "--out", str(Path(d) / "o.BIN"))
            self.assertEqual(code, 1)
            self.assertIn("not the expected original", err)
            self.assertFalse((Path(d) / "o.BIN").exists())

    def test_apply_refuses_to_write_over_its_input(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "t.BIN"
            f.write_bytes(b"x")
            code, _, err = self.run_main("apply", str(f), "--patch", "sleep-15s", "--out", str(f))
            self.assertEqual(code, 1)
            self.assertIn("must not be the input", err)
            self.assertEqual(f.read_bytes(), b"x")


class PatchData(unittest.TestCase):
    """patches.json by itself; no firmware needed, so CI checks every contribution."""

    def setUp(self):
        self.spec = m.load_patches()
        self.by_id = {p["id"]: p for p in self.spec["patches"]}

    @staticmethod
    def span(edit):
        start = int(edit["decoded_offset"], 16)
        return start, start + len(bytes.fromhex(edit["old"]))

    def successors(self, pid):
        out = []
        while self.by_id[pid].get("superseded_by"):
            pid = self.by_id[pid]["superseded_by"]
            self.assertNotIn(pid, out, "superseded_by runs in a circle")
            out.append(pid)
        return out

    def test_every_patch_is_complete(self):
        self.assertEqual(len(self.by_id), len(self.spec["patches"]), "patch id used twice")
        for p in self.spec["patches"]:
            with self.subTest(p["id"]):
                self.assertRegex(p["id"], r"^[a-z0-9]+(-[a-z0-9]+)*$")
                self.assertEqual(p["block"], 0)
                for key in ("title", "status", "origin", "edits"):
                    self.assertTrue(p.get(key), key)
                self.assertIn(p.get("superseded_by", p["id"]), self.by_id)
                for e in p["edits"]:
                    self.assertEqual(sum(k in e for k in ("new", "new_from_original", "new_from_build")), 1)
                    start, end = self.span(e)
                    self.assertGreater(end, start)
                    if p["id"] not in ("focus-stacking", "video-unlimited"):  # third-party bytes, meaning not known
                        self.assertTrue(e.get("note"), "edit at %s has no note" % e["decoded_offset"])
                    if "new" in e:
                        self.assertEqual(len(bytes.fromhex(e["new"])), end - start, e["decoded_offset"])
                        self.assertNotEqual(e["new"], e["old"], e["decoded_offset"])

    def test_released_patches_are_unchanged(self):
        for pid, digest in RELEASED.items():
            self.assertIn(pid, self.by_id)
            self.assertEqual(edits_digest(self.by_id[pid]), digest, "%s is released: add a new id instead" % pid)

    def test_only_a_patch_and_its_successor_share_bytes(self):
        for pid in self.by_id:
            self.successors(pid)
        owner = {}
        for p in self.spec["patches"]:
            for e in p["edits"]:
                for b in range(*self.span(e)):
                    for other in owner.setdefault(b, []):
                        self.assertNotEqual(other, p["id"], "%s changes %#x twice" % (other, b))
                        self.assertTrue(other in self.successors(p["id"]) or p["id"] in self.successors(other),
                                        "%s and %s both change %#x" % (other, p["id"], b))
                    owner[b].append(p["id"])

    def test_golden_builds_use_known_patches(self):
        for key, digest in self.spec["golden"].items():
            ids = key.split("+")
            self.assertEqual(len(ids), len(set(ids)), key)
            self.assertLessEqual(set(ids), set(self.by_id), key)
            self.assertRegex(digest, "^[0-9a-f]{64}$")

    def test_code_space_table_matches_the_patches(self):
        text = (Path(m.__file__).resolve().parent / "docs" / "developing.md").read_text(encoding="utf-8")
        rows = [(int(a, 16), int(b, 16), set(re.findall(r"`([^`]+)`", ids)), state) for a, b, ids, state in
                re.findall(r"^\| `(0x[0-9a-f]+)` \| `(0x[0-9a-f]+)` \| (.+) \| (in main|branch) \|$", text, re.M)]
        self.assertEqual(len(rows), len(re.findall(r"^\| *`0x[0-9a-fA-F]+` *\| *`0x[0-9a-fA-F]+`", text, re.M)),
                         "a row of the code-space table has the wrong form")
        self.assertEqual(rows, sorted(rows, key=lambda r: r[0]))
        for a, b in zip(rows, rows[1:]):
            self.assertLessEqual(a[1], b[0], "rows overlap at %#x" % b[0])
        listed = {(b, i) for start, end, ids, state in rows if state == "in main" for i in ids for b in range(start, end)}
        used = {(b, p["id"]) for p in self.spec["patches"] for e in p["edits"]
                for b in range(*self.span(e)) if b in CODE_SPACE}
        wrong = sorted(listed ^ used)
        self.assertFalse(wrong, "docs/developing.md and patches.json differ, first at %#x (%s)" % (wrong or [(0, "")])[0])


@unittest.skipUnless(ORIGINAL.exists(), "original firmware not present")
class RealFirmware(unittest.TestCase):
    def test_every_golden_build_can_be_rebuilt(self):
        spec = m.load_patches()
        data = ORIGINAL.read_bytes()
        for key, digest in spec["golden"].items():
            with self.subTest(key):
                self.assertEqual(m.sha256(m.apply(data, spec, key.split("+"), dev=True)), digest)

    def test_focus_stacking_matches_the_camera_tested_file(self):
        spec = m.load_patches()
        data = ORIGINAL.read_bytes()
        out = m.apply(data, spec, ["focus-stacking"])
        self.assertEqual(m.sha256(out), spec["golden"]["focus-stacking"])
        self.assertEqual(sum(1 for a, b in zip(data, out) if a != b), 5)  # 2 patch bytes (scrambled) + 3 checksum bytes

    def test_usb_patches_do_not_depend_on_the_third_party_bytes(self):
        spec = m.load_patches()
        data = ORIGINAL.read_bytes()
        out = m.apply(data, spec, ["usb-color-creator", "usb-partial-color"])
        self.assertEqual(m.sha256(out), spec["golden"]["usb-color-creator+usb-partial-color"])
        _, a, _, _ = m.read_block(data)
        _, b, _, _ = m.read_block(out)
        changed = [i for i in range(len(a)) if a[i] != b[i]]
        self.assertTrue(changed and all(0x102dec0 <= i < 0x102df30 for i in changed))  # only the table rows d0b3-d0b5
        self.assertNotIn(0x1d215d, changed)
        self.assertNotIn(0x378839, changed)

    def test_xdel_patches_give_the_body1_file(self):
        spec = m.load_patches()
        ids = ["focus-stacking", "video-unlimited"]
        out = m.apply(ORIGINAL.read_bytes(), spec, ids)
        self.assertEqual(m.sha256(out), spec["golden"]["+".join(ids)])
        if BODY1.exists():
            self.assertEqual(out, BODY1.read_bytes())

    @unittest.skipUnless(FLASHED.exists(), "flashed build not present")
    def test_all_four_patches_give_the_flashed_build(self):
        spec = m.load_patches()
        ids = ["focus-stacking", "video-unlimited", "usb-color-creator", "usb-partial-color"]
        out = m.apply(ORIGINAL.read_bytes(), spec, ids)
        self.assertEqual(m.sha256(out), spec["golden"]["+".join(ids)])
        self.assertEqual(out, FLASHED.read_bytes())

    def test_sleep_patch_gives_the_camera_tested_file(self):
        spec = m.load_patches()
        ids = ["focus-stacking", "video-unlimited", "usb-color-creator", "usb-partial-color", "sleep-15s"]
        out = m.apply(ORIGINAL.read_bytes(), spec, ids)
        self.assertEqual(m.sha256(out), spec["golden"]["+".join(ids)])

    def test_body2_patches_give_the_camera_tested_combined_file(self):
        spec = m.load_patches()
        base = ["focus-stacking", "video-unlimited", "usb-color-creator", "usb-partial-color", "sleep-15s"]
        extra = ["backlight-5s", "button-unlock-arrows", "bitrate-1080p-f75-n36", "usb-d0de-vbat"]
        data = ORIGINAL.read_bytes()
        for pid in extra:  # each one alone on top of the body-2 base, as flashed one by one
            out = m.apply(data, spec, base + [pid])
            self.assertEqual(m.sha256(out), spec["golden"]["+".join(base + [pid])], pid)
        out = m.apply(data, spec, base + extra)
        self.assertEqual(m.sha256(out), spec["golden"]["+".join(base + extra)])

    def test_own_body2_patches_do_not_depend_on_the_third_party_bytes(self):
        spec = m.load_patches()
        ids = ["backlight-5s", "button-unlock-arrows", "bitrate-1080p-f75-n36", "usb-d0de-vbat"]
        data = ORIGINAL.read_bytes()
        out = m.apply(data, spec, ids)
        self.assertEqual(m.sha256(out), spec["golden"]["+".join(ids)])
        _, a, _, _ = m.read_block(data)
        _, b, _, _ = m.read_block(out)
        changed = {i for i in range(len(a)) if a[i] != b[i]}
        self.assertFalse(changed & set(range(0x1d215d, 0x1d215f)) or changed & set(range(0x378839, 0x378845)))

    def test_successors_give_their_golden_builds_and_differ_only_where_expected(self):
        spec = m.load_patches()
        base = ["focus-stacking", "video-unlimited", "usb-color-creator", "usb-partial-color", "sleep-15s"]
        data = ORIGINAL.read_bytes()
        for pid in ["button-unlock-arrows-33", "bitrate-1080p-f75-n36-rt52"]:
            out = m.apply(data, spec, base + [pid])
            self.assertEqual(m.sha256(out), spec["golden"]["+".join(base + [pid])], pid)
        combo2 = base + ["backlight-5s", "button-unlock-arrows-33", "bitrate-1080p-f75-n36-rt52", "usb-d0de-vbat"]
        combo1 = base + ["backlight-5s", "button-unlock-arrows", "bitrate-1080p-f75-n36", "usb-d0de-vbat"]
        out2 = m.apply(data, spec, combo2)
        self.assertEqual(m.sha256(out2), spec["golden"]["+".join(combo2)])
        _, a, _, _ = m.read_block(m.apply(data, spec, combo1))
        _, b, _, _ = m.read_block(out2)
        changed = {i for i in range(len(a)) if a[i] != b[i]}
        table_b_fine = {o + k for o in (0x6191e4, 0x6191f4, 0x619204) for k in range(4)}
        buttons = set(range(0x5c9778, 0x5c9780)) | set(range(0x5cb3ec, 0x5cb3f6)) | set(range(0x5cb400, 0x5cb40a))
        self.assertTrue(changed and changed <= table_b_fine | buttons)  # Table A (real bitrate) is the same as combo1
        _, payload, _, _ = m.read_block(out2)
        ptr = struct.unpack_from("<I", payload, 0x5cb3ec)[0] - 0x6daf1020  # decoded offset of the 33-value list
        values = struct.unpack_from("<33H", payload, ptr)
        self.assertEqual(values[:4], (16, 2075, 426, 2352))
        self.assertEqual(values[4:], struct.unpack_from("<29H", a, 0x5c9780))  # sid 56 list untouched
        old_arrow = struct.unpack_from("<8H", a, 0x5c9770)  # stock right-button list (combo1 does not touch it)
        self.assertTrue(set(old_arrow) <= set(values))  # every stock arrow value stays valid

    def test_osd_battery_gives_the_body1_build_and_changes_only_its_bytes(self):
        spec = m.load_patches()
        combo1 = ["focus-stacking", "video-unlimited", "usb-color-creator", "usb-partial-color", "sleep-15s",
                  "backlight-5s", "button-unlock-arrows", "bitrate-1080p-f75-n36", "usb-d0de-vbat"]
        data = ORIGINAL.read_bytes()
        for ids in (["osd-battery-percent-lv"], combo1 + ["osd-battery-percent-lv"]):
            self.assertEqual(m.sha256(m.apply(data, spec, ids)), spec["golden"]["+".join(ids)])
        _, a, _, _ = m.read_block(m.apply(data, spec, combo1))
        _, b, _, _ = m.read_block(m.apply(data, spec, combo1 + ["osd-battery-percent-lv"]))
        changed = {i for i in range(len(a)) if a[i] != b[i]}
        allowed = set(range(0x27400, 0x27800)) | set(range(0x28000, 0x28d68)) | {0xbce978, 0xbce979} | set(range(0xb29eb6, 0xb29ebc))
        self.assertTrue(changed and changed <= allowed)

    def test_osd_font_comes_from_the_original_not_from_the_repo(self):
        spec = m.load_patches()
        edit = [e for p in spec["patches"] if p["id"] == "osd-battery-percent-lv" for e in p["edits"]
                if "new_from_original" in e][0]
        self.assertNotIn("new", edit)
        font = m.derived_new(ORIGINAL.read_bytes(), edit)
        self.assertEqual(len(font), len(bytes.fromhex(edit["old"])))
        self.assertTrue(set(font) <= set(range(7)))

    def test_a_bitmap_that_is_not_format_3_is_refused(self):
        with self.assertRaises(m.PatchError):
            m.decode_osd_rle3(bytes([0x15, 0xc0, 0x00, 0x02]) + bytes(16), 0)

    def test_dev_peek_needs_dev_and_changes_only_its_bytes(self):
        spec = m.load_patches()
        combo1 = ["focus-stacking", "video-unlimited", "usb-color-creator", "usb-partial-color", "sleep-15s",
                  "backlight-5s", "button-unlock-arrows", "bitrate-1080p-f75-n36", "usb-d0de-vbat"]
        data = ORIGINAL.read_bytes()
        with self.assertRaises(m.PatchError):
            m.apply(data, spec, ["usb-dev-peek"])  # a debug tool is never applied by accident
        for ids in (["usb-dev-peek"], combo1 + ["osd-battery-percent-lv", "usb-dev-peek"]):
            self.assertEqual(m.sha256(m.apply(data, spec, ids, dev=True)), spec["golden"]["+".join(ids)])
        _, a, _, _ = m.read_block(m.apply(data, spec, combo1 + ["osd-battery-percent-lv"]))
        _, b, _, _ = m.read_block(m.apply(data, spec, combo1 + ["osd-battery-percent-lv", "usb-dev-peek"], dev=True))
        changed = {i for i in range(len(a)) if a[i] != b[i]}
        self.assertTrue(changed and changed <= set(range(0x28e00, 0x29000)) | set(range(0x102df30, 0x102df80)))
        rec = b[0x102df30:0x102df80]
        self.assertEqual((rec[0x24], rec[0x26], rec[0x27]), (6, 1, 1))  # d0b6: UINT32, rw, range
        self.assertEqual((rec[0x28 + 0x24], rec[0x28 + 0x26], rec[0x28 + 0x27]), (6, 0, 1))  # d0b7: UINT32, ro, range
        self.assertEqual(struct.unpack_from("<I", rec, 0x18)[0], 0x6eb1caa0)  # the camera's own d059 range list

    def test_shutter_count_gives_its_builds_and_changes_only_its_bytes(self):
        spec = m.load_patches()
        combo1 = ["focus-stacking", "video-unlimited", "usb-color-creator", "usb-partial-color", "sleep-15s",
                  "backlight-5s", "button-unlock-arrows", "bitrate-1080p-f75-n36", "usb-d0de-vbat"]
        data = ORIGINAL.read_bytes()
        base = combo1 + ["osd-battery-percent-lv"]
        for ids, dev in ((["usb-shutter-count"], False), (base + ["usb-shutter-count"], False),
                         (base + ["usb-dev-peek", "usb-shutter-count"], True)):
            self.assertEqual(m.sha256(m.apply(data, spec, ids, dev=dev)), spec["golden"]["+".join(ids)])
        _, a, _, _ = m.read_block(m.apply(data, spec, base))
        _, b, _, _ = m.read_block(m.apply(data, spec, base + ["usb-shutter-count"]))
        changed = {i for i in range(len(a)) if a[i] != b[i]}
        self.assertTrue(changed and changed <= set(range(0x27800, 0x27810)) | set(range(0x102d5d0, 0x102d5f8)))
        rec = b[0x102d5d0:0x102d5f8]
        self.assertEqual(struct.unpack_from("<H", rec, 0)[0], 0xd05f)
        self.assertEqual(struct.unpack_from("<I", rec, 0x0c)[0], 0x6daf1020 + 0x27800)  # getter = our code
        self.assertEqual(struct.unpack_from("<I", rec, 0x10)[0], 0)  # no setter: the count cannot be written
        self.assertEqual((rec[0x24], rec[0x26], rec[0x27]), (6, 0, 1))  # UINT32, read only, range

    def test_sensor_temp_gives_its_builds_and_changes_only_its_bytes(self):
        spec = m.load_patches()
        combo1 = ["focus-stacking", "video-unlimited", "usb-color-creator", "usb-partial-color", "sleep-15s",
                  "backlight-5s", "button-unlock-arrows", "bitrate-1080p-f75-n36", "usb-d0de-vbat"]
        data = ORIGINAL.read_bytes()
        base = combo1 + ["osd-battery-percent-lv", "usb-shutter-count"]
        for ids, dev in ((["usb-sensor-temp"], False), (base + ["usb-sensor-temp"], False),
                         (combo1 + ["osd-battery-percent-lv", "usb-dev-peek", "usb-shutter-count", "usb-sensor-temp"], True)):
            self.assertEqual(m.sha256(m.apply(data, spec, ids, dev=dev)), spec["golden"]["+".join(ids)])
        _, a, _, _ = m.read_block(m.apply(data, spec, base))
        _, b, _, _ = m.read_block(m.apply(data, spec, base + ["usb-sensor-temp"]))
        changed = {i for i in range(len(a)) if a[i] != b[i]}
        self.assertTrue(changed and changed <= set(range(0x27810, 0x27820)) | set(range(0x102d468, 0x102d490)))
        rec = b[0x102d468:0x102d490]
        self.assertEqual(struct.unpack_from("<H", rec, 0)[0], 0xd056)
        self.assertEqual(struct.unpack_from("<I", rec, 0x0c)[0], 0x6daf1020 + 0x27810)
        self.assertEqual(struct.unpack_from("<I", rec, 0x10)[0], 0)
        self.assertEqual((rec[0x24], rec[0x26], rec[0x27]), (6, 0, 1))

    def test_build_tag_gives_its_builds_and_changes_only_its_bytes(self):
        spec = m.load_patches()
        combo1 = ["focus-stacking", "video-unlimited", "usb-color-creator", "usb-partial-color", "sleep-15s",
                  "backlight-5s", "button-unlock-arrows", "bitrate-1080p-f75-n36", "usb-d0de-vbat"]
        data = ORIGINAL.read_bytes()
        base = combo1 + ["osd-battery-percent-lv", "usb-shutter-count", "usb-sensor-temp"]
        peek = combo1 + ["osd-battery-percent-lv", "usb-dev-peek", "usb-shutter-count", "usb-sensor-temp"]
        for ids, dev in ((["fw-screen-build-tag"], False), (base + ["fw-screen-build-tag"], False),
                         (peek + ["fw-screen-build-tag"], True)):
            self.assertEqual(m.sha256(m.apply(data, spec, ids, dev=dev)), spec["golden"]["+".join(ids)])
        self.assertEqual((m.build_tag(["fw-screen-build-tag"]), m.build_tag(base + ["fw-screen-build-tag"]),
                          m.build_tag(peek + ["fw-screen-build-tag"])), ("ACE", "8BB", "FEC"))
        _, a, _, _ = m.read_block(m.apply(data, spec, base))
        ids = base + ["fw-screen-build-tag"]
        _, b, _, _ = m.read_block(m.apply(data, spec, ids))
        changed = {i for i in range(len(a)) if a[i] != b[i]}
        self.assertTrue(changed and changed <= set(range(0x27820, 0x27870)) | set(range(0xb8f0ba, 0xb8f0be)))
        self.assertEqual(b[0x27864:0x27870], ("." + m.build_tag(ids)).encode("utf-16-le") + b"\0\0\0\0")
        self.assertEqual(set(a[0x27820:0x27870]), {0xff})  # the code space was unused
        base_addr = 0x6daf1020
        site, code, setter = base_addr + 0xb8f0b9, base_addr + 0x27820, 0x6e65d6ec
        self.assertEqual(a[0xb8f0b9], 0xdd)  # call
        self.assertEqual(site + struct.unpack_from("<i", a, 0xb8f0ba)[0], setter)  # stock: the text setter
        self.assertEqual(site + struct.unpack_from("<i", b, 0xb8f0ba)[0], code)  # patched: our code
        self.assertEqual(b[0xb8f0be:0xb8f0c0], a[0xb8f0be:0xb8f0c0])  # register list and frame size unchanged
        self.assertEqual(code + 0x06 + struct.unpack_from("<i", b, 0x27820 + 0x07)[0], setter)  # jmp for an empty text
        self.assertEqual(code + 0x3a + struct.unpack_from("<i", b, 0x27820 + 0x3b)[0], setter)  # call with our buffer
        self.assertEqual(struct.unpack_from("<I", b, 0x27820 + 0x26)[0], base_addr + 0x27864)  # the tag text

    def test_video_rotation_gives_its_builds_and_changes_only_its_bytes(self):
        spec = m.load_patches()
        combo1 = ["focus-stacking", "video-unlimited", "usb-color-creator", "usb-partial-color", "sleep-15s",
                  "backlight-5s", "button-unlock-arrows", "bitrate-1080p-f75-n36", "usb-d0de-vbat"]
        data = ORIGINAL.read_bytes()
        base = combo1 + ["osd-battery-percent-lv", "usb-shutter-count", "usb-sensor-temp", "fw-screen-build-tag"]
        for ids in (["video-rotation-flag"], base + ["video-rotation-flag"]):
            self.assertEqual(m.sha256(m.apply(data, spec, ids)), spec["golden"]["+".join(ids)])
        _, a, _, _ = m.read_block(data)
        _, b, _, _ = m.read_block(m.apply(data, spec, ["video-rotation-flag"]))
        changed = {i for i in range(len(a)) if a[i] != b[i]}
        self.assertTrue(changed and changed <= set(range(0x2ac00, 0x2ac7d)) | set(range(0xfbb091, 0xfbb096)))
        self.assertEqual(set(a[0x2ac00:0x2ac7d]), {0xff})  # the code space was unused
        base_addr = 0x6daf1020
        site, code, getter = base_addr + 0xfbb091, base_addr + 0x2ac00, 0x6db4721d
        self.assertEqual(site, 0x6eaac0b1)
        self.assertEqual(b[0xfbb091], 0xdc)  # jmp
        self.assertEqual(site + struct.unpack_from("<i", b, 0xfbb092)[0], code)
        self.assertEqual(b[0x2ac00:0x2ac03], a[0xfbb091:0xfbb094])  # the replaced store comes first
        self.assertEqual(b[0x2ac03], 0xdd)  # call
        self.assertEqual(code + 3 + struct.unpack_from("<i", b, 0x2ac04)[0], getter)
        self.assertEqual(b[0x2ac17:0x2ac1b], a[0xfbb094:0xfbb098])  # clr d0 and the stock ret
        for at, target in ((13, 27), (17, 63), (21, 89), (61, 23), (87, 23), (123, 23)):  # branches, by stub offset
            self.assertEqual(at + struct.unpack_from("<b", b, 0x2ac00 + at + 1)[0], target)

    def test_release_0_2_0_build(self):
        spec = m.load_patches()
        rc1 = ["focus-stacking", "video-unlimited", "usb-color-creator", "usb-partial-color", "sleep-15s",
               "backlight-5s", "button-unlock-arrows-33", "bitrate-1080p-f75-n36-rt52", "usb-d0de-vbat",
               "osd-battery-percent-lv", "usb-shutter-count", "usb-sensor-temp", "fw-screen-build-tag",
               "video-rotation-flag"]
        ids = [{"button-unlock-arrows-33": "button-unlock-arrows-27",
                "osd-battery-percent-lv": "osd-battery-percent-lv-b"}.get(i, i) for i in rc1]
        data = ORIGINAL.read_bytes()
        self.assertEqual(m.sha256(m.apply(data, spec, rc1)), spec["golden"]["+".join(rc1)])  # first candidate
        out = m.apply(data, spec, ids)
        self.assertEqual(m.sha256(out), spec["golden"]["+".join(ids)])
        self.assertEqual((m.build_tag(rc1), m.build_tag(ids)), ("9B0", "BF5"))
        _, a, _, _ = m.read_block(m.apply(data, spec, rc1))
        _, b, _, _ = m.read_block(out)
        base = 0x6daf1020
        vals = struct.unpack_from("<27H", b, 0x2b144)
        self.assertEqual(len(set(vals)), 27)
        for sid_ptr in (0x5cb3ec, 0x5cb400):  # both arrow buttons: own list, 27 values
            self.assertEqual(struct.unpack_from("<IIH", b, sid_ptr)[::2], (base + 0x2b144, 54))
        for rule in (0x58e54c, 0x58e5bc):  # three cases each: map pointer and pair count
            for case, eff in enumerate((2000, 85, None)):
                ptr, count = struct.unpack_from("<II", b, rule + 16 * case + 8)
                self.assertEqual((ptr, count), (base + 0x2b000 + 108 * case, 27))
                pairs = struct.unpack_from("<54H", b, ptr - base)
                self.assertEqual(pairs[0::2], vals)
                self.assertEqual(pairs[1::2], vals if eff is None else (eff,) * 27)
        self.assertEqual(b[0x27495:0x27498], bytes.fromhex("2d8003"))  # line width 896 as a constant
        self.assertEqual(a[0x27495:0x27498], bytes.fromhex("f86408"))

    def test_build_tags_of_the_known_builds_differ(self):
        spec = m.load_patches()
        tags = {}
        for key in spec["golden"]:
            if "fw-screen-build-tag" not in key.split("+"):
                continue  # a build without the patch shows no tag
            tags.setdefault(m.build_tag(key.split("+")), []).append(key)
        self.assertEqual([v for v in tags.values() if len(v) > 1], [])

    def test_superseded_and_successor_cannot_be_combined(self):
        spec = m.load_patches()
        for a, b in [("button-unlock-arrows", "button-unlock-arrows-33"),
                     ("bitrate-1080p-f75-n36", "bitrate-1080p-f75-n36-rt52")]:
            with self.assertRaises(m.PatchError):
                m.apply(ORIGINAL.read_bytes(), spec, [a, b])

    def test_a_modified_original_is_refused(self):
        spec = m.load_patches()
        data = bytearray(ORIGINAL.read_bytes())
        data[100] ^= 1
        with self.assertRaises(m.PatchError):
            m.apply(bytes(data), spec, ["focus-stacking"])


if __name__ == "__main__":
    unittest.main()
