"""Generate an H4SW layout 1 XDF using the owner's MS4X 512K definitions."""
import copy
from pathlib import Path
import xml.etree.ElementTree as ET

import map_switch


def _data(node):
    if node.tag == "XDFCONSTANT":
        return node.find("EMBEDDEDDATA")
    if node.tag == "XDFTABLE":
        return node.find("XDFAXIS[@id='z']/EMBEDDEDDATA")
    return None


def _category(item, number, keep=False):
    previous = item.findall("CATEGORYMEM")
    if keep:
        index = len(previous)
    else:
        for old in previous:
            item.remove(old)
        index = 0
    member = ET.Element("CATEGORYMEM", index=str(index), category=str(number + 1))
    item.insert(2 + index, member)


def create(path, mode):
    try:
        root = ET.fromstring(Path(path).read_bytes())
    except ET.ParseError as exc:
        raise ValueError(f"invalid XDF ({exc})") from exc
    header = root.find("XDFHEADER")
    if (header is None or header.find("BASEOFFSET") is None
            or int(header.find("BASEOFFSET").get("offset", "0"), 0) != 0x70000
            or header.find("BASEOFFSET").get("subtract", "0") != "0"
            or header.find("REGION") is None or int(header.find("REGION").get("size", "0"), 0) != 0x80000
            or "MS43X001" not in header.findtext("deftitle", "").upper()):
        raise ValueError("use the MS4X MS43X001 512K XDF with base 0x70000")

    addresses = {}
    used_ids = set()
    for node in root:
        if node.get("uniqueid"):
            used_ids.add(int(node.get("uniqueid"), 0))
        # Flags and axes can occupy the same storage as tables. Only the
        # primary value of a table or constant is a candidate for cloning.
        primary = _data(node)
        for data in node.iter("EMBEDDEDDATA"):
            if "mmedaddress" not in data.attrib:
                continue
            address = 0x70000 + int(data.get("mmedaddress"), 0)
            size = (int(data.get("mmedrowcount", "1")) * int(data.get("mmedcolcount", "1"))
                    * int(data.get("mmedelementsizebits", "8")) + 7) // 8
            if address < map_switch.CAL[1] and address + size > map_switch.CAL[0]:
                raise ValueError(f"XDF already defines storage in the HRT banks at 0x{address:05X}")
            if data is primary:
                addresses.setdefault(address, []).append((node, size))

    ids = (f"0x{i:X}" for i in range(0x7000, 0x10000) if i not in used_ids)
    used = {int(item.get("index"), 0) for item in header.findall("CATEGORY")}
    categories = [n for n in range(0xFF) if n not in used]
    if len(categories) < 4:
        raise ValueError("no room for HRT categories")
    categories = categories[-4:]
    for number, name in zip(categories, ["Slot 1", "Slot 2", "Slot 3", "Controls"]):
        ET.SubElement(header, "CATEGORY", index=f"0x{number:X}", name=f"HRT - {name}")
    header.find("deftitle").text += f" + FW04 HRT {mode.title()} (H4SW 1)"

    for record, (address, second, third) in [*map_switch.layout(), *map_switch.constants()]:
        expected = ("XDFTABLE", record.size) if isinstance(record, map_switch.Table) else ("XDFCONSTANT", 1)
        candidates = addresses.get(address, [])
        if len(candidates) != 1 or (candidates[0][0].tag, candidates[0][1]) != expected:
            raise ValueError(f"missing or incompatible definition at 0x{address:05X}")
        item = candidates[0][0]
        if not item.findtext("title"):
            raise ValueError(f"missing title at 0x{address:05X}")
        # Keep slot 1's original title and ID. FW04 uses both as lookup keys.
        _category(item, categories[0], keep=True)
        for slot, pos in ((2, second), (3, third)):
            clone = copy.deepcopy(item)
            clone.set("uniqueid", next(ids))
            clone.find("title").text = f"Slot {slot} - " + item.findtext("title")
            _category(clone, categories[slot - 1])
            _data(clone).set("mmedaddress", f"0x{pos - 0x70000:X}")
            root.append(clone)

    controls = {0, 2, 4, 6} if mode == "pedal" else {14, 0x6A, 0x6C, 0x6E}
    for offset in sorted(controls | {8, 10, 12}):
        default, title = map_switch.SETTINGS[offset]
        node = ET.SubElement(root, "XDFCONSTANT", uniqueid=next(ids), vislevel="1", flags="0xC")
        ET.SubElement(node, "title").text = "HRT - " + title
        # Firmware compares the upper byte of E0FE. One word count is
        # 0.0018310546875 percent, so one upper-byte count is 0.46875%.
        pedal = "%" in title
        value = f"{default * 0.46875:g}%" if pedal else str(default)
        ET.SubElement(node, "description").text = f"Default {value}. One control tick is 10 ms."
        _category(node, categories[3])
        ET.SubElement(node, "EMBEDDEDDATA", mmedtypeflags="0x02", mmedaddress=f"0x{0x1400 + offset:X}",
                      mmedelementsizebits="16", mmedmajorstridebits="0", mmedminorstridebits="0")
        ET.SubElement(node, "units").text = title.split("(")[1].rstrip(")")
        ET.SubElement(node, "decimalpl").text = "3" if pedal else "0"
        ET.SubElement(node, "rangelow").text = "1"
        ET.SubElement(node, "rangehigh").text = "100" if "%" in title else "6000"
        ET.SubElement(node, "datatype").text = "0"
        ET.SubElement(node, "unittype").text = "0"
        ET.SubElement(node, "DALINK", index="0")
        ET.SubElement(ET.SubElement(node, "MATH", equation="0.46875*X" if pedal else "X"), "VAR", id="X")
    for slot, address in enumerate(map_switch.SHIFT_LIGHT):
        for tag, offset, bits, title in (("XDFFLAG", 0, "8", "EML shift light on"),
                                         ("XDFCONSTANT", 2, "16", "EML shift light rpm")):
            node = ET.SubElement(root, tag, uniqueid=next(ids), vislevel="1", flags="0xC")
            ET.SubElement(node, "title").text = f"Slot {slot + 1} - {title}"
            ET.SubElement(node, "description").text = (
                ("Checked = on. Default off." if tag == "XDFFLAG" else "Blinks at and above this speed. Default 6000."))
            _category(node, categories[slot])
            data = ET.SubElement(node, "EMBEDDEDDATA", mmedaddress=f"0x{address + offset - 0x70000:X}",
                                 mmedelementsizebits=bits, mmedmajorstridebits="0", mmedminorstridebits="0")
            if tag == "XDFFLAG":
                ET.SubElement(node, "mask").text = "0x01"
                continue
            data.set("mmedtypeflags", "0x02")
            ET.SubElement(node, "units").text = "rpm"
            ET.SubElement(node, "decimalpl").text = "0"
            ET.SubElement(node, "rangelow").text = "1000"
            ET.SubElement(node, "rangehigh").text = "7000"
            ET.SubElement(node, "datatype").text = "0"
            ET.SubElement(node, "unittype").text = "0"
            ET.SubElement(node, "DALINK", index="0")
            ET.SubElement(ET.SubElement(node, "MATH", equation="X"), "VAR", id="X")
    ET.indent(root, space="  ")
    return ET.tostring(root, encoding="utf-8").replace(b"\r", b"&#13;") + b"\n"
