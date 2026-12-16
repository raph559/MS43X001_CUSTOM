"""FW04 integration of HRT Performance Map Switch R1.2 for MS43X001.

Map addresses, hook sites, controls and thresholds adapted from HRT Performance
(c) 2026, MIT, see LICENSE-HRT.txt. The bank format and assembly are specific
to this integration. All Python addresses here are 512 KiB file offsets.
"""
import struct
from typing import NamedTuple


CODE = (0x2E5F0, 0x2FCE4)  # half-open. Begins immediately after FW04 CRC tables
CAL = (0x71400, 0x721A0)
MODES = {"pedal": 1, "live": 2, "bench": 0x82}
STAMP = 0x71470
GROUPS = 0x7132C
EXTRA = (0x70BFD, 0x70BFF, 0x71344, 0x71346, 0x7132B, 0x7132A, 0x71343, 0x71345)
BANKS = (0x71410, 0x71430)
# Slots 2 and 3 use the same byte positions as FW04 groups for LC, NLS, RAL.
# Bytes not switched by HRT stay global, including the protected RAL neighbour.
SHARED = (1, 2, 16, 17, 18, 21, 22, 23)
SETTINGS = {
    # offset from CAL, word value, heading. One timer tick is 10 ms.
    0x00: (500, "Brake hold (ticks)"), 0x02: (3000, "Pedal menu timeout (ticks)"),
    0x04: (60, "Pedal pressed (%)"), 0x06: (16, "Pedal released (%)"),
    0x08: (1000, "Display slot 1 (rpm)"), 0x0A: (2000, "Display slot 2 (rpm)"),
    0x0C: (3000, "Display slot 3 (rpm)"), 0x0E: (100, "Confirm + hold (ticks)"),
    0x6A: (50, "Switch below pedal (%)"), 0x6C: (200, "Open + hold (ticks)"),
    0x6E: (500, "Steering menu timeout (ticks)"),
}


class Table(NamedTuple):
    name: str
    address: int
    size: int
    sites: tuple[int, ...]
    row: int | None  # canonical LTOV row, None for HRT-only maps


TABLES = (
    Table("iga_ron98", 0x77315, 320, (0x2C648,), 0),
    Table("iga_e85", 0x77494, 320, (0x2C67C,), 44),
    Table("af_target", 0x7D69C, 192, (0x3D402,), 2),
    Table("af_e85", 0x7D75C, 192, (0x3D412,), 109),
    Table("cam_ex", 0x76278, 36, (0x339F8,), 14),
    Table("cam_in", 0x7636C, 36, (0x339CC,), 15),
    Table("iga_min_puc", 0x76FC9, 4, (0x2D730, 0x2D8DC), None),
    Table("ti_fac", 0x7D984, 16, (0x4AB78,), None),
    Table("bc_mreq98", 0x7DAFC, 144, (0x445A6,), None),
    Table("bc_mreqE85", 0x7DB98, 144, (0x44598,), None),
    Table("bc_pilot", 0x7D9AC, 192, (0x443C2,), None),
    Table("bc_fixpwm", 0x7D994, 24, (0x44356,), None),
    Table("n_sp_is", 0x7B674, 12, (0x43726,), 127),
    Table("dri_n_sp_is", 0x79F74, 12, (0x43736,), None),
    Table("acin_n_sp_is", 0x7955E, 12, (0x43746,), 129),
    Table("dri_acin_n_sp_is", 0x79F10, 12, (0x43756,), None),
    Table("n_min_puc", 0x77CA7, 6, (0x437E6,), None),
    Table("n_min_accin_puc", 0x77C9B, 6, (0x43806,), None),
)

def layout():
    """Interleaved pairs of full, unscaled HRT tables. Slot 1 is the donor."""
    position = 0x71480
    for table in TABLES:
        yield table, (table.address, position, position + table.size)
        position += 2 * table.size
    if position != CAL[1]:
        raise ValueError("unexpected end of profile tables")


def constants():
    for index, address in enumerate((*range(GROUPS, GROUPS + 24), *EXTRA)):
        if index not in SHARED:
            yield address, (address, BANKS[0] + index, BANKS[1] + index)


def marker(mode):
    return b"H4SW" + bytes([1, MODES[mode], 0xB8, 0x9A])


def initialise(image, mode):
    for offset, (value, _) in SETTINGS.items():
        struct.pack_into("<H", image, CAL[0] + offset, value)
    image[STAMP:STAMP + 8] = marker(mode)
    for address in BANKS:
        image[address:address + 24] = image[GROUPS:GROUPS + 24]
        image[address + 24:address + 32] = bytes(image[pos] for pos in EXTRA)
    for table, (origin, two, three) in layout():
        for position in (two, three):
            image[position:position + table.size] = image[origin:origin + table.size]
