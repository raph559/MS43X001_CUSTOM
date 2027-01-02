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
import map_switch_xdf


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

    def test_layout_2_keeps_layout_1_and_adds_its_banks_behind_it(self):
        image = bytearray(range(256)) * 2048
        start, stop = map_switch.calibration(fw07=True)
        self.assertEqual((start, stop), (0x71400, 0x72930))
        image[start:stop] = b"\xff" * (stop - start)
        source = bytes(image)
        map_switch.initialise(image, "live", fw07=True)
        self.assertEqual(image[:start], source[:start])
        self.assertEqual(image[stop:], source[stop:])
        self.assertEqual(image[0x71470:0x71478], b"H4SW\x02\x02\xb8\x9a")
        self.assertEqual(struct.unpack_from("<HH", image, 0x71466), (150, 1))

        layout_1, layout_2 = list(map_switch.layout()), list(map_switch.layout(fw07=True))
        self.assertEqual([(t.name, a) for t, a in layout_2[:18]], [(t.name, a) for t, a in layout_1])
        self.assertEqual([(t.name, a) for t, a in layout_2[18:]], [
            ("tps_sp_pvs", (0x7E4DC, 0x721A0, 0x722C0)), ("tps_sp_pvs_add", (0x7E5FC, 0x723E0, 0x72400)),
            ("tqi_pvs", (0x7E8D4, 0x72420, 0x72540)), ("pvs_tqi", (0x7BA6E, 0x72660, 0x72780)),
            ("n_max_at", (0x75D2C, 0x728A0, 0x728A6)), ("n_max_max_at", (0x75D3B, 0x728AC, 0x728B2)),
            ("n_max_max_mt", (0x75D41, 0x728B8, 0x728BE)), ("n_max_mt", (0x75D47, 0x728C4, 0x728CA))])
        for table, (one, two, three) in layout_2:
            # The 16-bit tables are read as words.
            self.assertFalse(two % 2 or three % 2)
            for address in (two, three):
                self.assertEqual(image[address:address + table.size], source[one:one + table.size])

        old, new = dict(map_switch.constants()), dict(map_switch.constants(fw07=True))
        self.assertEqual({a: new[a] for a in old}, old)
        self.assertEqual(sorted(new.keys() - old.keys()), sorted([
            0x7132D, 0x7132E, 0x7133C, 0x7133D, 0x7133E, 0x71341, 0x71342,
            *range(0x71350, 0x71378), 0x7131E, 0x70A10, 0x70A11, 0x70A12, 0x70A13]))
        self.assertEqual(new[0x7132D], (0x7132D, 0x71411, 0x71431))
        self.assertEqual(new[0x71350], (0x71350, 0x728D0, 0x72900))
        self.assertEqual(new[0x70A10], (0x70A10, 0x728F8, 0x72928))
        self.assertEqual(new[0x7131E], (0x7131E, 0x728FC, 0x7292C))
        for one, two, three in new.values():
            self.assertEqual((image[two], image[three]), (source[one], source[one]))
        # No two items share a byte.
        places = [p + i for t, a in layout_2 for p in a[1:] for i in range(t.size)] + [p for a in new.values() for p in a[1:]]
        self.assertEqual(len(places), len(set(places)))

    def test_firmware_05_adds_the_listed_hooks_while_earlier_versions_stay_unchanged(self):
        for version, count in (("10.4", 216), ("10.5", 216), ("11", 219), ("0.4", 269), ("0.5", 290), ("0.6", 303),
                               ("0.6.1", 307), ("0.6.5", 310)):
            self.assertEqual(len(builder.hook_sites(version)), count)
        self.assertEqual(len(builder.hook_sites("0.6", map_switch=False)), 284)
        self.assertEqual(len(builder.hook_sites("0.6.1", map_switch=False)), 288)
        single = builder.hook_sites("0.6.5", map_switch=False)
        combined = builder.hook_sites("0.6.5")
        self.assertEqual(len(single), 292)
        self.assertEqual(single[0x550E8]["original"], "F6F4F486")
        self.assertNotIn(0x550E8, builder.hook_sites("0.6.1"))
        self.assertEqual(len(combined.keys() - single.keys()), 18)
        self.assertNotIn(0x44356, combined)
        self.assertIn(0x4435E, single)
        self.assertIn(0x4435E, combined)
        ordinary = builder.hook_sites("0.4")
        combined = builder.hook_sites("0.5")
        self.assertEqual(combined.keys(), builder.hook_sites("0.4", map_switch=True).keys())
        additions = combined.keys() - ordinary.keys()
        hooks = list(map_switch.hooks())
        self.assertEqual(len(additions), 21)
        self.assertCountEqual(additions, [site for site, _, _ in hooks])
        for site, name, size in hooks:
            self.assertEqual(combined[site]["name"], name)
            self.assertEqual(len(bytes.fromhex(combined[site]["original"])), size)
        # Shared maps keep their post-pointer calls (0.5: 8 maps; 0.6: 10 maps including dri_n_sp_is and dri_acin_n_sp_is).
        for table in map_switch.TABLES:
            if table.row is not None:
                for site in table.sites:
                    self.assertNotIn(site, additions)
                    self.assertIn(site + 8, ordinary)
        fw06_hooks = list(map_switch.hooks(fw06=True))
        for version in ("0.6", "0.6.1"):
            fw06_single = builder.hook_sites(version, map_switch=False)
            fw06_combined = builder.hook_sites(version, map_switch=True)
            fw06_additions = fw06_combined.keys() - fw06_single.keys()
            self.assertEqual(len(fw06_additions), 19)
            self.assertCountEqual(fw06_additions, [site for site, _, _ in fw06_hooks])
            for table in map_switch.tables(fw06=True):
                if table.row is not None:
                    for site in table.sites:
                        self.assertNotIn(site, fw06_additions)
                        self.assertIn(site + 8, fw06_single)
        # 0.7 only adds sites to 0.6.5, and its generated ones are exactly those the switch lists.
        for switched in (False, True):
            before, after = (builder.hook_sites(v, map_switch=switched) for v in ("0.6.5", "0.7"))
            self.assertEqual(before, {site: row for site, row in after.items() if site in before})
        single, combined = (builder.hook_sites("0.7", map_switch=m) for m in (False, True))
        generated = list(map_switch.hooks(fw07=True))
        self.assertCountEqual(combined.keys() - single.keys(), [site for site, _, _ in generated])
        for site, name, size in generated:
            self.assertEqual((combined[site]["name"], len(bytes.fromhex(combined[site]["original"]))), (name, size))
        # 0.6.1 only adds sites: everything 0.6 replaces stays as it was.
        for switched in (False, True):
            before, after = (builder.hook_sites(v, map_switch=switched) for v in ("0.6", "0.6.1"))
            self.assertEqual(before, {site: row for site, row in after.items() if site in before})
            self.assertEqual(after.keys() - before.keys(), {0x33AD8, 0x33AE8, 0x33B04, 0x33B14})


