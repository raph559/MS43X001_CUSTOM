"""Build the live-tuning overlay into a copy of your own MS43X001 bin.

    python -I build_overlay.py YOUR.bin [--version {0.7,0.6.5,0.6.1,0.6,0.5,0.4,11,10.5,10.4}] [--map-switch {live,pedal,none}] [--xdf BASE.xdf] [--out OUT.bin] [--asl-dir DIR] [--wsl DISTRO]

Accepts a supported 512 KiB MS43X001 image, unpatched or built here before, whose
settings and slots it then keeps. Firmware 0.7 (default) includes the 1,264 B
live overlay, 4-tier sparse VE zones, 20 additional live tables (203 catalogue
entries, 28-byte presence bitmap) and three-slot map switch (steering-wheel
cruise +/- by default, --map-switch pedal, or --map-switch none for
single-slot). Changes only the overlay block, checked
hook sites, checksum words, Fun defaults, relocated CRC-32 tables and (when
map-switch is enabled) the map-switch code and calibration banks. Other
calibration bytes must remain unchanged. Writes a separate file and never
flashes the ECU.

Build requirements and options: overlay/README.md.
"""
import argparse
import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import map_switch  # noqa: E402
import ms43_checksums  # noqa: E402
import previous_build  # noqa: E402

SOURCE = os.path.join(HERE, "src", "live_overlay.asm")
WRITE_LIST = os.path.join(HERE, "write_list.json")
SIZE = 0x80000
BLOCK = (0x4B544, 0x4FFE6)          # MS43X001's free flash, up to the programming signature
NEVER = [(0x00000, 0x08000), (0x4FFE6, 0x50000), (0x6FFF0, 0x70000), (0x7FFF0, 0x80000)]
CALIBRATION = (0x70000, 0x80000)
# V10.5, V11 and 0.4 store five eight-byte settings groups in erased calibration space.
SETTINGS = (0x71350, 40)
# Firmware 0.4 moves the two CRC-32 lookup tables into verified erased program flash.
CRC_TABLES = (0x2DD70, 2176)
VERSIONS = {
    "10.4": (0x040A, 143, 0xC0DA, []),
    "10.5": (0x050A, 143, 0xC0DA, ["-D", "CAL_DEFAULTS"]),
    "11": (0x000B, 151, 0xC0DB, ["-D", "CAL_DEFAULTS,VE_MAPS"]),
    "0.4": (0x010B, 183, 0xC0DC, ["-D", "CAL_DEFAULTS,VE_MAPS,FW04"]),
    "0.5": (0x010B, 183, 0xC0DC, ["-D", "CAL_DEFAULTS,VE_MAPS,FW04"]),
    "0.6": (0x020B, 198, 0xC0DD, ["-D", "CAL_DEFAULTS,VE_MAPS,FW04,FW06"]),
    "0.6.1": (0x030B, 202, 0xC0DE, ["-D", "CAL_DEFAULTS,VE_MAPS,FW04,FW06,FW061"]),
    "0.6.5": (0x040B, 203, 0xC0DF, ["-D", "CAL_DEFAULTS,VE_MAPS,FW04,FW06,FW061,FW065"]),
    "0.7": (0x050B, 203, 0xC0E0, ["-D", "CAL_DEFAULTS,VE_MAPS,FW04,FW06,FW061,FW065,FW07"]),
}
DEFAULT = "0.7"
# From 0.4 on, each release keeps what the one before it added.
FW04_ON = ("0.4", "0.5", "0.6", "0.6.1", "0.6.5", "0.7")  # 1,264 B of live RAM, VE zones, CRC tables in erased flash
FW05_ON = FW04_ON[1:]                     # the three-slot map switch by default
FW06_ON = FW04_ON[2:]                     # its live rows 183 and 185, and --map-switch none
FW065_ON = FW04_ON[4:]                    # fixed boost PWM, live row 202
FW07_ON = FW04_ON[5:]                     # H4SW layout 2: pedal, limits, Fun settings and fuel per slot
# These checksum words can change on every build. Recomputing all five checksums
# also fixes stale calibration CRCs that MS4X Flasher would repair when flashing.
CALIBRATION_CHECKSUMS = [(0x72FFC, 4), (0x73FE0, 2)]
# AS cannot infer the ECU's DPP setup for absolute accesses; reject every other warning.
ALLOWED_WARNING = "page might not be addressable"

