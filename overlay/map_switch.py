"""FW04 integration of HRT Performance Map Switch R1.2 for MS43X001.

Map addresses, hook sites, controls and thresholds adapted from HRT Performance
(c) 2026, MIT, see LICENSE-HRT.txt. The bank format and assembly are specific
to this integration. All Python addresses here are 512 KiB file offsets.
"""
import struct
from typing import NamedTuple


CODE = (0x2E5F0, 0x2FCE4)  # half-open. Begins immediately after FW04 CRC tables
CAL = (0x71400, 0x721A0)
# Firmware 0.7 (H4SW layout 2) keeps every address of layout 1 and adds this area behind it.
CAL07 = (CAL[1], 0x72930)
MODES = {"pedal": 1, "live": 2, "bench": 0x82}
STAMP = 0x71470
GROUPS = 0x7132C
EXTRA = (0x70BFD, 0x70BFF, 0x71344, 0x71346, 0x7132B, 0x7132A, 0x71343, 0x71345)
BANKS = (0x71410, 0x71430)
# Slots 2 and 3 use the same byte positions as FW04 groups for LC, NLS, RAL.
# Bytes not switched by HRT stay global, including the protected RAL neighbour.
SHARED = (1, 2, 16, 17, 18, 21, 22, 23)
SHARED07 = (23,)  # from 0.7 on only the neighbour, which belongs to the overboost settings
# Layout 2's second scalar banks: the five Fun groups, the four fuel substitutes and the cut type.
FUN = (0x71350, 40)
MORE_EXTRA = (0x70A10, 0x70A11, 0x70A12, 0x70A13, 0x7131E)
BANKS07 = (0x728D0, 0x72900)
SETTINGS = {
    # offset from CAL, word value, heading. One timer tick is 10 ms.
    0x00: (500, "Brake hold (ticks)"), 0x02: (3000, "Pedal menu timeout (ticks)"),
    0x04: (60, "Pedal pressed (%)"), 0x06: (16, "Pedal released (%)"),
    0x08: (1000, "Display slot 1 (rpm)"), 0x0A: (2000, "Display slot 2 (rpm)"),
    0x0C: (3000, "Display slot 3 (rpm)"), 0x0E: (100, "Confirm + hold (ticks)"),
    0x6A: (50, "Switch below pedal (%)"), 0x6C: (200, "Open + hold (ticks)"),
    0x6E: (500, "Steering menu timeout (ticks)"),
}
SETTINGS07 = {
    0x66: (150, "Slot display at key-on (ticks)"), 0x68: (1, "Keep the slot after key-off (1 = yes)"),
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

# Layout 2: what the pedal does to the throttle and the torque request, then the rpm limits per gear.
TABLES07 = (
    Table("tps_sp_pvs", 0x7E4DC, 288, (0x1B122,), 136),
    Table("tps_sp_pvs_add", 0x7E5FC, 32, (), 137),
    Table("tqi_pvs", 0x7E8D4, 288, (), 189),
    Table("pvs_tqi", 0x7BA6E, 288, (), 190),
    Table("n_max_at", 0x75D2C, 6, (0x58C42,), None),
    Table("n_max_max_at", 0x75D3B, 6, (0x58C52,), None),
    Table("n_max_max_mt", 0x75D41, 6, (0x58C90,), None),
    Table("n_max_mt", 0x75D47, 6, (0x58C80,), None),
)
PEDAL = (136, 137, 189, 190)
LIMITS = {"n_max_at": "SOFT_AT", "n_max_max_at": "HARD_AT", "n_max_max_mt": "HARD_MT", "n_max_mt": "SOFT_MT"}

# Firmware 0.6 adds live overlay rows for two idle curves that 0.5 hooked before the call.
FW06_ROWS = {"dri_n_sp_is": 183, "dri_acin_n_sp_is": 185}


FW065_ROWS = {**FW06_ROWS, "bc_fixpwm": 202}


def calibration(fw07=False):
    return (CAL[0], CAL07[1]) if fw07 else CAL


def tables(fw06=False, fw065=False, fw07=False):
    if fw07:
        return (*tables(fw065=True), *TABLES07)
    if fw065:
        return tuple(t._replace(row=FW065_ROWS.get(t.name, t.row)) for t in TABLES)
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
# What the ECU uses for the fuel mix without a flex-fuel sensor: injection, ignition, boost and VANOS.
FUEL = (
    (0x70A10, "MOVB RL4", 0x442D6),
    (0x70A11, "MOVB RL5", 0x442E2),
    (0x70A12, "MOVB RL4", 0x442EE),
    (0x70A13, "MOVB RL4", 0x442FA),
)


def layout(fw06=False, fw065=False, fw07=False):
    """Interleaved pairs of full, unscaled HRT tables. Slot 1 is the donor."""
    position = 0x71480
    for table in tables(fw06, fw065, fw07):
        yield table, (table.address, position, position + table.size)
        position += 2 * table.size
    if position != (BANKS07[0] if fw07 else CAL[1]):
        raise ValueError("unexpected end of profile tables")


def constants(fw07=False):
    for index, address in enumerate((*range(GROUPS, GROUPS + 24), *EXTRA)):
        if index not in (SHARED07 if fw07 else SHARED):
            yield address, (address, BANKS[0] + index, BANKS[1] + index)
    if fw07:
        for index, address in enumerate((*range(FUN[0], sum(FUN)), *MORE_EXTRA)):
            yield address, (address, BANKS07[0] + index, BANKS07[1] + index)


def marker(mode, fw07=False):
    return b"H4SW" + bytes([2 if fw07 else 1, MODES[mode], 0xB8, 0x9A])


def initialise(image, mode, fw07=False):
    for offset, (value, _) in {**SETTINGS, **(SETTINGS07 if fw07 else {})}.items():
        struct.pack_into("<H", image, CAL[0] + offset, value)
    image[STAMP:STAMP + 8] = marker(mode, fw07)
    for address in BANKS:
        image[address:address + 24] = image[GROUPS:GROUPS + 24]
        image[address + 24:address + 32] = bytes(image[pos] for pos in EXTRA)
    if fw07:
        for address in BANKS07:
            image[address:address + FUN[1]] = image[FUN[0]:sum(FUN)]
            image[address + FUN[1]:address + 48] = bytes(image[pos] for pos in MORE_EXTRA) + bytes(3)
    for table, (origin, two, three) in layout(fw07=fw07):
        for position in (two, three):
            image[position:position + table.size] = image[origin:origin + table.size]


def hooks(fw06=False, fw065=False, fw07=False):
    """Only add a pointer hook where the live overlay does not own the reader."""
    yield 0x55474, "hrt_tick", 4
    yield 0x55498, "hrt_tacho", 4
    for table in tables(fw06, fw065, fw07):
        if table.row is None:
            for site in table.sites:
                yield site, "hrt_" + table.name, 8
    for _, _, site in (*DIRECT, *(FUEL if fw07 else ())):
        yield site, f"hrt_read_{site:X}", 4


def _select(name, addresses, register, load, state="HRT_SLOT"):
    """Emit a small three-way reader. Invalid slot words always select stock."""
    yield name + ":"
    yield "        PUSH    0FF10h"
    yield "        EXTP    #10h, #1"
    yield f"        MOV     {register}, {state}"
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


def _descriptor(address):
    """R4:R3 for the readers that take a descriptor; page 0 keeps slot 1 on the stock one."""
    if address is None:
        yield "        MOV     R4, #0"
    else:
        yield f"        MOV     R3, #0{address & 0x3FFF:04X}h"
        yield f"        MOV     R4, #0{address >> 14:02X}h"


def _read_byte(instruction, address):
    # For MOVB preserve the unused high byte of the destination register.
    if instruction.startswith("MOVB "):
        yield "        MOV     R12, [R0+]"
    yield f"        {instruction}, 0{address & 0x3FFF:04X}h"


def readers(fw06=False, fw065=False, fw07=False):
    """One definition for ROM pointers, firmware stubs, DS2 load and watch."""
    if fw07:
        # The scalar banks of slots 2 and 3 in page 1Ch, for the hand-written code.
        for slot, (groups, more) in enumerate(zip(BANKS, BANKS07), 2):
            yield f"HRT_GROUPS_{slot}    EQU     0{groups & 0x3FFF:04X}h"
            yield f"HRT_FUN_{slot}       EQU     0{more & 0x3FFF:04X}h"
            yield f"HRT_FUEL_{slot}      EQU     0{(more & 0x3FFF) + FUN[1]:04X}h"
        # The rpm limits of slot 1 (page 1Dh) and slot 2 (page 1Ch); slot 3's follow slot 2's.
        for table, addresses in layout(fw07=True):
            if table.name in LIMITS:
                for slot, address in enumerate(addresses[:2], 1):
                    yield f"{LIMITS[table.name]}_{slot}       EQU     0{address & 0x3FFF:04X}h"
    active_tables = tables(fw06, fw065, fw07)
    yield "hrt_by_index:"
    for table in active_tables:
        if table.row is not None:
            yield f"        CMP     R2, #{table.row}"
            yield f"        JMPA    Z, hrt_{table.name}"
    yield "        RETS"
    for table, addresses in layout(fw06, fw065, fw07):
        name = "hrt_" + table.name
        if table.row in (127, 129, 136, 183, 185, 202):
            # The word stubs can also arrive with a RAM or non-catalogue pointer.
            yield f"hrt_word{table.row}:"
            yield f"        CMP     R12, #0{table.address & 0x3FFF:04X}h"
            yield f"        JMPR    NZ, {name}_other"
            yield f"        CMP     R13, #0{table.address >> 14:02X}h"
            yield f"        JMPR    Z, {name}" + ("_pedal" if table.row == 136 else "")
            yield f"{name}_other:"
            yield "        RETS"
        yield from _select(name, addresses, "R12", _pointer)
        # The engine reads the four pedal tables of the slot the pedal follows; DS2 loads and the watch use the slot.
        if table.row == 136:
            yield from _select(name + "_pedal", addresses, "R12", _pointer, "PEDAL_SLOT")
        elif table.row in PEDAL:
            yield from _select(f"hrt_desc{table.row}", (None, *addresses[1:]), "R4", _descriptor, "PEDAL_SLOT")

    slots = dict(constants(fw07))
    reads = [(address, instruction, f"{site:X}") for address, instruction, site in
             (*DIRECT, *(FUEL if fw07 else ()), (0x70BFF, "MOVB RL4", 0), (0x70BFF, "MOVBZ R13", 1))]
    if fw07:
        reads.append((0x7131E, "MOVB RL4", "cut"))
    for address, instruction, site in reads:
        name = "hrt_read_" + site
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
    for address, name, size in hooks(fw06, fw065, fw07):
        yield f"        ORG     0{address + 0x80000:05X}h"
        yield f"        CALLS   0Ah, {name} & 0FFFFh"
        if size == 8:
            yield "        NOP"
            yield "        NOP"
