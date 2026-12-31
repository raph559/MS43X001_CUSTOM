<div align="center">

# MS43X001 Custom

**MS43X001 with live tuning: change maps in the ECU while the engine runs, with no reflash.**

An add-on to [MS43X001](https://github.com/ms4x-net/MS43X-Custom-Firmware), the MS4X project's custom
firmware for the Siemens MS43 (BMW M54).<br>
It lets [MS43 Tuner](https://github.com/raph559/MS43_TUNER) send maps and settings to the ECU's RAM over the
K-line, and adds pops & bangs on lift-off and an automatic downshift blip.

[![License: GPL-3.0-only](https://img.shields.io/badge/license-GPL--3.0--only-blue.svg)](LICENSE)
[![Default: 0.7](https://img.shields.io/badge/firmware-0.7-orange.svg)](overlay)
[![Firmware: MS43X001](https://img.shields.io/badge/firmware-MS43X001%20(B22%2FB25%2FB30)-555.svg)](#compatibility)
[![Support on Ko-fi](https://img.shields.io/badge/Support%20on%20Ko--fi-343B45?logo=kofi&logoColor=FF5E5B)](https://ko-fi.com/raph559)

[What it adds](#what-it-adds) · [How it works](#how-it-works) · [Build your bin](#build-your-bin) · [Compatibility](#compatibility) · [Repository](#whats-in-this-repository) · [Buy me a coffee](#buy-me-a-coffee)

</div>

> [!NOTE]
> Keep a verified backup of your original bin, flash only if you have a working recovery method, and use the Fun features only on a closed road or a track.

## Choose a firmware version

**Firmware 0.7** is the default build. It requires MS43 Tuner 0.7 on Windows, Linux or Android. From `0.4` on, the firmware, app and emulator share version numbers.

| Build option | Catalogue | Live RAM | What it includes |
|---|---|---|---|
| **Default or `--version 0.7`** | 203 entries | 1,264 B | Every slot has its own pedal response, rev limits, cut type, fuel, pops, Auto-Blip and launch control. The slot in use is kept after key-off and can be changed from the app. Launch control can arm on the brake, and its rpm moves with the wheel's `+/-`. An earlier build updates with its settings |
| `--version 0.6.5` | 203 entries | 1,264 B | Auto-Blip follows falling CAN speed, fixed boost PWM per slot, corrected air accumulation during fuel cut and ambient pressure updates |
| `--version 0.6.1` | 202 entries | 1,264 B | **Full-load VANOS curves**, intake and exhaust, RON98 and E85, live on top of everything in 0.6 |
| `--version 0.6` | 198 entries | 1,264 B | **15 new live-tunable tables** (idle load compensation, ICV delete, torque management for 8HP/DCT/auto, tip-in & fast wall-film transients) on top of the three-slot map switch (`H4SW`, steering-wheel cruise `+/-` by default, `--map-switch pedal`, or `--map-switch none`), 1,264 B RAM and 4-tier sparse VE zones. |
| `--version 0.5` | 183 entries | 1,264 B | **Three-slot map switch** (`H4SW`, steering-wheel cruise `+/-` by default, or `--map-switch pedal` for brake + throttle) on top of 1,264 B RAM and 4-tier sparse VE zones. Integrates [HRT Performance's map switch](https://github.com/HRT-Bin/MS43-Map-Switch-Patcher) (`MIT`), contributed by [@IvanFogel](https://github.com/IvanFogel). |
| `--version 0.4` | 183 entries | 1,264 B | Reclaims 368 B dev-CAN RAM (Pool A `1,036` B + Pool B `228` B) and adds 4-tier sparse VE zones (`80 / 144 / 208 / 272` B), without map switching |
| `--version 11` | 151 entries | 896 B | Firmware 0.3 — adds full 16-bit `VE1..VE8` (one VE at a time) |
| `--version 10.5` | 143 entries | 896 B | Moves the five Fun settings groups into calibration (`0x71350`) |
| `--version 10.4` | 143 entries | 896 B | Original overlay, with Fun defaults in the program |

Start from an unpatched MS43X001 image with a full 512 KiB flash, or from a bin this builder made before. See [docs/map-switch.md](docs/map-switch.md) for three-slot controls, banks and XDF generation, and [docs/live-overlay-0.4.md](docs/live-overlay-0.4.md) for the 1,264 B RAM layout and VE zones.

## What it adds

| Feature | What it does |
|:---|:---|
| **Three-slot map switch** | Three calibrations in one bin. Change slot with the cruise `+/-` buttons (default), with the brake and throttle at a standstill (`--map-switch pedal`), or from MS43 Tuner. The tachometer shows the slot, and the ECU starts again in the one you left. [What each slot holds](docs/map-switch.md#what-each-slot-holds) |
| **Live maps** | Pick ignition, AFR target, VANOS (idle, part load and full load), VE, idle load compensation, ICV-delete throttle, torque management, wall-film transients and other maps (150+ of them, plus 4-tier sparse VE zones) in MS43 Tuner. The ECU copies them to RAM and reads them from there; your edits go over DS2 on the K-line. Switch between the edited and the flashed values at once to compare them. |
| **Live settings** | The rev limiter (rpm, hysteresis, fuel or ignition cut), and MS43X001's own launch control, no-lift shift and rolling anti-lag. Launch control can arm on the clutch or on the brake, on a manual or an automatic. |
| **Pops & bangs** | On lift-off in gear, holds off the overrun fuel cut for a set time with a late spark, a set AFR and a little throttle. Duration, angle, opening, AFR and the minimum rpm, coolant and speed are all settings. |
| **Downshift blip** | Automatic rev matching with a spark cap above the target. Fresh ASC1 vehicle speed lowers the target during braking. [Speed selection and signal loss](overlay/README.md#auto-blip-speed) |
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
- V10.4 preserves calibration values. V10.5, V11 and 0.4 also initialise 40 bytes of Fun settings in erased
  calibration space. Firmware 0.5 and later add two extra map-switch calibration banks and switch control settings (`0x71400..0x7219F`, and up to `0x7292F` in 0.7). All builds check the
  remaining calibration against the input, allowing checksum updates.

What V10.4 does, its protocol and how it was checked are in [docs/live-overlay-v10.md](docs/live-overlay-v10.md).

## Build your bin

You need Python 3.10 or later and [AS](http://john.ccac.rwth-aachen.de:8000/as/) (Alfred Arnold's Macro
Assembler, `asl` and `p2hex`). On Windows without a native AS, the build runs it in WSL.

```bash
git clone https://github.com/raph559/MS43X001_CUSTOM.git
cd MS43X001_CUSTOM/overlay

# Firmware 0.7 with steering-wheel map switching
python -I build_overlay.py path/to/your_ms43x001.bin --xdf path/to/MS43X001.xdf

# Firmware 0.7 with stationary brake + throttle pedal map switch (for cars without cruise buttons)
python -I build_overlay.py path/to/your_ms43x001.bin --map-switch pedal --xdf path/to/MS43X001.xdf

# Firmware 0.7 single-slot (no map switch)
python -I build_overlay.py path/to/your_ms43x001.bin --map-switch none

# Update a bin built by an earlier version: its maps, Fun settings and slots are kept
python -I build_overlay.py path/to/your_0_6_5.bin
```

This creates `your_ms43x001-live-overlay-v0_7.bin` (and a matching 3-slot `.xdf` when `--xdf` is passed) next to the original. Flash the result with MS4X
Flasher (full 512 KiB write), then open it in **MS43 Tuner 0.7**: the Live tuning and Fun tabs detect firmware `0.7` and track the active slot automatically. Older builds (`--version 0.6.5`, `0.6.1`, `0.6`, `0.5`, `0.4`, `11`, `10.5`, `10.4`) remain available; all options and checks are documented in [overlay/README.md](overlay/README.md).

The build refuses a bin whose program is not a supported MS43X001, one patched by another tool, and any write
outside the [allowed regions](overlay/README.md#what-the-build-changes).

## Compatibility

| Firmware | Status |
|:---|:---|
| MS43X001, October 2025 release, M54B22 / M54B25 / M54B30 | Supported when the program identity matches `32141e63…0d35` and all build checks pass |
| Other MS43X001 program identities | Rejected by the builder |
| Stock MS430069 family | Not supported |

Use the original calibration for your engine and market. The shared program was found in the E46 EU4 LHD B22, B25 and B30, E39 EU4 LHD B30 and E46 US B30 files.

V10.5 and later require erased bytes at `0x71350..0x71377` in an unpatched bin.

## What's in this repository

| Path | What |
|:---|:---|
| [`overlay/`](overlay) | **Build firmware 0.7 (default) or any earlier version.** Start here. |
| [`docs/`](docs) | Design, protocol, emulator and bench validation notes |

Earlier versions are in the git history.

## Related projects

This project is one of three that work together:

- [MS43 Tuner](https://github.com/raph559/MS43_TUNER): desktop app for Windows and Linux, CLI and Android APK — live logging, map editing, slot-aware live tuning, bin compare and road performance tests.
- [MS43 Emulator](https://github.com/raph559/MS43_EMULATOR): runs an MS43 bin from power-on on your PC, with an engine and a car around it, to test a bin before you flash it.

## Contributing

Reports from other cars are very welcome, and so is help supporting more MS43X001 variants; see
[CONTRIBUTING.md](CONTRIBUTING.md). Never attach a bin to an issue: give its firmware and SHA-256.

## Buy me a coffee

If the live-tuning overlay saved you a few reflashes while working on your BMW,
you can [buy me a coffee on Ko-fi](https://ko-fi.com/raph559). ☕

I work on these tools in my spare time. Your support helps cover spare ECUs, cables and other test equipment.

## License

GPL-3.0-only ([LICENSE](LICENSE)), as a modification of MS43X001 by the MS4X project
([MS43X-Custom-Firmware](https://github.com/ms4x-net/MS43X-Custom-Firmware), GPL-3.0). MS43X001 is built on
Siemens's MS430069 software, which is not part of this repository. No bin is published.
