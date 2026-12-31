"""Updating a bin built by an earlier version. Set MS43_X001_BIN for the builds."""
import os
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import build_overlay as builder
import map_switch
import previous_build


class DetectionTests(unittest.TestCase):
    def image(self, word, marker=b""):
        image = bytearray(b"\xff" * 0x80000)
        image[0x4B544:0x4B54A] = b"LTOV" + struct.pack("<H", word)
        image[0x4B554:0x4B554 + len(marker)] = marker
        image[0x71470:0x71470 + len(marker)] = marker
        return image

    def test_each_header_names_its_version_and_controls(self):
        for word, marker, version, mode, layout in (
                (0x040A, b"", "10.4", None, 0), (0x050A, b"", "10.5", None, 0), (0x000B, b"", "11", None, 0),
                (0x010B, b"", "0.4", None, 0), (0x010B, b"H4SW\x01\x02\xb8\x9a", "0.5", "live", 1),
                (0x010B, b"H4SW\x01\x01\xb8\x9a", "0.5", "pedal", 1), (0x020B, b"", "0.6", None, 0),
                (0x030B, b"H4SW\x01\x82\xb8\x9a", "0.6.1", "live", 1), (0x050B, b"H4SW\x02\x01\xb8\x9a", "0.7", "pedal", 2)):
            found = previous_build.detect(self.image(word, marker), builder.VERSIONS)
            self.assertEqual((found.version, found.mode, found.layout), (version, mode, layout))

    def test_anything_else_is_not_an_earlier_build(self):
        self.assertIsNone(previous_build.detect(bytes(0x80000), builder.VERSIONS))
        self.assertIsNone(previous_build.detect(self.image(0x0309), builder.VERSIONS))
        self.assertIsNone(previous_build.detect(self.image(0x050B, b"H4SW\x03\x02\xb8\x9a"), builder.VERSIONS))
        self.assertIsNone(previous_build.detect(self.image(0x050B, b"H4SW\x02\x07\xb8\x9a"), builder.VERSIONS))
        # The program and the calibration must come from the same build.
        mixed = self.image(0x050B, b"H4SW\x02\x02\xb8\x9a")
        mixed[0x71474] = 1
        self.assertIsNone(previous_build.detect(mixed, builder.VERSIONS))


