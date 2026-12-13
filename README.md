<div align="center">

# MS43X001 Custom

**MS43X001 with live tuning: change maps in the ECU while the engine runs, with no reflash.**

An add-on to [MS43X001](https://github.com/ms4x-net/MS43X-Custom-Firmware), the MS4X project's custom
firmware for the Siemens MS43 (BMW M54).<br>
It lets [MS43 Tuner](https://github.com/raph559/MS43_TUNER) send maps and settings to the ECU's RAM over the
K-line, and adds pops & bangs on lift-off and an automatic downshift blip.

[![License: GPL-3.0-only](https://img.shields.io/badge/license-GPL--3.0--only-blue.svg)](LICENSE)
[![Default: V10.4](https://img.shields.io/badge/overlay-V10.4-orange.svg)](overlay)
[![Firmware: MS43X001](https://img.shields.io/badge/firmware-MS43X001%20(M54B25)-555.svg)](#compatibility)
[![Support on Ko-fi](https://img.shields.io/badge/Support%20on%20Ko--fi-343B45?logo=kofi&logoColor=FF5E5B)](https://ko-fi.com/raph559)

[What it adds](#what-it-adds) · [How it works](#how-it-works) · [Build your bin](#build-your-bin) · [Compatibility](#compatibility) · [Repository](#whats-in-this-repository) · [Buy me a coffee](#buy-me-a-coffee)

</div>

> [!WARNING]
> Experimental firmware. V10.4 has run in [MS43_EMULATOR](https://github.com/raph559/MS43_EMULATOR), which
> executes the real MS43X001 code on scripted drives, and has also run in one E46 M54B25. Wider vehicle
> validation is still pending. Keep your original bin, flash a build only if you can flash it back, and use
> the Fun features only on a closed road or a track.

## Choose an overlay

For VE live tuning, use [MS43 Tuner v0.3.0-beta.1](https://github.com/raph559/MS43_TUNER/releases/tag/v0.3.0-beta.1)
and select `--version 11` when you build. The Windows v0.2.0 release only supports V10.4.

| Build option | Catalogue | Changes |
|---|---|---|
| Default or `--version 10.4` | 143 entries | Existing overlay, with Fun defaults in the program |
| `--version 10.5` | 143 entries | Moves the five Fun settings groups into calibration |
| `--version 11` | 151 entries | Adds VE1 through VE8 to V10.5, retaining 16-bit cells |

V10.5 and V11 are experimental. The V11 VE tests run on the emulator. Vehicle validation is pending.
With the reference M54B25 calibration, V11 passes all seven standard emulator drives. With one
modified calibration, the injector duty check failed under full load on V10.4, V10.5 and V11.
The same modified input passed without an overlay. This remains unresolved. Test your own combination.

Each 16 by 16 VE table takes 512 of the 896 available bytes. Switch off and free the active VE table before
loading another. Other maps can also occupy that space. Use a matching build of MS43 Tuner.

## What it adds

| Feature | What it does |
|:---|:---|
| **Live maps** | Pick ignition, AFR target, VANOS, load and other maps (135 of them) in MS43 Tuner. The ECU copies them to RAM and reads them from there; your edits go over DS2 on the K-line. Switch between the edited and the flashed values at once to compare them. |
| **Live settings** | The rev limiter (rpm, hysteresis, fuel or ignition cut), and MS43X001's own launch control, no-lift shift and rolling anti-lag. |
| **Pops & bangs** | On lift-off in gear, holds off the overrun fuel cut for a set time with a late spark, a set AFR and a little throttle. Duration, angle, opening, AFR and the minimum rpm, coolant and speed are all settings. |
| **Downshift blip** | An automatic rev-match on braking downshifts, chosen per gear: the ECU opens the throttle toward the lower gear's rpm, with a spark cap above the target. |
| **Switch triggers** | Pops, the blip and the launch features can follow a switch in the car: cruise control armed, ASC off or A/C on. |
| **Map watch** | The ECU reports the exact cell it read in the map on the app's screen, for the app's live cursor. |

Everything is off until you turn it on in the app, and nothing you send survives a power cycle until you copy it
into the bin and flash it.

## How it works

<p align="center">
  <img src="docs/assets/how-it-works.svg" width="100%" alt="How it works: MS43X001's code jumps at the hook sites to the overlay in its free flash block, which reads each map's live copy in RAM; your tune stays unchanged, and MS43 Tuner sends checked edits over DS2 on the K-line">
</p>

- The overlay lives in flash space MS43X001 leaves erased. At each place the firmware reads a supported map, a
  hook jumps to the overlay, which reads the live copy in RAM when it is switched on and the flashed one otherwise.
- The app talks to it with one DS2 command. Every write is checked (session, revision, CRC-32, value limits) before
  the ECU uses it, and if the app goes silent the ECU goes back to the flashed values.
- V10.4 preserves calibration values. V10.5 and V11 also initialise 40 bytes of Fun settings in erased
  calibration space. All builds check the remaining calibration against the input, allowing checksum updates.

What V10.4 does, its protocol and how it was checked are in [docs/live-overlay-v10.md](docs/live-overlay-v10.md).

## Build your bin

You need Python 3.10 or later and [AS](http://john.ccac.rwth-aachen.de:8000/as/) (Alfred Arnold's Macro
Assembler, `asl` and `p2hex`). On Windows without a native AS, the build runs it in WSL.

```bash
git clone https://github.com/raph559/MS43X001_CUSTOM.git
cd MS43X001_CUSTOM/overlay
python -I build_overlay.py path/to/your_ms43x001.bin --version 11
```

This example creates `your_ms43x001-live-overlay-v11.bin` next to the original. Omitting `--version` builds V10.4. Flash the result with MS4X
Flasher, then open it in MS43 Tuner: the Live tuning and Fun tabs find the overlay. The options and every check
the build makes are in [overlay/README.md](overlay/README.md).

The build refuses a bin whose program is not a supported MS43X001, a bin that is already patched, and any write
outside the [allowed regions](overlay/README.md#what-the-build-changes).

## Compatibility

| Firmware | Status |
|:---|:---|
| MS43X001, October 2025 release, M54B25 | Supported (program identity `32141e63…0d35`) |
| Other MS43X001 variants (B22, B30, other releases) | Refused until their program is checked: the hooks would land on the wrong code |
| Stock MS430069 family | Not supported |

V10.5 and V11 require erased bytes at `0x71350..0x71377`. Start from the unpatched donor for every build.

## What's in this repository

| Path | What |
|:---|:---|
| [`overlay/`](overlay) | **Build V10.4, V10.5 or V11.** Start here. |
| [`docs/`](docs) | What V10.4 does, its protocol and how it was checked |

Earlier versions are in the git history.

## Related projects

This project is one of three that work together:

- [MS43 Tuner](https://github.com/raph559/MS43_TUNER): the Windows app and command-line tool: live logging, map editing, live tuning, bin compare and road performance tests.
- [MS43 Emulator](https://github.com/raph559/MS43_EMULATOR): runs an MS43 bin from power-on on your PC, with an engine and a car around it, to test a bin before you flash it.

## Contributing

Reports from other cars are very welcome, and so is help supporting more MS43X001 variants; see
[CONTRIBUTING.md](CONTRIBUTING.md). Never attach a bin to an issue: give its firmware and SHA-256.

## Buy me a coffee

If the live-tuning overlay saved you a few reflashes while working on your BMW,
you can [buy me a coffee on Ko-fi](https://ko-fi.com/raph559). ☕

I work on these tools in my spare time. Your support helps cover spare ECUs, cables and other test equipment.
All three MS43 projects are free and open source.

## License

GPL-3.0-only ([LICENSE](LICENSE)), as a modification of MS43X001 by the MS4X project
([MS43X-Custom-Firmware](https://github.com/ms4x-net/MS43X-Custom-Firmware), GPL-3.0). MS43X001 is built on
Siemens's MS430069 software, which is not part of this repository. No bin is published.
