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

# EML shift light, one (on/off, rpm) word pair per slot, in the unused gap after the slot 3 bank.
SHIFT_LIGHT = (0x71450, 0x71454, 0x71458)
SHIFT_DEFAULTS = (0, 6000)  # off, rpm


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

# Firmware 0.6 adds live overlay rows for two idle curves that 0.5 hooked before the call.
FW06_ROWS = {"dri_n_sp_is": 183, "dri_acin_n_sp_is": 185}


def tables(fw06=False):
    if not fw06:
        return TABLES
    return tuple(t._replace(row=FW06_ROWS[t.name]) if t.name in FW06_ROWS else t for t in TABLES)

# Original one-byte calibration read, instruction and original call site.
DIRECT = (
    (0x70BFD, "MOVB RL3", 0x301FE),
    (0x70BFD, "MOVB RL5", 0x58CEA),
    (0x71344, "MOVBZ R13", 0x444E2),
    (0x71346, "MOVBZ R13", 0x444D0),
    (0x7132B, "MOVBZ R13", 0x445F6),
    (0x7132A, "MOVBZ R12", 0x445F2),
    (0x71343, "MOVBZ R12", 0x444DE),
    (0x71345, "MOVBZ R12", 0x444CC),
)


def layout(fw06=False):
    """Interleaved pairs of full, unscaled HRT tables. Slot 1 is the donor."""
    position = 0x71480
    for table in tables(fw06):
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
    for address in SHIFT_LIGHT:
        struct.pack_into("<2H", image, address, *SHIFT_DEFAULTS)
    image[STAMP:STAMP + 8] = marker(mode)
    for address in BANKS:
        image[address:address + 24] = image[GROUPS:GROUPS + 24]
        image[address + 24:address + 32] = bytes(image[pos] for pos in EXTRA)
    for table, (origin, two, three) in layout():
        for position in (two, three):
            image[position:position + table.size] = image[origin:origin + table.size]


def hooks(fw06=False):
    """Only add a pointer hook where the live overlay does not own the reader."""
    yield 0x55474, "hrt_tick", 4
    yield 0x55498, "hrt_tacho", 4
    yield 0x55834, "hrt_eml", 4
    for table in tables(fw06):
        if table.row is None:
            for site in table.sites:
                yield site, "hrt_" + table.name, 8
    for _, _, site in DIRECT:
        yield site, f"hrt_read_{site:X}", 4


def _select(name, addresses, register, load):
    """Emit a small three-way reader. Invalid slot words always select stock."""
    yield name + ":"
    yield "        PUSH    0FF10h"
    yield "        EXTP    #10h, #1"
    yield f"        MOV     {register}, HRT_SLOT"
    for index in (1, 2):
        yield f"        CMP     {register}, #0A50{index}h"
        yield f"        JMPR    Z, {name}_{index + 1}"
    for i, address in enumerate(addresses):
        if i:
            yield f"{name}_{i + 1}:"
        yield "        POP     0FF10h"
        yield from load(address)
        yield "        RETS"


def _pointer(address):
    page, off = divmod(address, 0x4000)
    yield f"        MOV     R12, #0{off:04X}h"
    yield f"        MOV     R13, #0{page:02X}h"


def _read_byte(instruction, address):
    # For MOVB preserve the unused high byte of the destination register.
    if instruction.startswith("MOVB "):
        yield "        MOV     R12, [R0+]"
    yield f"        {instruction}, 0{address & 0x3FFF:04X}h"


def readers(fw06=False):
    """One definition for ROM pointers, firmware stubs, DS2 load and watch."""
    active_tables = tables(fw06)
    yield "hrt_by_index:"
    for table in active_tables:
        if table.row is not None:
            yield f"        CMP     R2, #{table.row}"
            yield f"        JMPA    Z, hrt_{table.name}"
    yield "        RETS"
    for table, addresses in layout(fw06):
        name = "hrt_" + table.name
        if table.row in (127, 129, 183, 185):
            # The word stubs can also arrive with a RAM or non-catalogue pointer.
            yield f"hrt_word{table.row}:"
            yield f"        CMP     R12, #0{table.address & 0x3FFF:04X}h"
            yield f"        JMPR    NZ, {name}_other"
            yield f"        CMP     R13, #0{table.address >> 14:02X}h"
            yield f"        JMPR    Z, {name}"
            yield f"{name}_other:"
            yield "        RETS"
        yield from _select(name, addresses, "R12", _pointer)

    slots = dict(constants())
    for address, instruction, site in (*DIRECT, (0x70BFF, "MOVB RL4", 0), (0x70BFF, "MOVBZ R13", 1)):
        name = f"hrt_read_{site:X}"
        register = instruction.split()[1]
        if instruction.startswith("MOVB "):
            register = "R12"
            yield name + ":"
            yield "        MOV     [-R0], R12"
            name += "_select"
        yield from _select(name, slots[address], register, lambda pos: _read_byte(instruction, pos))
    yield '        IF      $ > 0AFCE4h'
    yield '        ERROR   "HRT integration exceeds blank program space"'
    yield '        ENDIF'
    for address, name, size in hooks(fw06):
        yield f"        ORG     0{address + 0x80000:05X}h"
        yield f"        CALLS   0Ah, {name} & 0FFFFh"
        if size == 8:
            yield "        NOP"
            yield "        NOP"
