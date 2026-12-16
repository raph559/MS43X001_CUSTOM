"""Layout tests need no donor, assembler or XDF."""
import struct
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
