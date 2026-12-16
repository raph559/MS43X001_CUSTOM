"""Test the layout without fixtures. Set MS43_X001_BIN for full builds."""
from pathlib import Path
import os
import struct
import subprocess
import sys
import tempfile
import unittest

import build_overlay as builder
import map_switch


class LayoutTests(unittest.TestCase):
    def test_banks_are_disjoint_and_confined_to_erased_space(self):
        image = bytearray(range(256)) * 2048
        start, stop = map_switch.CAL
        image[start:stop] = b"\xff" * (stop - start)
        source = bytes(image)
        map_switch.initialise(image, "pedal")
        self.assertEqual(image[:start], source[:start])
        self.assertEqual(image[stop:], source[stop:])
        self.assertEqual(image[0x71470:0x71478], b"H4SW\x01\x01\xb8\x9a")
        self.assertEqual(struct.unpack_from("<3H", image, 0x71408), (1000, 2000, 3000))

        next_address = 0x71480
        tables = list(map_switch.layout())
        self.assertEqual(len(tables), 18)
        for table, (one, two, three) in tables:
            self.assertEqual(one, table.address)
            for address in (two, three):
                self.assertEqual(address, next_address)
                self.assertEqual(image[address:address + table.size], source[one:one + table.size])
                next_address += table.size
        self.assertEqual(next_address, stop)

    def test_only_the_per_slot_constants_get_independent_addresses(self):
        image = bytearray(range(256)) * 2048
        map_switch.initialise(image, "pedal")
        constants = dict(map_switch.constants())
        self.assertEqual(len(constants), 24)
        self.assertEqual(constants[0x7132C], (0x7132C, 0x71410, 0x71430))
        self.assertEqual(constants[0x70BFF], (0x70BFF, 0x71429, 0x71449))
        self.assertNotIn(0x7132D, constants)
        self.assertNotIn(0x7133C, constants)
        for origin, (one, two, three) in constants.items():
            self.assertEqual(one, origin)
            self.assertEqual(image[two], image[one])
            self.assertEqual(image[three], image[one])

    def test_only_opt_in_builds_add_the_listed_hooks(self):
        for version, count in (("10.4", 216), ("10.5", 216), ("11", 219), ("0.4", 269)):
            self.assertEqual(len(builder.hook_sites(version)), count)
        ordinary = builder.hook_sites("0.4")
        combined = builder.hook_sites("0.4", map_switch=True)
        additions = combined.keys() - ordinary.keys()
        hooks = list(map_switch.hooks())
        self.assertEqual(len(additions), 21)
        self.assertCountEqual(additions, [site for site, _, _ in hooks])
        for site, name, size in hooks:
            self.assertEqual(combined[site]["name"], name)
            self.assertEqual(len(bytes.fromhex(combined[site]["original"])), size)
        # Shared maps keep their FW 0.4 post-pointer calls.
        for table in map_switch.TABLES:
            if table.row is not None:
                for site in table.sites:
                    self.assertNotIn(site, additions)
                    self.assertIn(site + 8, ordinary)


