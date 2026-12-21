// Functional tests run the assembled C167 instructions on MS43_EMULATOR.
// The command trampoline and register setup follow the simulator's V10Fixture.
using System.Buffers.Binary;
using Ms43Sim.Core;

if (args.Length != 2 || args[1] is not ("live" or "pedal" or "bench" or "inputs" or "wheel" or "wheel-running"))
{
    Console.Error.WriteLine("Expected IMAGE.bin and live|pedal|bench|inputs|wheel|wheel-running");
    Environment.ExitCode = 2;
    return;
}

var image = File.ReadAllBytes(args[0]);
bool MatchesMode(byte mode) => args[1] switch
{
    "pedal" or "inputs" => mode == 1,
    "live" => mode == 2,
    "bench" => mode == 0x82,
    _ => mode is 2 or 0x82
};
if (image.Length != 0x80000 || !image.AsSpan(0x4B554, 5).SequenceEqual("H4SW\x01"u8) ||
    !MatchesMode(image[0x4B559]) || !image.AsSpan(0x4B554, 8).SequenceEqual(image.AsSpan(0x71470, 8)))
{
    Console.Error.WriteLine($"Expected a matching H4SW layout 1 image for {args[1]}.");
    Environment.ExitCode = 2;
    return;
}

if (args[1] is "wheel" or "wheel-running")
{
    WheelInputs.Run(args[0], running: args[1] == "wheel-running");
    return;
}

if (args[1] == "inputs")
{
    BenchInputs.Run(args[0]);
    return;
}

var live = args[1] != "pedal";
var checks = 0;

void Check(bool ok, string description)
{
    if (!ok) throw new InvalidDataException(description);
    ++checks;
}

Machine Boot(byte[] bytes)
{
    bytes = (byte[])bytes.Clone();
    bytes.AsSpan(0x1FC8A, 4).CopyTo(bytes.AsSpan(0x41000));
    var m = Machine.Create(FlashImageBuilder.Raw(FirmwareImage.FromBytes(bytes)));
    m.PowerOn();
    m.Watchdog.Disable(); // isolated subroutine calls have no main loop
    m.Bus.XperipheralsEnabled = true;
    m.Sfrs.Write16(0xFE1A, 0x0401);
    m.Sfrs.Write16(0xFF16, 0x04AF);
    m.Sfrs.Write16(0xFE00, 0x1C);
    m.Sfrs.Write16(0xFE02, 0x3B);
    m.Sfrs.Write16(0xFE04, 0x10);
    m.Sfrs.Write16(0xFE06, 3);
    m.Cpu.SetR(0, 0xF780);
    m.Bus.Poke16(0xFD18, 0);
    return m;
}

void Run(Machine m, uint start, uint end)
{
    var userStack = m.Cpu.R(0);
    m.Cpu.Jump((byte)(start >> 16), (ushort)start);
    m.Run(2_400_000, x => x.Cpu.Address == end);
    Check(m.Cpu.Address == end, $"from {start:X} stopped at {m.Cpu.Address:X}, expected {end:X}");
    Check(m.Cpu.R(0) == userStack, $"user stack changed at {start:X}");
}

byte Get(Machine m, uint address) => (byte)(m.Bus.Peek16(address & ~1u) >> ((int)(address & 1) * 8));
void Put(Machine m, uint address, byte value)
{
    var shift = (int)(address & 1) * 8;
    var old = m.Bus.Peek16(address & ~1u);
    m.Bus.Poke16(address & ~1u, (ushort)((old & ~(255 << shift)) | value << shift));
}

byte[] Command(Machine m, params byte[] data)
{
    byte[] frame = [0x12, (byte)(data.Length + 3), ..data, 0];
    frame[^1] = frame.Aggregate((byte)0, (a, b) => (byte)(a ^ b));
    for (int i = 0; i < frame.Length; i++) Put(m, 0xF6CDu + (uint)i, frame[i]);
    Run(m, 0xC1000, 0xC1004);
    return Enumerable.Range(0, Get(m, 0xF74E) - 3).Select(i => Get(m, 0xF74Fu + (uint)i)).ToArray();
}

