import hashlib
import struct
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import em1fwmod as m

ROOT = Path(__file__).resolve().parents[2]
ORIGINAL = ROOT / "firmware" / "OLY_E_109_4600_0000_0000.BIN"
FLASHED = ROOT / "out" / "fw" / "em1_4600_pc" / "E1099999_pc.BIN"
BODY1 = ROOT / "download" / "em1_v46" / "E1099999.bin"  # xdel patched file, runs on body 1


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


@unittest.skipUnless(ORIGINAL.exists(), "original firmware not present")
class RealFirmware(unittest.TestCase):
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

    def test_dev_dump_needs_dev_requires_peek_and_changes_only_its_bytes(self):
        spec = m.load_patches()
        combo1 = ["focus-stacking", "video-unlimited", "usb-color-creator", "usb-partial-color", "sleep-15s",
                  "backlight-5s", "button-unlock-arrows", "bitrate-1080p-f75-n36", "usb-d0de-vbat"]
        full = combo1 + ["osd-battery-percent-lv", "usb-dev-peek", "usb-shutter-count", "usb-sensor-temp",
                         "usb-dev-dump"]
        data = ORIGINAL.read_bytes()
        with self.assertRaises(m.PatchError):
            m.apply(data, spec, ["usb-dev-peek", "usb-dev-dump"])  # a debug tool is never applied by accident
        for ids in (["usb-dev-peek", "usb-dev-dump"], full):
            self.assertEqual(m.sha256(m.apply(data, spec, ids, dev=True)), spec["golden"]["+".join(ids)])
        base = combo1 + ["osd-battery-percent-lv", "usb-dev-peek"]
        _, a, _, _ = m.read_block(m.apply(data, spec, base, dev=True))
        _, b, _, _ = m.read_block(m.apply(data, spec, base + ["usb-dev-dump"], dev=True))
        changed = {i for i in range(len(a)) if a[i] != b[i]}
        allowed = (set(range(0x29000, 0x290e1)) | set(range(0x102df80, 0x102dfa8))
                   | set(range(0xf605de, 0xf605e5)))  # cave stubs, d0b8 record, redirected init call
        self.assertTrue(changed and changed <= allowed)
        rec = b[0x102df80:0x102dfa8]
        self.assertEqual(struct.unpack_from("<H", rec, 0)[0], 0xd0b8)
        self.assertEqual(struct.unpack_from("<I", rec, 0x0c)[0], 0x6daf1020 + 0x29030)  # getter stub
        self.assertEqual(struct.unpack_from("<I", rec, 0x10)[0], 0x6daf1020 + 0x29010)  # setter stub
        self.assertEqual((rec[0x24], rec[0x26], rec[0x27]), (6, 1, 1))  # UINT32, rw, range
        call = b[0xf605de:0xf605e5]
        self.assertEqual(call[0], 0xdd)  # still a CALL (d32,PC), regs [] frame 4
        self.assertEqual(call[5:7], b"\x00\x04")
        self.assertEqual((0x6ea515fe + struct.unpack_from("<i", call, 1)[0]) & 0xffffffff,
                         0x6daf1020 + 0x290c0)  # redirected to the register wrapper

    def test_colour_wheel_stage1_needs_dev_copies_its_tables_and_changes_only_its_bytes(self):
        spec = m.load_patches()
        stack = ["focus-stacking", "video-unlimited", "usb-color-creator", "usb-partial-color", "sleep-15s",
                 "backlight-5s", "button-unlock-arrows", "bitrate-1080p-f75-n36", "usb-d0de-vbat",
                 "osd-battery-percent-lv", "usb-dev-peek", "usb-shutter-count", "usb-sensor-temp"]
        ids = stack + ["usb-colour-wheel-stage1"]
        data = ORIGINAL.read_bytes()
        with self.assertRaises(m.PatchError):
            m.apply(data, spec, ["usb-colour-wheel-stage1"])
        with self.assertRaises(m.PatchError):  # same PTP row d0b8
            m.apply(data, spec, ["usb-dev-peek", "usb-dev-dump", "usb-colour-wheel-stage1"], dev=True)
        out = m.apply(data, spec, ids, dev=True)
        self.assertEqual(m.sha256(out), spec["golden"]["+".join(ids)])
        _, a, _, _ = m.read_block(m.apply(data, spec, stack, dev=True))
        _, b, _, _ = m.read_block(out)
        changed = {i for i in range(len(a)) if a[i] != b[i]}
        self.assertTrue(changed and changed <= set(range(0x29100, 0x2abd4)) | set(range(0x615304, 0x61530c))
                        | set(range(0x102df80, 0x102dfa8)))
        base = 0x6daf1020
        for slot, buf in ((0x29110, 0x29400), (0x29144, 0x2a000)):  # own slots: own table pointer, stock tail
            self.assertEqual(struct.unpack_from("<I", b, slot)[0], base + buf)
            self.assertEqual(b[slot + 4:slot + 52], a[0x613e98:0x613e98 + 48])
            self.assertEqual(b[buf:buf + 3028], a[0x607b28:0x607b28 + 3028])
        self.assertEqual(struct.unpack_from("<III", b, 0x29100), (0, base + 0x29110, base + 0x29144))  # off by default
        self.assertEqual(struct.unpack_from("<II", b, 0x615304), (9, base + 0x29180))
        for e in [p for p in spec["patches"] if p["id"] == "usb-colour-wheel-stage1"][0]["edits"]:
            self.assertLess(len(e.get("new", "")), 400)  # no table bytes in the repository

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