# Program identity: SHA-256 of the program code (file 0x10000..0x4FFE6 and 0x50000..0x70000),
# which leaves out the boot block, the free block's end and the whole calibration.
SUPPORTED = {
    "32141e6358bfbfa0cc58bf6bbab72516f04ea769afbbba67e572923e3bb10d35": "MS43X001 (Oct 2025 release, shared B22/B25/B30 program)",
}


def fail(message):
    sys.exit("build_overlay: " + message)


def identity(image):
    return hashlib.sha256(bytes(image[0x10000:0x4FFE6]) + bytes(image[0x50000:0x70000])).hexdigest()


def read_ihex(path):
    """Yield (address, bytes) from Intel HEX with extended linear/segment records."""
    upper = 0
    for line in open(path):
        line = line.strip()
        if not line.startswith(":"):
            continue
        raw = bytes.fromhex(line[1:])
        count, address, kind, data = raw[0], (raw[1] << 8) | raw[2], raw[3], raw[4:4 + raw[0]]
        if kind == 0:
            yield upper + address, data
        elif kind == 2:
            upper = ((data[0] << 8) | data[1]) << 4
        elif kind == 4:
            upper = ((data[0] << 8) | data[1]) << 16


def wsl_path(path):
    path = os.path.abspath(path).replace("\\", "/")
    return "/mnt/%s%s" % (path[0].lower(), path[2:])


def assemble(asl_dir, distro, defines, source=SOURCE):
    base = os.path.splitext(source)[0]
    asl = shutil.which("asl", path=asl_dir) if asl_dir else shutil.which("asl")
    if asl:
        p2hex = shutil.which("p2hex", path=os.path.dirname(asl))
        if not p2hex:
            fail("found %s but no p2hex next to it" % asl)
        steps = [[asl, *defines, "-q", "-L", "-olist", base + ".lst", source],
                 [p2hex, "-q", "-F", "Intel32", "-l", "32", base + ".p", base + ".hex"]]
        for step in steps:
            result = subprocess.run(step, cwd=os.path.dirname(source), capture_output=True, text=True)
            if result.returncode:
                break
    else:
        tools = (asl_dir.rstrip("/") + "/") if asl_dir else ""
        command = ("set -e; cd \"$(dirname '{a}')\"; {t}asl {defines} -q -L -olist '{b}.lst' '{a}'; "
                   "{t}p2hex -q -F Intel32 -l 32 '{b}.p' '{b}.hex'").format(a=wsl_path(source), b=wsl_path(base), t=tools, defines=" ".join(defines))
        try:
            result = subprocess.run(["wsl.exe", "-d", distro, "--exec", "bash", "-lc", command],
                                    capture_output=True, text=True)
        except FileNotFoundError:
            fail("no asl on PATH or in --asl-dir, and no WSL to run it in")
    if result.returncode:
        listing = base + ".lst"
        errors = [line for line in open(listing, errors="replace") if "error" in line] if os.path.exists(listing) else []
        fail("assembly failed:\n" + result.stdout + result.stderr + "".join(errors))
    bad = [line.strip() for line in open(base + ".lst", errors="replace")
           if (": warning:" in line and ALLOWED_WARNING not in line) or ": error:" in line]
    if bad:
        fail("the assembler said more than '%s':\n  %s" % (ALLOWED_WARNING, "\n  ".join(bad)))
    return base + ".hex"


def hook_sites(version, *, map_switch=None, bench_lc_brake=False):
    """Match the checked-in write list independently of generated assembly."""
    if map_switch is None:
        map_switch = version in FW05_ON
    sites = {}
    with open(WRITE_LIST, encoding="utf-8") as file:
        rows = json.load(file)
    for row in rows:
        if row.get("bench_lc_brake") and not bench_lc_brake:
            continue
        if row.get("map_switch") and not map_switch:
            continue
        raw_version = row.get("version")
        if raw_version is not None:
            if isinstance(raw_version, list):
                if version not in raw_version:
                    continue
            elif raw_version in FW04_ON:
                if version not in FW04_ON[FW04_ON.index(raw_version):]:
                    continue
            elif raw_version != version:
                continue
        offset = int(row["offset"], 16)
        if offset in sites:
            fail("duplicate hook at 0x%05X" % offset)
        sites[offset] = row
    return sites