// A learned wheel sends decoded state 7 at rest. Zero is also seen before
// the decoder initializes.
void Ticks(Machine m, int count, int key = 7, bool brake = false, byte pedal = 0)
{
    Put(m, 0x400B6, (byte)key);
    m.Bus.Poke16(0xFD2E, (ushort)(brake ? 0x18 : 0));
    Put(m, 0xE0FF, pedal);
    for (int i = 0; i < count; ++i)
    {
        m.Cpu.SetR(4, 0x61A3);
        m.Cpu.SetR(5, 0x2112);
        Run(m, 0xD5474, 0xD5478);
        Check(Get(m, 0xEFE7) == 0xA3 && m.Cpu.R(4) == 0x61A3 && m.Cpu.R(5) == 0x2112,
              "CAN hook must replay the displaced store and preserve registers");
    }
}

int Display(Machine m)
{
    Run(m, 0xD5498, 0xD549C);
    return m.Cpu.R(12);
}

void Menu(Machine m)
{
    if (live) Ticks(m, 200, 2);
    else Ticks(m, 500, brake: true);
    Ticks(m, 1);
}
void Step(Machine m)
{
    if (live) Ticks(m, 3, 2);
    else Ticks(m, 1, pedal: 70);
    Ticks(m, 1);
}
void Confirm(Machine m)
{
    if (live) Ticks(m, 100, 2);
    else Ticks(m, 5, brake: true);
    Ticks(m, 1);
}

int Slot(Machine m) => m.Bus.Peek16(0x41AB8) - 0xA500 + 1;
void SelectNext(Machine m)
{
    Menu(m);
    Step(m);
    Confirm(m);
}

if (live)
{
    foreach (var idle in new[] { 7, 0 })
    {
        var test = Boot(image);
        Ticks(test, 1, idle);
        Ticks(test, 10, 2);
        Ticks(test, 190, 4);
        Ticks(test, 10, idle);
        Check(test.Bus.Peek16(0x41ABC) == 2, $"decoded release {idle} did not enter selection");
        Ticks(test, 12, 3);
        Ticks(test, 20, idle);
        Check(Display(test) == 3000 && Slot(test) == 1, "minus should wrap to preview 3 only");
        Ticks(test, 12, 2);
        Ticks(test, 20, idle);
        Check(Display(test) == 1000 && Slot(test) == 1, "plus should wrap to preview 1 only");
        Ticks(test, 12, 2);
        Ticks(test, 20, idle);
        Ticks(test, 10, 2);
        Ticks(test, 90, 4);
        Ticks(test, 20, idle);
        Check(Slot(test) == 2 && Display(test) == 0, "hold should confirm only once");
    }
}

var machine = Boot(image);
Ticks(machine, 1);
Check(Slot(machine) == 1, "initial slot should be 1");
Check(Display(machine) == 0, "menu closed should show real RPM");
Menu(machine);
Check(Display(machine) == 1000, "slot 1 preview");
Step(machine);
Check(Display(machine) == 2000, "slot 2 preview");
Check(Slot(machine) == 1, "preview must not apply");
Confirm(machine);
Check(Slot(machine) == 2, "slot 2 confirmation");
Check(Command(machine, 0x6D, 10, 1, 2, 3, 4)[0] != 0xA0, "legacy open on slot 2");
Check(Command(machine, 0x6D, 10, 1, 2, 3, 4, 1)[0] != 0xA0, "stale slot 1 open");
Check(Command(machine, 0x6D, 10, 1, 2, 3, 4, 2)[0] == 0xA0, "slot 2 open");
Check(BinaryPrimitives.ReadUInt16BigEndian(Command(machine, 0x6D, 0).AsSpan(47)) == 1264, "full budget");
SelectNext(machine);
Check(Slot(machine) == 3, "slot 3 confirmation");
SelectNext(machine);
Check(Slot(machine) == 1, "wrap to slot 1");

var fw06 = image[0x4B548] == 11 && image[0x4B549] >= 2;
// Exercise each factory pointer site with distinct, in-memory-only values.
// Stop before stock interpolation to observe its real R13:R12 input.
(int Origin, int Size, int Row, int[] Sites)[] maps =
[
    (0x77315,320,0,[0x2C648]), (0x77494,320,44,[0x2C67C]),
    (0x7D69C,192,2,[0x3D402]), (0x7D75C,192,109,[0x3D412]),
    (0x76278,36,14,[0x339F8]), (0x7636C,36,15,[0x339CC]),
    (0x76FC9,4,-1,[0x2D730,0x2D8DC]), (0x7D984,16,-1,[0x4AB78]),
    (0x7DAFC,144,-1,[0x445A6]), (0x7DB98,144,-1,[0x44598]),
    (0x7D9AC,192,-1,[0x443C2]), (0x7D994,24,-1,[0x44356]),
    (0x7B674,12,127,[0x43726]), (0x79F74,12,fw06 ? 183 : -1,[0x43736]),
    (0x7955E,12,129,[0x43746]), (0x79F10,12,fw06 ? 185 : -1,[0x43756]),
    (0x77CA7,6,-1,[0x437E6]), (0x77C9B,6,-1,[0x43806])
];

