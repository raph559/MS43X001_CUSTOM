using Ms43Sim.Core;

// Whole-image test for a learned steering wheel. Supply P7.4 edges, never
// decoded bytes or menu state. Timing follows the simulator's SteeringWheelLine.
static class WheelInputs
{
    // Eight-bit frame before the one-second toggle is ORed into the low bit.
    const byte Idle = 0xFE, Plus = 0xB6, Minus = 0xFC, Cruise = 0xDA;

    internal static void Run(string file, bool running)
    {
        var options = new MachineOptions { ExternalRamBytes = 8192 };
        var machine = Machine.Create(FlashImageBuilder.AsFlashedFull(FirmwareImage.Load(file)), options);
        machine.PowerOn();
        new CanPartners(machine.Scheduler, machine.Can.Deliver, () => true).Start();
        var clock = machine.Scheduler;
        if (running)
        {
            var shaft = new EngineShaft(clock, machine.Board, startAngle: 100.0);
            clock.Schedule(48_000_000, "simulated shaft start", () => shaft.SetSpeed(1000));
        }
        byte input = Idle;
        int frames = 0;
        var seen = new HashSet<int>();
        var transitions = new List<int>();
        int Slot() => machine.Bus.Peek16(0x41AB8) - 0xA500 + 1;
        int Menu() => machine.Bus.Peek16(0x41ABC);
        int Pending() => machine.Bus.Peek16(0x41ABE) - 0xA500 + 1;
        int Decoder() => machine.Bus.ExternalRam[0xB6];
        machine.OnInstruction(0xD5474, _ =>
        {
            seen.Add(Decoder());
            if (transitions.Count == 0 || transitions[^1] != Slot()) transitions.Add(Slot());
        });
        void Edge(ulong at, bool high) =>
            clock.Schedule(at, "wheel edge", () => machine.Board.Drive(7, 4, high));
        void Frame(ulong at) => clock.Schedule(at, "wheel frame", () =>
        {
            int value = input | (frames++ / 20 & 1);
            ulong t = at;
            for (int mask = 128; mask != 0; mask >>= 1)
            {
                Edge(t, true);
                t += (value & mask) == 0 ? 3960UL : 6648UL;
                Edge(t, false);
                t += 4800;
            }
            Edge(t, true);
            Edge(t + 252000, false);
            Frame(at + SteeringWheelLine.FramePeriod);
        });
        machine.Board.Drive(7, 4, false);
        Frame(clock.Now);
        void Feed(byte button, int milliseconds)
        {
            input = button;
            machine.Run((ulong)milliseconds * 24000);
        }
        void Require(bool ok, string step)
        {
            if (!ok) throw new InvalidDataException(
                $"{step}: decoder {Decoder()}, menu {Menu()}, preview {Pending()}, slot {Slot()}");
        }
        Feed(Idle, 4000);
        Require((machine.Bus.Peek16(0xFD9C) & 32) != 0 && Decoder() == 7, "idle was not learned");
        Require(Slot() == 1 && Menu() == 0, "startup");
        void CheckSpeed()
        {
            var rpm = machine.Bus.Peek16(0xE0E4);
            var sync = machine.Bus.Peek16(0xF900) & 255;
            Require(running ? sync == 2 && rpm is >= 998 and <= 1002 : rpm == 0, "test speed");
        }
        CheckSpeed();
        transitions.Clear();
        foreach (var direction in new[] { Plus, Minus })
        {
            for (int i = 0; i < 3; i++)
            {
                int old = Slot();
                int next = direction == Plus ? old % 3 + 1 : (old + 1) % 3 + 1;
                seen.Clear();
                Feed(Plus, 2400);
                Require(Menu() == 1 && seen.Contains(2) && seen.Contains(4), "opening hold");
                Feed(Idle, 800);
                Require(Decoder() == 7 && Menu() == 2 && Pending() == old, "release after opening");
                seen.Clear();
                Feed(direction, 300);
                Feed(Idle, 800);
                Require(seen.Contains(direction == Plus ? 2 : 3) && Decoder() == 7 &&
                    Pending() == next && Slot() == old && Menu() == 2, "one short press and release");
                Feed(Plus, 1300);
                Feed(Idle, 800);
                Require(Decoder() == 7 && Slot() == next && Menu() == 0, "confirmation");
                Feed(Idle, 4000);
                Require(Slot() == next && Menu() == 0, "stable selection");
                CheckSpeed();
                Console.WriteLine($"PASS wheel {(direction == Plus ? "+" : "-")} {old} -> {next}");
            }
        }
        Require(transitions.SequenceEqual(new[] { 1, 2, 3, 1, 3, 2, 1 }), "unexpected slot transition");
        Feed(Cruise, 400);
        Feed(Idle, 800);
        Require((machine.Bus.Peek16(0xFD18) & 2) != 0, "cruise on");
        Feed(Plus, 2400);
        Feed(Idle, 800);
        Require(Menu() == 0 && Slot() == 1, "cruise interlock");
        CheckSpeed();
        Console.WriteLine($"PASS steering sequence at {machine.Bus.Peek16(0xE0E4)} RPM with decoded idle 7 and cruise interlock");
    }
}