def records_for(args, defines):
    if not args.map_switch:
        return list(read_ihex(assemble(args.asl_dir, args.wsl, defines)))
    with tempfile.TemporaryDirectory() as work:
        for path in Path(SOURCE).parent.iterdir():
            if path.suffix in (".inc", ".asm"):
                shutil.copyfile(path, Path(work) / path.name)
        generated = Path(work) / "hrt_readers.inc"
        generated.write_text("\n".join(map_switch.readers(
            fw06=args.version in FW06_ON, fw065=args.version in FW065_ON, fw07=args.version in FW07_ON)) + "\n", encoding="ascii")
        variants = "HRT_LIVE,HRT_BENCH" if args.bench_select else "HRT_" + args.map_switch.upper()
        if args.bench_lc_brake:
            variants += ",BENCH_LC_BRAKE"
        defines = ["-D", defines[1] + ",HRT," + variants]
        return list(read_ihex(assemble(args.asl_dir, args.wsl, defines, str(Path(work) / Path(SOURCE).name))))


def default_controls(args):
    """The steering wheel, or what the bin being updated has: the pedals, or a single slot from 0.6 on."""
    with open(args.bin, "rb") as file:
        image = file.read(SIZE)
    previous = previous_build.detect(image, VERSIONS) if len(image) == SIZE else None
    if previous is None or previous.version not in FW05_ON:
        return "live"
    return previous.mode


