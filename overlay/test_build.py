"""Run with python -m unittest discover -s overlay. Set MS43_X001_BIN for real builds."""
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

import build_overlay as builder


class BuildTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.source = Path(folder.name) / "original.bin"
        self.output = Path(folder.name) / "result.bin"

    def run_build(self, version=None):
        command = [sys.executable, "-I", builder.__file__, self.source, "--out", self.output]
        if version:
            command.extend(["--version", version])
        if os.getenv("MS43_ASL_DIR"):
            command.extend(["--asl-dir", os.environ["MS43_ASL_DIR"]])
        return subprocess.run(command, capture_output=True, text=True)

    def test_bad_inputs_create_no_output(self):
        for size in (1, 0x80000):
            self.source.write_bytes(bytes(size))
            result = self.run_build("11")
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("build_overlay:", result.stderr)
            self.assertFalse(self.output.exists())

    @unittest.skipUnless(os.getenv("MS43_X001_BIN"), "Set MS43_X001_BIN to an unpatched donor")
    def test_settings_must_be_erased(self):
        source = bytearray(Path(os.environ["MS43_X001_BIN"]).read_bytes())
        for address in (0x71350, 0x71377):
            source[address] = 0
            self.source.write_bytes(source)
            for version in ("10.5", "11", "0.4", "0.5", "0.6"):
                result = self.run_build(version)
                self.assertIn("need erased bytes", result.stderr)
                self.assertFalse(self.output.exists())
            source[address] = 255

    @unittest.skipUnless(os.getenv("MS43_X001_BIN"), "Set MS43_X001_BIN to an unpatched donor")
    def test_crc_tables_region_must_be_erased(self):
        source = bytearray(Path(os.environ["MS43_X001_BIN"]).read_bytes())
        for address in (0x2DD70, 0x2E5EF):
            self.assertEqual(source[address], 255)
            source[address] = 0
            self.source.write_bytes(source)
            for version in ("0.4", "0.5", "0.6"):
                result = self.run_build(version)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("not one this overlay is built for", result.stderr)
                self.assertFalse(self.output.exists())
            source[address] = 255

    @unittest.skipUnless(os.getenv("MS43_X001_BIN"), "Set MS43_X001_BIN to an unpatched donor")
    def test_compatibility_and_calibration(self):
        original = Path(os.environ["MS43_X001_BIN"]).read_bytes()
        self.source.write_bytes(original)
        for version, identity in [
            ("10.4", "bb0c661eb8d7f87c628a7ae2fa35acf161b0893737b6a869c6644140ca077cdd"),
            ("10.5", "db4acca302b8ae9f9431c04ea0737a5090ed4aac0c3ae8d188f6af9c7fa3e4d6"),
            ("11", "f64375172bc4d215469c9fb9a25bac3a036cba7bdda7dcf754eea72c30697a02"),
            ("0.4", "74c8bf8694be7c6ae4552a1d483d7fd67fc001f03d88a39a86924ec9bad18597"),
            ("0.5", "fe9bbc52e8b612406ae4d3b17b8adc47ae25302232c7e098d7776b422620ad26"),
            (None, "a930cfe11f23ff2a9aa285ae47fec691197628ecd6be187a152efa311944e154"),
        ]:
            with self.subTest(version=version):
                result = self.run_build(version)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(self.source.read_bytes(), original)
                image = self.output.read_bytes()
                self.assertEqual(len(image), len(original))
                self.assertEqual(builder.identity(image), identity)
                self.assertEqual(image[:0x8000], original[:0x8000])
                self.assertEqual(image[0x4FFE6:0x50000], original[0x4FFE6:0x50000])
                allowed = {0x72FFC, 0x72FFD, 0x72FFE, 0x72FFF, 0x73FE0, 0x73FE1}
                if version != "10.4":
                    allowed.update(range(0x71350, 0x71378))
                    self.assertNotEqual(image[0x71350:0x71378], original[0x71350:0x71378])
                if version in ("0.5", None):
                    allowed.update(range(0x71400, 0x721A0))
                changed = {i for i in range(0x70000, len(image)) if image[i] != original[i]}
                self.assertFalse(changed - allowed)
                if version in ("11", "0.4", "0.5", None):
                    base = 0x40000 + struct.unpack_from("<H", image, 0x4B54C)[0]
                    for i in range(8):
                        self.assertEqual(struct.unpack_from("<4H", image, base + 8 * (143 + i)),
                                         (31, 0x2E20 + 512 * i, 512, 4))
                if version in ("0.4", "0.5", None):
                    self.assertNotEqual(image[0x2DD70:0x2E5F0], original[0x2DD70:0x2E5F0])
                    header = image[0x4B544:0x4B554]
                    expected_ver = 0x020B if version is None else 0x010B
                    expected_cnt = 198 if version is None else 183
                    expected_magic = 0xC0DD if version is None else 0xC0DC
                    self.assertEqual(struct.unpack_from("<H", header, 4)[0], expected_ver)
                    self.assertEqual(struct.unpack_from("<HH", header, 12), (expected_cnt, expected_magic))
                    base = 0x40000 + struct.unpack_from("<H", image, 0x4B54C)[0]
                    for i in range(8):
                        for t, slots in enumerate((2, 4, 6, 8)):
                            self.assertEqual(struct.unpack_from("<4H", image, base + 8 * (151 + 4 * i + t)),
                                             (31, 0x2E20 + 512 * i, slots * 32 + 16, 4))
                    if version is None:
                        self.assertEqual(struct.unpack_from("<4H", image, base + 8 * 183), (30, 0x1F74, 12, 4))
                        self.assertEqual(struct.unpack_from("<4H", image, base + 8 * 189), (31, 0x28D4, 288, 4))
                        self.assertEqual(struct.unpack_from("<4H", image, base + 8 * 197), (30, 0x0B23, 8, 0))