@unittest.skipUnless(os.getenv("MS43_X001_BIN"), "Set MS43_X001_BIN to an unpatched donor")
class UpdateTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.donor = Path(os.environ["MS43_X001_BIN"]).read_bytes()

    def build(self, image, *options):
        source, result = self.root / "in.bin", self.root / "out.bin"
        source.write_bytes(image)
        result.unlink(missing_ok=True)
        command = [sys.executable, "-I", builder.__file__, source, "--out", result, *options]
        if os.getenv("MS43_ASL_DIR"):
            command.extend(["--asl-dir", os.environ["MS43_ASL_DIR"]])
        run = subprocess.run(command, capture_output=True, text=True)
        self.assertEqual(source.read_bytes(), bytes(image))
        return run, result.read_bytes() if result.exists() else None

    def updated(self, old_options, switched):
        """Builds an old bin from a tuned donor, edits it as its owner would, updates it and returns both."""
        donor = bytearray(self.donor)
        donor[0x77315] ^= 5         # slot 1's ignition, and what the slots of layout 1 shared
        donor[0x7132D] = 33
        run, old = self.build(donor, *old_options)
        self.assertEqual(run.returncode, 0, run.stderr)
        old = bytearray(old)
        old[0x77320] ^= 9
        old[0x7132E] = 44
        old[0x7E4DC + 40] ^= 3
        old[0x75D47] = 190
        if switched:
            old[0x71480] ^= 1       # slot 2's ignition, slot 3's idle speed, launch rpm in both
            old[0x72199] ^= 2
            old[0x71413], old[0x71433] = 111, 122
            struct.pack_into("<H", old, 0x7146C, 150)
        return old, self.build(old, "--version", "0.7")

    def test_every_earlier_version_updates_with_its_settings(self):
        _, live = self.build(self.donor, "--version", "0.7")
        _, pedal = self.build(self.donor, "--version", "0.7", "--map-switch", "pedal")
        _, single = self.build(self.donor, "--version", "0.7", "--map-switch", "none")
        for options, switched, new in (
                (("--version", "10.4"), False, live), (("--version", "10.5"), False, live), (("--version", "11"), False, live),
                (("--version", "0.4"), False, live), (("--version", "0.5"), True, live),
                (("--version", "0.5", "--map-switch", "pedal"), True, pedal),
                (("--version", "0.6", "--map-switch", "none"), False, single), (("--version", "0.6.1"), True, live),
                (("--version", "0.6.5"), True, live),
                (("--version", "0.6.5", "--bench-select", "--bench-lc-brake"), True, live)):
            with self.subTest(options=options):
                old, (run, image) = self.updated(options, switched)
                self.assertEqual(run.returncode, 0, run.stderr)
                self.assertIn("updating firmware " + options[1], run.stdout)
                # The same program as a build from the original file, and slot 1 as the owner left it.
                self.assertEqual(image[0x10000:0x70000], new[0x10000:0x70000])
                self.assertEqual(image[0x4B554:0x4B55C], new[0x4B554:0x4B55C])
                self.assertTrue(builder.ms43_checksums.check(image))
                kept = set(range(0x70000, 0x80000)) - {*range(0x71350, 0x71378), *range(0x71400, 0x72930),
                                                       *range(0x72FFC, 0x73000), 0x73FE0, 0x73FE1}
                self.assertEqual([i for i in kept if image[i] != old[i]], [])
                if new is single:
                    self.assertEqual(image[0x71400:0x72930], b"\xff" * 0x1530)
                    continue
                for address, (_, two, three) in map_switch.constants(fw07=True):
                    if switched and address in dict(map_switch.constants()):
                        self.assertEqual((image[two], image[three]), (old[two], old[three]), hex(address))
                    else:
                        # Shared until now: both slots start from what slot 1 has today, not when the bin was built.
                        self.assertEqual((image[two], image[three]), (image[address],) * 2, hex(address))
                self.assertEqual((image[0x71411], image[0x71412]), (33, 44))
                first = dict((t.name, a) for t, a in map_switch.layout())
                for table, (one, two, three) in map_switch.layout(fw07=True):
                    for at in (two, three):
                        expected = old[at:at + table.size] if switched and table.name in first else image[one:one + table.size]
                        self.assertEqual(image[at:at + table.size], expected, table.name)
                if switched:
                    self.assertEqual(struct.unpack_from("<H", image, 0x7146C), (150,))
                self.assertEqual(struct.unpack_from("<HH", image, 0x71466), (150, 1))

    def test_fun_settings_move_with_the_bin(self):
        settings = bytes(range(1, 41))
        for version, at in (("10.4", 0x4FF80), ("10.5", 0x71350), ("0.6.5", 0x71350)):
            with self.subTest(version=version):
                _, old = self.build(self.donor, "--version", version)
                old = bytearray(old)
                old[at:at + 40] = settings
                run, image = self.build(old, "--version", "0.7")
                self.assertEqual(run.returncode, 0, run.stderr)
                for place in (0x71350, 0x728D0, 0x72900):
                    self.assertEqual(image[place:place + 40], settings)

    def test_building_07_again_changes_nothing_but_the_controls(self):
        _, first = self.build(self.donor, "--version", "0.7")
        tuned = bytearray(first)
        for at in (0x71467, 0x71468, 0x71480, 0x721A0, 0x728C4, 0x728D1, 0x728FC, 0x7292A):
            tuned[at] ^= 1
        run, again = self.build(tuned, "--version", "0.7")
        self.assertEqual(run.returncode, 0, run.stderr)
        builder.ms43_checksums.fix(tuned)
        self.assertEqual(again, bytes(tuned))
        run, pedal = self.build(tuned, "--version", "0.7", "--map-switch", "pedal")
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(pedal[0x71470:0x71478], b"H4SW\x02\x01\xb8\x9a")
        self.assertEqual(pedal[0x71480:0x72930], again[0x71480:0x72930])

    def test_refuses_to_go_back_drop_slots_or_trust_a_changed_program(self):
        _, new = self.build(self.donor, "--version", "0.7")
        run, image = self.build(new, "--version", "0.6.5")
        self.assertIn("would take it back", run.stderr)
        self.assertIsNone(image)
        run, image = self.build(new, "--version", "0.7", "--map-switch", "none")
        self.assertIn("would drop slots 2 and 3", run.stderr)
        self.assertIsNone(image)
        for at in (0x20000, 0x6FDAE - 2, 0x4FFE5):
            changed = bytearray(new)
            changed[at] ^= 1
            run, image = self.build(changed, "--version", "0.7")
            if at == 0x4FFE5:       # inside the overlay's own erased block: nothing of the original program
                self.assertEqual(run.returncode, 0, run.stderr)
            else:
                self.assertIn("not one this overlay is built for", run.stderr)
                self.assertIsNone(image)