def unpatched(image, previous):
    """The original program back in a bin of an earlier version, with its calibration; its banks and settings erased."""
    switched = previous.mode is not None
    erased = [BLOCK]
    if previous.version != "10.4":
        erased.append((SETTINGS[0], sum(SETTINGS)))
    if previous.version in FW04_ON:
        erased.append((CRC_TABLES[0], sum(CRC_TABLES)))
    if switched:
        erased += [map_switch.CODE, map_switch.calibration(previous.layout == 2)]
    sites = hook_sites(previous.version, map_switch=switched, bench_lc_brake=previous.lc_brake)
    source = previous_build.original(image, sites, erased)
    ms43_checksums.fix(source)
    return bytes(source)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("bin", help="your MS43X001 bin (only read)")
    parser.add_argument("--version", choices=VERSIONS, default=DEFAULT, help="target firmware (default %s)" % DEFAULT)
    parser.add_argument("--out", help="output bin (defaults to a versioned copy next to the input)")
    parser.add_argument("--asl-dir", help="the folder with asl and p2hex (native, or a WSL path)")
    parser.add_argument("--wsl", default="Ubuntu-24.04", help="the WSL distribution to run AS in, when it is not native")
    parser.add_argument("--map-switch", choices=("live", "pedal", "none"),
                        help="three-slot map-switch controls (default live from 0.5 on; none disables it from 0.6 on)")
    parser.add_argument("--bench-select", action="store_true",
                        help="isolated bench only, adds a stopped-engine selector to live map switching")
    parser.add_argument("--bench-lc-brake", action="store_true",
                        help="0.6.5 isolated bench only: require both brake signals for LC entry instead of the clutch")
    parser.add_argument("--xdf", metavar="BASE.xdf", help="generate a matching three-slot XDF from this MS43X001 512K XDF")
    parser.add_argument("--xdf-out", metavar="OUT.xdf", help="write the XDF here instead of beside the new bin")
    args = parser.parse_args()
    if args.map_switch == "none":
        if args.version == "0.5":
            fail("--map-switch none is not valid on --version 0.5 (use --version 0.4 or 0.6.1)")
        args.map_switch = None
    elif args.map_switch and args.version not in FW04_ON:
        fail("--map-switch requires firmware 0.4 or later")
    elif args.version in FW05_ON and args.map_switch is None and "--map-switch" not in sys.argv:
        args.map_switch = default_controls(args)
    if args.xdf_out and not args.xdf:
        fail("--xdf-out requires --xdf")
    if args.xdf and not args.map_switch:
        fail("--xdf requires a map-switch build: firmware 0.5 or later, or --version 0.4 --map-switch")
    if args.bench_select:
        if args.version in FW07_ON:
            fail("firmware 0.7 changes slot from MS43 Tuner in every map-switch build; --bench-select is for 0.5 to 0.6.5")
        if args.map_switch != "live":
            fail("--bench-select requires live map switching, on firmware 0.4 to 0.6.5")
        args.map_switch = "bench"
    if args.bench_lc_brake and not (args.bench_select and args.version == "0.6.5"):
        fail("--bench-lc-brake requires --version 0.6.5 and --bench-select")

    source = open(args.bin, "rb").read()
    if len(source) != SIZE:
        fail("%s is %d bytes, not a 512 KiB MS43 bin" % (args.bin, len(source)))
    given, previous = source, previous_build.detect(source, VERSIONS)
    if previous:
        source = unpatched(source, previous)
    program = identity(source)
    if program not in SUPPORTED:
        fail("this bin's program is not one this overlay is built for (program identity %s).\n"
             "It needs an MS43X001 program, unpatched or built by an earlier version of this overlay." % identity(given))
    if previous:
        if list(VERSIONS).index(previous.version) > list(VERSIONS).index(args.version):
            fail("this bin already has firmware %s; --version %s would take it back" % (previous.version, args.version))
        if previous.mode and not args.map_switch:
            fail("this bin has three slots and a build without map switch would drop slots 2 and 3; "
                 "choose --map-switch live or pedal")
    expected, count, expected_magic, defines = VERSIONS[args.version]
    fw07 = args.version in FW07_ON
    allowed = list(CALIBRATION_CHECKSUMS)
    start, size = SETTINGS
    crc_start, crc_size = CRC_TABLES
    if args.version != "10.4":
        if source[start:start+size] != b"\xff" * size:
            fail("Fun settings need erased bytes at 0x71350..0x71377")
        allowed.append(SETTINGS)
    if args.version in ("11", *FW04_ON) and struct.unpack_from("<8H", source, 0x6CCE4) != tuple(range(0x2E20, 0x3E20, 512)):
        fail("unexpected VE pointer vector")
    if args.version in FW04_ON and source[crc_start:crc_start+crc_size] != b"\xff" * crc_size:
        fail("firmware %s CRC tables need erased bytes at 0x2DD70..0x2E5EF" % args.version)
    suffix = ""
    if args.map_switch:
        if args.version in FW05_ON:
            suffix = "" if args.map_switch == "live" else "-" + args.map_switch
        else:
            suffix = "-hrt-" + args.map_switch
        banks = map_switch.calibration(fw07)
        for first, stop in (banks, map_switch.CODE):
            if source[first:stop] != b"\xff" * (stop - first):
                fail("map switch banks need erased bytes at 0x%05X..0x%05X" % (first, stop - 1))
        allowed.append((banks[0], banks[1] - banks[0]))
    elif args.version in FW06_ON:
        suffix = "-single"
    if args.bench_lc_brake:
        suffix += "-brake"
        print("Isolated bench only: LC uses both brake switches. Do not install in a vehicle.")
    out = args.out or os.path.splitext(args.bin)[0] + "-live-overlay-v" + args.version.replace(".", "_") + suffix + ".bin"
    if os.path.exists(out) and os.path.samefile(out, args.bin):
        fail("--out must not be your bin")
    if args.xdf:
        import map_switch_xdf
        dest = Path(args.xdf_out) if args.xdf_out else Path(out).with_suffix(".xdf")
        files = [Path(args.bin), Path(args.xdf), Path(out), dest]
        for i, current in enumerate(files):
            for other in files[:i]:
                if current.resolve() == other.resolve() or (current.exists() and other.exists() and current.samefile(other)):
                    fail("bin and XDF inputs and outputs must all be separate files")
        if dest.suffix.lower() != ".xdf":
            fail("--xdf-out must name an .xdf file")
        try:
            definition = map_switch_xdf.create(args.xdf, args.map_switch, fw07)
        except (ValueError, OSError) as exc:
            fail(str(exc))
    print("program: %s" % SUPPORTED[program])
    if previous:
        print("updating firmware %s, keeping its calibration%s" %
              (previous.version, ", Fun settings and three slots" if previous.mode else " and Fun settings"))

    sites = hook_sites(args.version, map_switch=bool(args.map_switch), bench_lc_brake=args.bench_lc_brake)
    records = [(address & 0x7FFFF, bytes(data)) for address, data in records_for(args, defines)]
    image = bytearray(source)
    written = set()
    defaults = set()
    crc_tables_written = set()
    switch_written = set()
    occupied = set()
    for offset, data in records:
        end = offset + len(data)
        if not occupied.isdisjoint(range(offset, end)):
            fail("overlapping assembly records at 0x%05X" % offset)
        occupied.update(range(offset, end))
        if any(offset < stop and end > start for start, stop in NEVER):
            fail("a record writes file 0x%05X-0x%05X: the boot block, a tag or the signature" % (offset, end - 1))
        if args.version != "10.4" and start <= offset and end <= start + size:
            defaults.update(range(offset, end))
        elif args.version in FW04_ON and crc_start <= offset and end <= crc_start + crc_size:
            crc_tables_written.update(range(offset, end))
        elif args.map_switch and map_switch.CODE[0] <= offset and end <= map_switch.CODE[1]:
            switch_written.update(range(offset, end))
        elif BLOCK[0] <= offset and end <= BLOCK[1]:
            if any(b != 0xFF for b in source[offset:end]):
                fail("the free block is not erased at 0x%05X-0x%05X" % (offset, end - 1))
        else:
            row = sites.get(offset)
            if row is None or len(data) != len(bytes.fromhex(row["original"])):
                fail("a record writes file 0x%05X-0x%05X, outside the write list" % (offset, end - 1))
            if source[offset:end] != bytes.fromhex(row["original"]):
                fail("unexpected original bytes at 0x%05X (%s)" % (offset, row["name"]))
            written.add(offset)
        image[offset:end] = data
    if args.version != "10.4" and len(defaults) != size:
        fail("incomplete calibration settings block")
    if args.version in FW04_ON and len(crc_tables_written) != crc_size:
        fail("incomplete CRC tables block")
    missing = sorted(set(sites) - written)
    if missing:
        fail("write-list sites not written: " + ", ".join("0x%05X" % site for site in missing))

    block_end = max(offset + len(data) for offset, data in records if BLOCK[0] <= offset < BLOCK[1])
    header = image[BLOCK[0]:BLOCK[0] + 16]
    if header[:4] != b"LTOV":
        fail("no LTOV header at 0x%05X" % BLOCK[0])
    version, code_start, code_end, data_end = struct.unpack_from("<HHHH", header, 4)
    if version != expected or struct.unpack_from("<HH", header, 12) != (count, expected_magic):
        fail("unexpected overlay version, catalogue size or magic")
    if 0x40000 + data_end != block_end:
        fail("the header's data end 0C:%04X is not the block's end 0x%05X" % (data_end, block_end))
    crc_end = struct.unpack_from("<I", image, 0x6FE00)[0]
    if crc_end != 0x0C0000 + data_end - 1:
        fail("the program CRC range ends at %06X, not at the overlay's last byte" % crc_end)

    if previous and args.version != "10.4":
        image[start:start+size] = previous_build.settings(given, previous)
    if args.map_switch:
        if not switch_written or switch_written != set(range(map_switch.CODE[0], max(switch_written) + 1)):
            fail("missing or discontinuous switch code")
        if image[0x4B554:0x4B55C] != map_switch.marker(args.map_switch, fw07) or code_start != 0xB55C:
            fail("missing HRT extension header")
        map_switch.initialise(image, args.map_switch, fw07)
        if previous and previous.mode:
            previous_build.copy_slots(image, given, previous, fw07)
        print("HRT %s: %d bytes in 0A, %d bytes free, %d maps and %d constants per slot" %
              (args.map_switch, len(switch_written), map_switch.CODE[1] - max(switch_written) - 1,
               len(map_switch.tables(fw07=fw07)), len(dict(map_switch.constants(fw07)))))

    ms43_checksums.fix(image)
    print("checksums:")
    if not ms43_checksums.check(image):
        fail("the checksums do not verify")
    changed = [offset for offset in range(*CALIBRATION) if image[offset] != source[offset]
               and not any(start <= offset < start + size for start, size in allowed)]
    if changed:
        fail("the calibration changed at 0x%05X: refusing" % changed[0])

    if args.xdf:
        dest.write_bytes(definition)
        print("wrote %s" % dest)
    Path(out).write_bytes(image)
    print("overlay protocol %d.%d: code 0C:%04X-0C:%04X, data to 0C:%04X (%d bytes of %d free); %d hook sites"
          % (version & 255, version >> 8, code_start, code_end, data_end, data_end - (BLOCK[0] - 0x40000), BLOCK[1] - BLOCK[0], len(sites)))
    label = "Firmware " + args.version if args.version in FW04_ON else "V" + args.version
    print("%s: calibration preserved except checksum words%s%s" %
          (label, " and 40 bytes of Fun defaults" if defaults else "",
           " and HRT banks/settings 0x%05X..0x%05X" % (banks[0], banks[1] - 1) if args.map_switch else ""))
    print("wrote %s" % out)
    print("program identity %s" % identity(image))
    return 0


if __name__ == "__main__":
    sys.exit(main())