@unittest.skipUnless(os.getenv("MS43_X001_BIN"), "Set MS43_X001_BIN to an unpatched donor")
class SwitchBuildTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.source = self.root / "source.bin"
        self.dest = self.root / "overlay.bin"
        self.original = Path(os.environ["MS43_X001_BIN"]).read_bytes()
        self.source.write_bytes(self.original)

    def build(self, mode="pedal", version="0.4", *options):
        command = [sys.executable, "-I", builder.__file__, self.source, "--version", version,
                   "--out", self.dest, "--map-switch", mode, *options]
        if os.getenv("MS43_ASL_DIR"):
            command.extend(["--asl-dir", os.environ["MS43_ASL_DIR"]])
        return subprocess.run(command, capture_output=True, text=True)

    def test_build_preserves_donor_and_initialises_all_slots(self):
        identities = {
            "pedal": (1, "9fc20edc0a29479f458801522b51831b6e22810baaee1fda7d5224669d06b12d"),
            "live": (2, "fe9bbc52e8b612406ae4d3b17b8adc47ae25302232c7e098d7776b422620ad26"),
        }
        for mode, (code, identity) in identities.items():
            with self.subTest(mode=mode):
                result = self.build(mode)
                self.assertEqual(result.returncode, 0, result.stderr)
                image = self.dest.read_bytes()
                self.assertEqual(self.original, self.source.read_bytes())
                self.assertEqual(builder.identity(image), identity)
                for first, stop in ((0x70000, 0x71350), (0x71378, 0x71400), (0x721A0, 0x72FFC),
                                    (0x73000, 0x73FE0), (0x73FE2, 0x80000)):
                    self.assertEqual(image[first:stop], self.original[first:stop])
                self.assertEqual(0x80000, len(image))
                for start, stop in builder.NEVER:
                    self.assertEqual(image[start:stop], self.original[start:stop])
                self.assertTrue(builder.ms43_checksums.check(image))
                self.assertEqual(image[0x4B544:0x4B54C], b"LTOV\x0b\x01\x5c\xb5")
                self.assertEqual(image[0x4B550:0x4B554], struct.pack("<HH", 183, 0xC0DC))
                self.assertEqual(image[0x4B554:0x4B55C], b"H4SW" + bytes([1, code, 0xb8, 0x9a]))
                self.assertEqual(image[0x71470:0x71476], b"H4SW" + bytes([1, code]))
                for site in [0x55474, 0x55498, 0x2D730, 0x2D8DC, 0x445A6, 0x444DE, 0x301FE]:
                    self.assertEqual(image[site:site+2], b"\xda\x0a")
                for site in [0x2C648, 0x3D402, 0x43726, 0x43746]:
                    self.assertEqual(image[site:site+8], self.original[site:site+8])
                    self.assertEqual(image[site+8:site+10], b"\xda\x0c")
                for pos in (0x71480, 0x715C0):
                    self.assertEqual(image[pos:pos+320], self.original[0x77315:0x77455])
                for pos in (0x72194, 0x7219A):
                    self.assertEqual(image[pos:pos+6], self.original[0x77C9B:0x77CA1])
                for base in (0x71410, 0x71430):
                    self.assertEqual(image[base:base+24], self.original[0x7132C:0x71344])
                    self.assertEqual(image[base+24:base+32],
                                     bytes(self.original[i] for i in [0x70BFD, 0x70BFF, 0x71344,
                                           0x71346, 0x7132B, 0x7132A, 0x71343, 0x71345]))
                self.assertNotEqual(image[0x2E5F0:0x2FCE4], self.original[0x2E5F0:0x2FCE4])
                # FW04 has one existing ip_n_vim_tia__tia hook here.
                self.assertEqual(image[0x2FCE4:0x2FEF0], self.original[0x2FCE4:0x2FEF0])
                self.assertEqual(image[0x2FEF0:0x2FEF2], b"\xda\x0c")
                self.assertEqual(image[0x2FEF4:0x30000], self.original[0x2FEF4:0x30000])

    def test_requires_fw04_and_free_calibration(self):
        for version in ("10.4", "10.5", "11"):
            self.assertIn("requires --version 0.4", self.build("pedal", version).stderr)
            self.assertFalse(self.dest.exists())
        for address in (0x71400, 0x71410, 0x71470, 0x7219F):
            data = bytearray(self.original)
            data[address] = 0x42
            self.source.write_bytes(data)
            self.assertIn("need erased bytes", self.build().stderr)
            self.assertFalse(self.dest.exists())

    def test_bench_selector_is_opt_in_and_marked_separately(self):
        for version, mode in (("11", "live"), ("0.4", "pedal")):
            failed = self.build(mode, version, "--bench-select")
            self.assertNotEqual(failed.returncode, 0)
            self.assertFalse(self.dest.exists())
        result = self.build("live", "0.4", "--bench-select")
        self.assertEqual(result.returncode, 0, result.stderr)
        image = self.dest.read_bytes()
        self.assertEqual(builder.identity(image),
                         "6bde164901d507de419f6d75103533e35888c3534db2cf02a9594052d3e4daac")
        for address in (0x4B554, 0x71470):
            self.assertEqual(image[address:address+8], b"H4SW\x01\x82\xb8\x9a")
        self.assertTrue(builder.ms43_checksums.check(image))