void Pointer(Machine m, int site, int address)
{
    var userStack = m.Cpu.R(0);
    uint start = 0x80000u + (uint)site;
    m.Cpu.Jump((byte)(start >> 16), (ushort)start);
    m.Bus.Poke16(0xFB6A, 0);
    m.Bus.Poke16(0xFB6C, 0x600);
    m.Run(100_000, x => x.Cpu.Address is 0xD029A or 0xD022A or 0xD0262 or 0xD0168);
    var actual = (m.Cpu.R(13) << 14) + m.Cpu.R(12);
    Check(actual == address, $"{site:X} slot {Slot(m)} reader at {m.Cpu.Address:X} got {actual:X}, expected {address:X}");
    m.Run(100_000, x => x.Cpu.Address == start + 12);
    Check(m.Cpu.Address == start + 12 && m.Cpu.R(0) == userStack, $"reader return at {site:X} got {m.Cpu.Address:X}");
}

byte[] Mutate(Machine m, byte[] payload)
{
    var rev = new byte[4];
    BinaryPrimitives.WriteUInt32BigEndian(rev, BinaryPrimitives.ReadUInt32LittleEndian(m.Bus.Xram.AsSpan(0x7C4)));
    return Command(m, [..payload[..2], 1, 2, 3, 4, ..rev, ..payload[2..]]);
}

void Accept(byte[] result, string what) => Check(result[0] == 0xA0, $"{what} refused {Convert.ToHexString(result)}");

var tagged = (byte[])image.Clone();
var at = 0x71480;
foreach (var map in maps)
{
    Check(tagged.AsSpan(at, map.Size).SequenceEqual(tagged.AsSpan(map.Origin, map.Size)) &&
          tagged.AsSpan(at + map.Size, map.Size).SequenceEqual(tagged.AsSpan(map.Origin, map.Size)), $"map clones at {at:X}");
    tagged[at] ^= 0x11;
    tagged[at + map.Size] ^= 0x22;
    at += 2 * map.Size;
}
Check(at == 0x721A0, "bank end");
for (int i = 0; i < 32; ++i)
{
    tagged[0x71410 + i] ^= 1;
    tagged[0x71430 + i] ^= i == 8 ? (byte)0 : (byte)2;
}