class DefinitionTests(unittest.TestCase):
    def test_refuses_overlap_from_flags_axes_and_constants(self):
        header = ('<XDFFORMAT><XDFHEADER><deftitle>MS43X001</deftitle>'
                  '<BASEOFFSET offset="0x70000"/><REGION size="0x80000"/></XDFHEADER>')
        # Include a word starting just before the reserved range.
        for item in ('<XDFFLAG><EMBEDDEDDATA mmedaddress="0x1400"/></XDFFLAG>',
                     '<XDFTABLE><XDFAXIS id="x"><EMBEDDEDDATA mmedaddress="0x219F"/></XDFAXIS></XDFTABLE>',
                     '<XDFCONSTANT><EMBEDDEDDATA mmedaddress="0x13FF" mmedelementsizebits="16"/></XDFCONSTANT>'):
            with self.subTest(item=item), tempfile.TemporaryDirectory() as work:
                source = Path(work) / "base.xdf"
                source.write_text(header + item + "</XDFFORMAT>")
                with self.assertRaisesRegex(ValueError, "already defines storage"):
                    map_switch_xdf.create(source, "pedal")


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

    def build(self, mode=None, version="0.5", *options):
        command = [sys.executable, "-I", builder.__file__, self.source, "--out", self.dest]
        if version is not None:
            command.extend(["--version", version])
        if mode is not None:
            command.extend(["--map-switch", mode])
        command.extend(options)
        if os.getenv("MS43_ASL_DIR"):
            command.extend(["--asl-dir", os.environ["MS43_ASL_DIR"]])
        return subprocess.run(command, capture_output=True, text=True)

    def test_build_preserves_donor_and_initialises_all_slots(self):
        identities = {
            "pedal": (1, "9fc20edc0a29479f458801522b51831b6e22810baaee1fda7d5224669d06b12d"),
            "live": (2, "fe9bbc52e8b612406ae4d3b17b8adc47ae25302232c7e098d7776b422620ad26"),
        }
        # Default invocation (no --version, no --map-switch) produces firmware 0.7 live.
        for version, minor, entries, magic, identity in (
                (None, 5, 203, 0xC0E0, "ca59a0a987e9a71a6b625435107d2f76b51250ecfbebd5571ed433d3a4c8d20b"),
                ("0.6.5", 4, 203, 0xC0DF, "f5906582fba9deb62334576c18d4efecedd0f5e76f929be9539f0632cb76b4e9"),
                ("0.6.1", 3, 202, 0xC0DE, "776aa1ee3e2fd2b5bc2ef63fc8ab469ac128c4a218427262003780005d3a5f99"),
                ("0.6", 2, 198, 0xC0DD, "a930cfe11f23ff2a9aa285ae47fec691197628ecd6be187a152efa311944e154")):
            with self.subTest(version=version):
                default_result = self.build(None, version)
                self.assertEqual(default_result.returncode, 0, default_result.stderr)
                default_image = self.dest.read_bytes()
                self.assertEqual(builder.identity(default_image), identity)
                self.assertEqual(default_image[0x4B544:0x4B54C], b"LTOV\x0b" + bytes([minor]) + b"\x5c\xb5")
                self.assertEqual(default_image[0x4B550:0x4B554], struct.pack("<HH", entries, magic))
                for site in [0x2C648, 0x3D402, 0x43726, 0x43736, 0x43746, 0x43756]:
                    self.assertEqual(default_image[site:site+8], self.original[site:site+8])
                    self.assertEqual(default_image[site+8:site+10], b"\xda\x0c")

        for mode, (code, identity) in identities.items():
            with self.subTest(mode=mode):
                result = self.build(mode, "0.5")
                self.assertEqual(result.returncode, 0, result.stderr)
                image = self.dest.read_bytes()
                self.assertEqual(self.original, self.source.read_bytes())
                self.assertEqual(builder.identity(image), identity)
                # Compatibility alias --version 0.4 --map-switch produces the exact same bytes.
                alias_result = self.build(mode, "0.4")
                self.assertEqual(alias_result.returncode, 0, alias_result.stderr)
                self.assertEqual(self.dest.read_bytes(), image)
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

    def test_requires_fw05_or_fw04_and_free_calibration(self):
        for version in ("10.4", "10.5", "11"):
            self.assertIn("requires firmware 0.4 or later", self.build("pedal", version).stderr)
            self.assertFalse(self.dest.exists())
        for address in (0x71400, 0x71410, 0x71470, 0x7219F):
            data = bytearray(self.original)
            data[address] = 0x42
            self.source.write_bytes(data)
            self.assertIn("need erased bytes", self.build("pedal", "0.5").stderr)
            self.assertFalse(self.dest.exists())

    def test_bench_selector_is_separate_and_marked_distinctly(self):
        for version, mode in (("11", "live"), ("0.5", "pedal"), ("0.4", "pedal")):
            failed = self.build(mode, version, "--bench-select")
            self.assertNotEqual(failed.returncode, 0)
            self.assertFalse(self.dest.exists())
        result = self.build(None, "0.5", "--bench-select")
        self.assertEqual(result.returncode, 0, result.stderr)
        image = self.dest.read_bytes()
        self.assertEqual(builder.identity(image),
                         "6bde164901d507de419f6d75103533e35888c3534db2cf02a9594052d3e4daac")
        for address in (0x4B554, 0x71470):
            self.assertEqual(image[address:address+8], b"H4SW\x01\x82\xb8\x9a")
        self.assertTrue(builder.ms43_checksums.check(image))

    def test_lc_brake_is_only_available_on_the_explicit_065_bench_build(self):
        for version, args in (("0.6.5", []), ("0.6.1", ["--bench-select"])):
            result = self.build(None, version, *args, "--bench-lc-brake")
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("--bench-lc-brake requires", result.stderr)
        result = self.build(None, "0.6.5", "--bench-select", "--bench-lc-brake")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(builder.identity(self.dest.read_bytes()), "9bdc6fb73a31103138d8b6261e582fdccdd8a339c4bbd6628d3b8d25331863c1")

    def test_firmware_06_family_builds_every_switch_mode(self):
        for version, minor, bench, pedal, single in (
                ("0.6", 2, "d7c24b5c198019806f16b0476fc6cb965b5a183edd87476863fffa85c59a2741",
                 "0a391a45d51f28329c42e3e47bc17966923c3313ba965c464e917e9ceaf24675",
                 "806af58bf0d988cbe8aeba834496172644764ed903f5fcafda76f68d0e839194"),
                ("0.6.5", 4, "439a14fd2964da53d54e89aab9f44513a234627c5b19c572a0881382b23c5cab",
                 "fb05528e779bebe5cc884a8e1acb8fe62d31232063c65f936292c017d778d96b",
                 "cdbb134758ba337f3f4af3ea2af067dc0fccd84d2809c973fd25b2e5aaef13a4"),
                ("0.6.1", 3, "8836da0490930e328375d600a22e7b1c8ff9e5b2014ca6ec50237fc8e5d98e31",
                 "0a540a4646bb61224fe24e22c66c78f270522c867696b0a51e690d5852234979",
                 "a4f89ae78bf7dfcf94bb6a77575b729a1c0ade35d64fc460c556edd8af85d345")):
            for mode, options, code, identity in ((None, ("--bench-select",), 0x82, bench), ("pedal", (), 1, pedal),
                                                  ("none", (), None, single)):
                with self.subTest(version=version, mode=mode, options=options):
                    result = self.build(mode, version, *options)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    image = self.dest.read_bytes()
                    self.assertEqual(builder.identity(image), identity)
                    start = 0x54 if code is None else 0x5C
                    self.assertEqual(image[0x4B544:0x4B54C], b"LTOV\x0b" + bytes([minor, start, 0xB5]))
                    if code is not None:
                        for address in (0x4B554, 0x71470):
                            self.assertEqual(image[address:address+8], b"H4SW\x01" + bytes([code]) + b"\xb8\x9a")
                    self.assertTrue(builder.ms43_checksums.check(image))

    def test_firmware_07_builds_every_switch_mode(self):
        for mode, code, identity in (
                ("live", 2, "ca59a0a987e9a71a6b625435107d2f76b51250ecfbebd5571ed433d3a4c8d20b"),
                ("pedal", 1, "c47c4c440f6c8c7e8f1657b48e916658d3e69acfecaf119ac92136eaab28cd51"),
                ("none", None, "ca3db3e813c53d3ec335ca59f41edbd3c40157f8847a9a1430d917c126b0d960")):
            with self.subTest(mode=mode):
                result = self.build(mode, "0.7")
                self.assertEqual(result.returncode, 0, result.stderr)
                image = self.dest.read_bytes()
                self.assertEqual(builder.identity(image), identity)
                self.assertEqual(image[0x4B544:0x4B54C], b"LTOV\x0b\x05" + (b"\x54" if code is None else b"\x5c") + b"\xb5")
                self.assertEqual(image[0x4B550:0x4B554], struct.pack("<HH", 203, 0xC0E0))
                self.assertTrue(builder.ms43_checksums.check(image))
                switch = [range(0x71400, 0x72930)] if code else []
                own = [range(0x71350, 0x71378), range(0x72FFC, 0x73000), range(0x73FE0, 0x73FE2), *switch]
                self.assertEqual([hex(i) for i in range(0x70000, 0x80000)
                                  if image[i] != self.original[i] and not any(i in r for r in own)], [])
                if code is None:
                    self.assertEqual(image[0x2E5F0:0x2FCE4], self.original[0x2E5F0:0x2FCE4])
                    self.assertEqual(image[0x71400:0x72930], self.original[0x71400:0x72930])
                    continue
                for address in (0x4B554, 0x71470):
                    self.assertEqual(image[address:address+8], b"H4SW\x02" + bytes([code]) + b"\xb8\x9a")
                for _, (one, two, three) in map_switch.constants(fw07=True):
                    self.assertEqual((image[two], image[three]), (image[one],) * 2)
                for table, (one, two, three) in map_switch.layout(fw07=True):
                    for at in (two, three):
                        self.assertEqual(image[at:at+table.size], self.original[one:one+table.size], table.name)
        refused = self.build(None, "0.7", "--bench-select")
        self.assertIn("changes slot from MS43 Tuner", refused.stderr)

    @unittest.skipUnless(os.getenv("MS43_X001_XDF"), "Set MS43_X001_XDF to the MS4X 512K definition")
    def test_xdf_clones_are_addressed_and_keep_original_axes(self):
        import xml.etree.ElementTree as ET
        source = self.root / "base.xdf"
        original = Path(os.environ["MS43_X001_XDF"]).read_bytes()
        source.write_bytes(original)
        result = self.build(None, "0.5", "--xdf", str(source))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(source.read_bytes(), original)
        doc = ET.parse(self.dest.with_suffix(".xdf"))
        locations = {}
        for node in doc.getroot():
            data = node.find("EMBEDDEDDATA") if node.tag == "XDFCONSTANT" else node.find("XDFAXIS[@id='z']/EMBEDDEDDATA")
            if data is not None and "mmedaddress" in data.attrib:
                locations.setdefault(int(data.attrib["mmedaddress"], 0) + 0x70000, []).append(node)

        ids = set()
        original_ids = {int(n.get("uniqueid"), 0) for n in ET.parse(source).getroot() if n.get("uniqueid")}
        for _, (first, second, third) in [*map_switch.constants(), *map_switch.layout()]:
            source, = locations[first]
            for slot, pos in ((2, second), (3, third)):
                copy, = locations[pos]
                self.assertEqual(copy.findtext("title"), f"Slot {slot} - " + source.findtext("title"))
                self.assertNotIn(int(copy.attrib["uniqueid"], 0), original_ids)
                self.assertNotIn(copy.attrib["uniqueid"], ids)
                ids.add(copy.attrib["uniqueid"])
                for axis in ("x", "y"):
                    path = "XDFAXIS[@id='%s']" % axis
                    if source.find(path) is not None:
                        self.assertEqual(ET.tostring(copy.find(path)), ET.tostring(source.find(path)))
                self.assertEqual([n.get("equation") for n in source.iter("MATH")],
                                 [n.get("equation") for n in copy.iter("MATH")])
        self.assertEqual(len(ids), 84)
        self.assertIn(0x7146C, locations)
        lift, = locations[0x7146A]
        self.assertEqual(lift.find("MATH").get("equation"), "0.46875*X")
        self.assertEqual(lift.findtext("units"), "%")
        self.assertNotIn(0x71400, locations)

    @unittest.skipUnless(os.getenv("MS43_X001_XDF"), "Set MS43_X001_XDF to the MS4X 512K definition")
    def test_xdf_of_layout_2_defines_every_new_item_and_control(self):
        import xml.etree.ElementTree as ET
        for mode, controls in (("live", {0x7140E, 0x7146A, 0x7146C, 0x7146E}),
                               ("pedal", {0x71400, 0x71402, 0x71404, 0x71406, 0x7146A})):
            root = ET.fromstring(map_switch_xdf.create(os.environ["MS43_X001_XDF"], mode, fw07=True))
            self.assertTrue(root.find("XDFHEADER").findtext("deftitle").endswith(f"Custom 0.7 {mode} switch (H4SW 2)"))
            places = {}
            for node in root:
                data = node.find("EMBEDDEDDATA") if node.tag == "XDFCONSTANT" else node.find("XDFAXIS[@id='z']/EMBEDDEDDATA")
                if data is not None and "mmedaddress" in data.attrib:
                    places.setdefault(int(data.get("mmedaddress"), 0) + 0x70000, []).append(node)
            items = [(a, t.size) for t, a in map_switch.layout(fw07=True)]
            items += [(a, 1) for address, a in map_switch.constants(fw07=True) if not 0x71350 <= address < 0x71378]
            self.assertEqual(len(items), 26 + 36)
            for (one, two, three), size in items:
                for slot, at in ((2, two), (3, three)):
                    node, = places[at]
                    self.assertEqual(node.findtext("title"), f"Slot {slot} - " + places[one][0].findtext("title"))
                    data = node.find("EMBEDDEDDATA") if node.tag == "XDFCONSTANT" else node.find("XDFAXIS[@id='z']/EMBEDDEDDATA")
                    cells = int(data.get("mmedrowcount", "1")) * int(data.get("mmedcolcount", "1"))
                    self.assertEqual(cells * int(data.get("mmedelementsizebits")) // 8, size)
            shown = {at for at in places if 0x71400 <= at < 0x71410 or 0x71450 <= at < 0x71470}
            self.assertEqual(shown, controls | {0x71408, 0x7140A, 0x7140C, 0x71466, 0x71468})
            keep, = places[0x71468]
            self.assertEqual((keep.findtext("title"), keep.findtext("rangelow")), ("HRT - Keep the slot after key-off (1 = yes)", "0"))
            base = [n.get("uniqueid") for n in ET.parse(os.environ["MS43_X001_XDF"]).getroot() if n.get("uniqueid")]
            added = [n.get("uniqueid") for n in root if n.get("uniqueid")][len(base):]
            self.assertEqual(len(added), 2 * len(items) + len(shown))
            self.assertEqual(len({int(i, 0) for i in added} - {int(i, 0) for i in base}), len(added))

    def test_bad_definition_or_alias_never_writes_the_bin(self):
        base = self.root / "bad.xdf"
        base.write_text('<XDFFORMAT version="1.80"><XDFHEADER /></XDFFORMAT>')
        for options in (("--xdf", str(base)), ("--xdf", str(base), "--xdf-out", str(base)),
                        ("--xdf", str(base), "--xdf-out", str(self.source))):
            failed = self.build(None, "0.5", *options)
            error = "separate files" if "--xdf-out" in options else "use the MS4X"
            self.assertIn(error, failed.stderr)
            self.assertFalse(self.dest.exists())
            self.assertEqual(self.original, self.source.read_bytes())
