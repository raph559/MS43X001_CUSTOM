using Ms43Sim.Core;

// Whole-image key-on run, including input conditioning, scheduler and stock CAN
// task. No CPU jumps, RAM injection or test trampoline in this scenario.
static class BenchInputs
{
    internal static void Run(string file)
    {
        var image = FlashImageBuilder.AsFlashedFull(FirmwareImage.Load(file));
        var options = new MachineOptions { ExternalRamBytes = 8192 };
        var machine = Machine.Create(image, options);
        machine.PowerOn();
        var partners = new CanPartners(machine.Scheduler, machine.Can.Deliver, () => true);
        partners.Start();
        int tick = 0;
        machine.OnInstruction(0xD5474, _ => tick++);
        var extra = new HashSet<(uint Pc, uint At)>();
        void RunFor(double seconds) => machine.Run((ulong)Math.Round(options.CpuHz * seconds));
        RunFor(2.5);
        // Watch all aliases of the 52-byte block after the RAM test.
        machine.Bus.DataWatch = (address, write) =>
        {
            if (write && (address & 0x1FFF) is >= 0x1AB8 and < 0x1AEC &&
                address is >= 0x40000 and < 0x80000 &&
                machine.Cpu.Address is < 0xAE5F0 or >= 0xAFCE4)
                extra.Add((machine.Cpu.Address, address));
        };
        var prior = tick;
        int Slot() => machine.Bus.Peek16(0x41AB8) - 0xA500 + 1;
        void Input(double seconds, double v1 = 0.75, bool brake = false)
        {
            var next = BoardInputs.KeyOnEngineStopped.WithAnalog(10, v1).WithAnalog(6, v1 / 2);
            var pins = new Dictionary<(int Port, int Bit), bool>(next.DigitalInputs)
                { [(3, 1)] = brake, [(3, 5)] = brake };
            machine.Board.SetInputs(next with { DigitalInputs = pins });
            RunFor(seconds);
            ushort Word(uint at) => machine.Bus.Peek16(at);
            Console.WriteLine($"{seconds:F2}s  {v1:F3} V / {v1/2:F3} V  ticks={tick-prior} brake={Word(0xFD2E) & 0x18:X2} pedal={Word(0xE0FE) * 0.0018310546875:F2}% speed={Word(0x4047E) >> 8} rpm={Word(0xE0E4)} menu={Word(0x41ABC)} preview={Word(0x41ABE):X4} slot={Slot()}");
            prior = tick;
        }
        Input(0.5);
        Input(5.3, brake: true);
        Input(0.4);
        foreach (var volts in new[] { 1.0, 1.6, 2.2, 2.8, 3.4, 3.8, 3.4, 2.8, 2.2, 1.6, 1.0, 0.75 })
            Input(0.25, volts);
        Input(0.4, brake: true);
        Input(0.4);
        foreach (var pair in extra) Console.WriteLine($"unexpected writer {pair.Pc:X6} at {pair.At:X6}");
        if (extra.Count != 0 || Slot() != 2 || tick == 0)
            throw new InvalidDataException("physical-input simulation did not confirm slot 2 cleanly");
        Console.WriteLine("key-on pedal scenario passed");
    }
}
