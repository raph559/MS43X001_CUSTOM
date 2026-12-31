"""Update a bin that an earlier version of this overlay built, with the settings its owner made in it.

Every hook's original bytes are in write_list.json and everything else the overlay adds sits in erased flash, so the
original MS43X001 program can be put back exactly. The builder checks that against the program identities it knows
before it goes on. The calibration needs no undoing: the overlay never changes it outside its own erased areas.
"""
import struct
from typing import NamedTuple

import map_switch

HEADER = 0x4B544
MARKER = 0x4B554
LC_BRAKE = (0x3FD0E, bytes.fromhex("9A171860"))
PROGRAM_SETTINGS = 0x4FF80  # the Fun groups of V10.4, before V10.5 moved them to the calibration


class Previous(NamedTuple):
    version: str        # as --version names it
    mode: str | None    # its map-switch controls, None for a single-slot build
    layout: int         # H4SW layout, 0 without a map switch
    lc_brake: bool      # the isolated 0.6.5 bench variant


def detect(image, versions):
    """The version that built this bin, or None when it has no overlay of a version the builder knows."""
    if image[HEADER:HEADER + 4] != b"LTOV":
        return None
    word, = struct.unpack_from("<H", image, HEADER + 4)
    switched = image[MARKER:MARKER + 4] == b"H4SW"
    names = [name for name, (header, *_) in versions.items() if header == word]
    if not names:
        return None
    # Firmware 0.4 and 0.5 share their header: 0.5 is the one with the map switch.
    version = names[-1] if switched or len(names) == 1 else names[0]
    mode, layout = None, 0
    if switched:
        layout = image[MARKER + 4]
        mode = {1: "pedal", 2: "live", 0x82: "live"}.get(image[MARKER + 5])
        if layout not in (1, 2) or mode is None or image[map_switch.STAMP:map_switch.STAMP + 8] != image[MARKER:MARKER + 8]:
            return None
    site, original = LC_BRAKE
    return Previous(version, mode, layout, version == "0.6.5" and bytes(image[site:site + 4]) != original)


def original(image, sites, erased):
    """A copy with the original bytes at the hook sites and the overlay's own areas erased again."""
    image = bytearray(image)
    for site, row in sites.items():
        data = bytes.fromhex(row["original"])
        image[site:site + len(data)] = data
    for start, stop in erased:
        image[start:stop] = b"\xff" * (stop - start)
    return image


def settings(image, previous):
    """The 40 bytes of Fun settings."""
    start = PROGRAM_SETTINGS if previous.version == "10.4" else map_switch.FUN[0]
    return bytes(image[start:start + map_switch.FUN[1]])


def copy_slots(image, old, previous, fw07):
    """Slots 2 and 3 and the switch settings of `old` into `image`, whose slots are copies of slot 1 so far."""
    if previous.layout == 2 and fw07:
        start, stop = map_switch.calibration(fw07=True)
        stamp = bytes(image[map_switch.STAMP:map_switch.STAMP + 8])
        image[start:stop] = old[start:stop]
        image[map_switch.STAMP:map_switch.STAMP + 8] = stamp
        return
    for offset in map_switch.SETTINGS:
        at = map_switch.CAL[0] + offset
        image[at:at + 2] = old[at:at + 2]
    # What layout 1 shared stays as slot 1 has it: its banks only hold what slot 1 had when the bin was built.
    for _, (_, two, three) in map_switch.constants():
        image[two], image[three] = old[two], old[three]
    for table, (_, two, three) in map_switch.layout():
        for at in (two, three):
            image[at:at + table.size] = old[at:at + table.size]