for (int slot = 1; slot <= 3; slot++)
{
    var m = Boot(tagged);
    Ticks(m, 1);
    for (int i = 1; i < slot; i++) SelectNext(m);
    Check(Slot(m) == slot, $"select slot {slot}");
    Accept(Command(m, 0x6D, 10, 1, 2, 3, 4, (byte)slot), $"open {slot}");
    m.Bus.Poke16(0xF900, 2);
    m.Bus.Poke16(0xFD2C, 0x400);
    at = 0x71480;
    foreach (var map in maps)
    {
        var address = slot == 1 ? map.Origin : at + (slot - 2) * map.Size;
        at += 2 * map.Size;
        foreach (var site in map.Sites) Pointer(m, site, address);
        if (map.Row < 0) continue;
        var id = map.Row;
        var expected = tagged.AsSpan(address, map.Size).ToArray();
        Accept(Command(m, 0x6D, 12, (byte)(map.Origin >> 16), (byte)(map.Origin >> 8), (byte)map.Origin), "watch");
        Check((m.Bus.Peek16(0x41FAA) << 14) + m.Bus.Peek16(0x41FA8) == address, $"watch {id} slot {slot}");
        Accept(Mutate(m, [..LiveOverlay.Load(id, 0), 255]), $"load {id}");
        Check(m.Bus.ExternalRam.AsSpan(0x1B90, map.Size).SequenceEqual(expected), $"slot {slot} load {id}");
        Pointer(m, map.Sites[0], address);
        expected[0] ^= 1;
        Accept(Mutate(m, LiveOverlay.Write(id, 0, expected.AsSpan(0, 2))), $"write {id}");
        Accept(Mutate(m, LiveOverlay.On(id, LiveOverlay.Crc32(expected))), $"activate {id}");
        Pointer(m, map.Sites[0], 0x41B90);
        Accept(Mutate(m, LiveOverlay.Off(id)), $"off {id}");
        Pointer(m, map.Sites[0], address);
        Accept(Mutate(m, LiveOverlay.Revert()), $"revert {id}");
    }
    int bank = 0x71410 + (slot - 2) * 32;
    int Effective(int offset) => slot == 1 || offset is 1 or 2 or 16 or 17 or 18 or 21 or 22 or 23
        ? 0x7132C + offset : bank + offset;
    for (int group = 0; group < 3; group++)
    {
        int id = 124 + group;
        var expected = Enumerable.Range(group * 8, 8).Select(offset => tagged[Effective(offset)]).ToArray();
        Accept(Mutate(m, [..LiveOverlay.Load(id, 1040), 255]), $"load group {id}");
        Check(m.Bus.Xram.AsSpan(0x6E0, 8).SequenceEqual(expected), $"group {id} slot {slot}");
        Accept(Mutate(m, LiveOverlay.Revert()), $"revert {id}");
    }
    foreach (var (site, offset) in new[] { (0x2C6C2,4), (0x3D43A,6), (0x2C6CC,12), (0x3D444,14), (0x2C6D6,19) })
    {
        Run(m, (uint)site + 0x80000, (uint)site + 0x80008);
        Check(m.Cpu.R(12) == tagged[Effective(offset)] && m.Cpu.R(13) == tagged[Effective(offset + 1)],
              $"feature read {site:X} slot {slot}");
    }
    int[] extra = [0x70BFD, 0x70BFF, 0x71344, 0x71346, 0x7132B, 0x7132A, 0x71343, 0x71345];
    foreach (var (site, reg, index) in new[] { (0x301FE,3,0), (0x58CEA,5,0), (0x58CFC,13,1), (0x444E2,13,2),
             (0x444D0,13,3), (0x445F6,13,4), (0x445F2,12,5), (0x444DE,12,6), (0x444CC,12,7) })
    {
        m.Cpu.SetR(reg, 0xCA00);
        Run(m, (uint)site + 0x80000, (uint)site + 0x80004);
        var original = slot == 1 ? extra[index] : bank + 24 + index;
        Check(m.Cpu.R(reg) == (tagged[original] | (reg < 6 ? 0xCA00 : 0)), $"scalar {site:X} slot {slot}");
    }
    Check(Get(m, 0x41FDE) == tagged[slot == 1 ? 0x70BFF : bank + 25], "limiter init");
}

// Check the real tick path, including cancellation and state that a bench
// command cannot exercise. In this block inputs are the decoded firmware bytes.
var menuRig = Boot(image);
Ticks(menuRig, 1);
Menu(menuRig);
Step(menuRig);
Ticks(menuRig, live ? 500 : 3000);
Check(Slot(menuRig) == 1 && Display(menuRig) == 0, "menu timeout applies no change");
if (live)
{
    menuRig.Bus.Poke16(0xFD18, 2);
    Menu(menuRig);
    Check(Display(menuRig) == 0, "cruise cancels the menu");
    menuRig.Bus.Poke16(0xFD18, 0);
    Menu(menuRig);
    Ticks(menuRig, 3, 6);
    Ticks(menuRig, 1);
    Check(Display(menuRig) == 3000, "short minus wraps preview from 1 to 3");
    Ticks(menuRig, 100, 4, pedal: 50);
    Check(Slot(menuRig) == 1 && Display(menuRig) == 3000, "hold at exact lift threshold");
    Ticks(menuRig, 1, pedal: 49);
    Check(Slot(menuRig) == 3 && Display(menuRig) == 0, "commit only below threshold");
    Menu(menuRig);
    Step(menuRig);
    Ticks(menuRig, 100, 2, pedal: 60);
    Ticks(menuRig, 500, pedal: 60);
    Ticks(menuRig, 1);
    Check(Slot(menuRig) == 3 && Display(menuRig) == 0, "waiting for lift times out");
}
else
{
    foreach (var (address, value) in new (uint, byte)[] { (0xE0E4, 1), (0x4007F, 2), (0x4047F, 1) })
    {
        Menu(menuRig);
        Step(menuRig);
        Put(menuRig, address, value);
        Confirm(menuRig);
        Check(Slot(menuRig) == 1 && menuRig.Bus.Peek16(0x41ABC) == 0, $"pedal cancelled at {address:X}");
        Put(menuRig, address, 0);
    }
    Menu(menuRig);
    Ticks(menuRig, 20, pedal: 59);
    Ticks(menuRig, 1);
    Check(Display(menuRig) == 1000, "sub-threshold pedal should not advance");
    Ticks(menuRig, 20, pedal: 60);
    Ticks(menuRig, 10, pedal: 16);
    Check(Display(menuRig) == 1000, "release threshold not yet crossed");
    Ticks(menuRig, 10, pedal: 15);
    Check(Display(menuRig) == 2000, "one advance per complete stroke");
    Ticks(menuRig, 4, brake: true);
    Ticks(menuRig, 1);
    Check(Slot(menuRig) == 1, "short brake did not confirm");
    Confirm(menuRig);
    Check(Slot(menuRig) == 2, "five brake ticks confirm");
}

