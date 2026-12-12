"""Offline regression tests. No TV, ADB daemon or private files required."""
import struct
import tempfile
import unittest
import zipfile
from pathlib import Path
from subprocess import CompletedProcess
from unittest.mock import patch

import check_compat
import patch_boot
import tcl_common as common
import verify_magisk_boot as boot


class BootTools(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.file = Path(tmp.name) / "test.img"

    def test_root_entry_has_priority(self):
        with zipfile.ZipFile(self.file, "w") as archive:
            archive.writestr("backup/boot.img", b"backup")
            archive.writestr("boot.img", b"root")
        self.assertEqual(common.zip_find(self.file, "boot.img"), "boot.img")

    def test_ambiguous_subdirectories(self):
        with zipfile.ZipFile(self.file, "w") as archive:
            archive.writestr("first/boot.img", b"a")
            archive.writestr("second/boot.img", b"b")
        with self.assertRaises(SystemExit):
            common.zip_find(self.file, "boot.img")

    @staticmethod
    def image(ramdisk=b"abc", signature=0, version=4):
        data = bytearray(8192)
        data[:8] = b"ANDROID!"
        struct.pack_into("<II", data, 8, 4, len(ramdisk))
        struct.pack_into("<I", data, 40, version)
        struct.pack_into("<I", data, 1580, signature)
        return data + ramdisk

    def test_sections(self):
        for data in (self.image()[:64], self.image()[:4097], self.image()[:-1],
                     self.image(signature=8)):
            self.file.write_bytes(data)
            with self.assertRaises(SystemExit):
                boot.parse(self.file)

    def test_output_checks(self):
        stock = self.file.with_name("stock.img")
        stock.write_bytes(self.image())
        for data, expected in [(self.image(b"xyz"), 0), (self.image(), 1),
                               (self.image(b""), 1), (self.image(b"xyz", version=3), 1)]:
            self.file.write_bytes(data)
            with patch("sys.argv", ["verify", stock, self.file]), self.assertRaises(SystemExit) as result:
                boot.main()
            self.assertEqual(result.exception.code, expected)

    @patch.dict("os.environ", APKSIGNER_JAR="test.jar")
    @patch.object(common, "run")
    def test_signer_and_signature_required(self, run):
        digest = common.MAGISK_CERT_SHA256.replace(":", "").lower()
        line = f"Signer #1 certificate SHA-256 digest: {digest}\r\n".encode()
        self.file.write_bytes(b"test")
        for code, output in [(1, line), (0, b""), (0, line * 2), (0, line[:-6] + b"0000")]:
            run.return_value = CompletedProcess([], code, output, b"")
            with self.assertRaises(SystemExit):
                patch_boot.verify_magisk_apk(self.file)
        run.return_value = CompletedProcess([], 0, line, b"")
        patch_boot.verify_magisk_apk(self.file)

    def test_invalid_ota(self):
        for data in (bytes(30), bytes(24) + bytes.fromhex("0700ffff0800")):
            self.file.write_bytes(data)
            self.assertFalse(common.verify_ota_whole_file_signature(self.file)["ok"])

    def test_build_fields(self):
        fp = "TCL/G08_4K_GB/G08:14/UTT2/AU02:user/release-keys"
        props = {"ro.build.fingerprint": fp, "ro.software.version_id": "V643",
                 "ro.build.version.incremental": "AU02"}
        meta = {"post-build": fp, "post-software-version-id": "V643", "post-build-incremental": "AU02"}
        self.assertTrue(check_compat.compare(props, meta))
        for key in meta:
            self.assertFalse(check_compat.compare(props, {**meta, key: ""}))


if __name__ == "__main__":
    unittest.main()