var guarded = Boot(image);
Ticks(guarded, 1);
Accept(Command(guarded, 0x6D, 10, 1, 2, 3, 4), "legacy open allowed in slot 1");
Accept(Command(guarded, 0x6D, 12, 7, 0x73, 0x15), "watch before switch");
Check(guarded.Bus.Peek16(0x41FAA) == 0x1D, "watch registered");
foreach (var (address, value) in new (uint, byte)[]
{
    (0x41ABA, 1), (0xE6B8, 1), (0xE6C0, 2), (0xE6C8, 3), (0xE6D0, 1), (0xE6D8, 1),
    (0xE6DB, 0), (0x41FDF, 0x20), (0x41FDF, 0x80)
})
{
    byte previous = Get(guarded, address);
    Put(guarded, address, value);
    SelectNext(guarded);
    Check(Slot(guarded) == 1 && Display(guarded) == 0, $"menu interlock at {address:X} value {value:X}");
    Check(guarded.Bus.Peek16(0x41FAA) == 0x1D, "refusal preserves watch");
    Put(guarded, address, previous);
}
SelectNext(guarded);
Check(Slot(guarded) == 2 && guarded.Bus.Peek16(0x41FAA) == 0xFFFF &&
    guarded.Bus.Peek16(0x41FAE) == 0xFFFF, "successful switch clears watch and RAM alias");
Check(guarded.Bus.Peek16(0xE6B0) == 0 && guarded.Bus.Peek16(0xE6B4) == 0 &&
    guarded.Bus.Peek16(0xE6B6) == 0, "previous session invalidated before the next request");
guarded.Bus.Poke16(0x41AB8, 0xA503);
Ticks(guarded, 1);
Check(Slot(guarded) == 1, "unknown slot recovered to default");

// Exercise the parked-only request on all images. Normal builds must refuse it.
var rig = Boot(image);
Ticks(rig, 1);
Accept(Command(rig, 0x6D, 10, 1, 2, 3, 4, 1), "open rig");
bool Switch(byte slot) => Mutate(rig, [0x6D, 13, slot])[0] == 0xA0;
Check(!Switch(0) && !Switch(4) && !Switch(255), "out-of-range slot");
Check(Command(rig, 0x6D, 13, 2)[0] != 0xA0, "missing token/revision");
if (args[1] == "bench")
{
    foreach (var (address, value) in new (uint, byte)[] { (0xF900, 2), (0xE0E4, 1), (0x4007F, 2), (0x4047F, 1) })
    {
        Put(rig, address, value);
        Check(!Switch(2) && Slot(rig) == 1, $"unsafe bench selection {address:X}");
        Put(rig, address, 0);
    }
    Accept(Mutate(rig, [..LiveOverlay.Load(0, 0), 255]), "hold map");
    Check(!Switch(2) && Slot(rig) == 1, "loaded map holds slot");
    Accept(Mutate(rig, LiveOverlay.Revert()), "release map");
    Check(Switch(2) && Slot(rig) == 2, "bench slot 2");
    Check(!Switch(3) && Slot(rig) == 2, "stale session invalidated");
    Accept(Command(rig, 0x6D, 10, 5, 6, 7, 8, 2), "fresh open");
}
else Check(!Switch(2) && Slot(rig) == 1, "bench command present in regular build");
Console.WriteLine($"{args[1]} passed {checks} checks");
