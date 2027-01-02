# Three-slot map switching (Firmware 0.5 and later)

**Firmware 0.5 and later** integrate [HRT Performance's three-slot map switch](https://github.com/HRT-Bin/MS43-Map-Switch-Patcher/tree/3e43e4c48a25e23f843ffe56e1fb5237918e9199)
on top of the [1,264 B live overlay and 4-tier sparse VE zones](live-overlay-0.4.md). The three slots start with identical values. Slot 1 uses
the donor. Slots 2 and 3 each have their own copies. Selecting a slot changes which values the ECU reads
without writing flash.

## What each slot holds

| | Firmware 0.5 to 0.6.5 | Firmware 0.7 |
|---|---|---|
| Ignition, AFR target, idle VANOS, boost, idle speed, overrun cut | per slot | per slot |
| Launch control, no-lift shift and rolling anti-lag | per slot, except seven shared settings | per slot |
| Pedal: throttle opening and torque request | shared | per slot |
| Rev limits per gear, manual and automatic, and the cut type | shared | per slot |
| Pops & bangs and Auto-Blip | shared | per slot |
| Fuel, for a car without a flex-fuel sensor | shared | per slot |
| VE, part-load and full-load VANOS, the rest of the calibration | shared | shared |
| Slot after key-off | slot 1 | the slot in use |

In numbers, 0.5 to 0.6.5 copy 18 tables and 24 one-byte constants per slot. Firmware 0.7 copies 26 tables and
76 constants.

## What firmware 0.7 changes

**The slot is kept.** The ECU starts again in the slot you left. At key-on, with the engine stopped, the
tachometer shows it for 1.5 seconds: 1,000, 2,000 or 3,000 rpm. The slot goes into an EEPROM record that the ECU
already writes at every key-off, about 11 seconds after the key. Until then a checked copy in the processor's own RAM
brings the slot back if the ECU resets. Only losing power before that write loses a change: the ECU then starts in the
slot of the last key-off. Two settings in the generated XDF change this: the length of the display (0 turns it off) and
whether the slot is kept after key-off.

**The app can change slot**, with either kind of controls and with the engine running. The ECU accepts the change
under the same conditions as the wheel: pedal under 23 %, no cut under way, cruise control not holding a speed, no
launch control, no-lift shift, anti-lag, pops or blip at that moment, and an engine speed below the rev limits of the
slot you ask for, in the gear in use. Without that last one the engine would be cut the moment the slot changes.

**The pedal never moves the throttle by itself.** After a change, the four pedal tables stay on the slot before
until you release the pedal and neither traction control nor the gearbox asks for torque. The other tables change at
once.

**The calibration has to come from the same firmware.** The program finds slots 2 and 3 in the banks its own builder
made. If you write a calibration on its own from an original MS43X001 or an earlier firmware, those places are erased
or laid out differently. The ECU checks the marker at `0x71470` at every start: without the right one it runs slot 1,
keeps the menu closed and refuses slots 2 and 3. Write the complete bin to get them back.

**Each slot can have its own fuel.** Without a flex-fuel sensor the ECU uses four constants for the ethanol share:
injection (`0x70A10`), ignition, boost and VANOS. In a slot, 0.0 in all four is petrol and 1.0 in all four is E85
(raw 128 and 160); anything above 1.0 goes past E85 and floods the engine. The ECU then uses its E85 tables too, so
check them before the first start. A change between two slots with different fuels is refused while the engine turns,
because the tank holds only one. With a working flex-fuel sensor the ECU measures the fuel, so nothing is refused. When
the sensor has failed the ECU goes back to the four constants, and so does this rule.

**Launch control can arm on the brake.** Group 139, byte 0, chooses the contact: 0 is the clutch, as before; 1 is the
brake, and both brake switches must agree. With the brake it also works on an ECU coded for an automatic gearbox, where
MS43X001 never started launch control. With the clutch as contact an automatic stays as it was. No-lift shift never runs
on an automatic. While launch control holds the engine, each press of `+` or `−` on the wheel moves its rpm by byte 1 of
the same group, in steps of 32 rpm; 0 turns this off. The rpm stays between 1,280 rpm and the soft limit of the lowest
gear, and returns to the slot's own value when the engine stops or the slot changes.

**An earlier build updates.** Give the builder a bin it made before, from V10.4 on. It puts the original program back,
checks it, builds 0.7 and keeps the calibration, the Fun settings, the switch settings and the three slots. What the
slots used to share starts equal to slot 1. The builder refuses a bin whose program has any other change.

## Build from the repository root

Use a supported 512 KiB MS43X001 bin and the [normal build tools](../overlay/README.md#build).
The builder integrates the readers and hooks in one pass. Do not apply a separate patcher to either image.

```sh
# Firmware 0.7 (default, with steering-wheel cruise +/- controls)
python -I overlay/build_overlay.py YOUR.bin --out live.bin

# Firmware 0.7 with stationary brake + accelerator pedal controls
python -I overlay/build_overlay.py YOUR.bin --map-switch pedal --out pedal.bin

# Isolated bench build of 0.6.5 (steering-wheel controls + diagnostic 6D 0D slot selector)
python -I overlay/build_overlay.py YOUR.bin --version 0.6.5 --bench-select --out bench.bin
```

`--version 0.7` is the default and includes steering-wheel (`live`) switching out of the box; pass
`--map-switch pedal` for cars without cruise buttons, or `--map-switch none` for a single-slot build.
`--bench-select` is for 0.4 to 0.6.5 on an isolated bench only; firmware 0.7 changes slot from the app in every
map-switch build.
Use `--version 0.6.5` or `0.6.1` for the previous releases. Passing `--version 0.6` builds the 198-table firmware with the same switch; `--version 0.5` builds the 183-table three-slot firmware; `--version 0.4` builds the single-slot 183-table firmware (`--version 0.4 --map-switch live|pedal` remains supported as an alias).
Add `--xdf BASE.xdf` to generate a matching definition beside the output, or also set `--xdf-out OUT.xdf`.
Supply your own MS4X MS43X001 512K XDF with base `0x70000`. Inputs and outputs must be separate files.

The generator retains the slot 1 titles and IDs. It copies axes and scaling for the additional slots
and adds a controls category for the selected mode. A missing or ambiguous definition, incompatible
size or occupied bank stops the build. Keep donor images and definitions local.

## Selection with default settings

The menu previews the pending slot on the outgoing tachometer field at 1,000, 2,000 or 3,000 RPM.
The engine speed used by the control logic stays unchanged. A timeout cancels the preview.

| Mode | Open | Preview and confirm |
|---|---|---|
| `pedal` | Stationary, engine stopped. Hold the brake for 5 seconds and release. | Press and release the accelerator once per step. Press the brake again to confirm. The menu times out after 30 seconds. |
| `live` | With cruise off, hold `+` for 2 seconds and release. | Tap `+` or `−` to step in either direction. Hold `+` for 1 second to confirm. The change waits for pedal position below the configured threshold and, from 0.7 on, for a cut or a launch feature to end and for the rpm to be below the new slot's limit. Cruise or a 5-second timeout cancels it. |
| `live --bench-select` | Same wheel logic, plus a diagnostic selector for fixtures without buttons. | Requires an idle menu, zero RPM, no engine sync, stationary inputs and an empty overlay. |

From 0.7 on the menu stays closed while launch control holds the engine, since the buttons then set its rpm.

Revert loaded or active edits before switching. A loaded copy, an overflow chain or a pending or
confirmed live limiter setting can block a change. A successful change clears the watch, invalidates
the old session and reloads the selected limiter on the next overlay request. Re-read the active slot
and open a fresh session before editing. A preview alone does none of this.

## Layout and client contract

The [layout](../overlay/map_switch.py) defines the exact addresses and shared fields. On Firmware `0.5`,
eight of the 18 switched tables have live hooks and ten switch in flash only (183 catalogue entries). On
Firmware `0.6`, `ip_dri_n_sp_is__tco` (ID 183) and `ip_dri_acin_n_sp_is__tco` (ID 185) also gain live hooks,
so ten of the 18 switched tables are live-tunable and eight switch in flash only (198 catalogue entries). Firmware
`0.6.1` keeps those ten and adds the four full-load VANOS curves (202 catalogue entries), shared by the three slots.
Firmware `0.6.5` adds live editing for `ip_bc_fixed_pwm__n` (ID 202), bringing the total to 11 live curves or maps
among the 18 switched tables. The existing 24-byte banks are at `0x7D994`, `0x720F8` and `0x72110` in the BIN.
All live-hooked switched tables keep the live RAM copy first in the lookup order; DS2 loads and watches use
the selected flash bank while the catalogue keeps its canonical addresses. Live RAM stays at 1,264 bytes.

| Location | Purpose |
|---|---|
| File `0x2E5F0..0x2FCE3` | Reserved erased program range after the 0.4 CRC tables. The builder checks every additional site against [write_list.json](../overlay/write_list.json). |
| File `0x71400..0x7219F` | Erased calibration range for settings, two scalar banks (`0x71410`, `0x71430`), a marker and paired table copies starting at `0x71480`. |
| File `0x721A0..0x7292F` (0.7) | Layout 2's additions: paired copies of the pedal tables (288, 32, 288 and 288 bytes), then of the automatic soft and hard limits and the manual hard and soft limits (6 bytes each), then two 48-byte banks at `0x728D0` and `0x72900`. Each bank holds the 40 bytes of groups 138 to 142, the four fuel constants, the cut type and 3 spare bytes. |
| File `0x71466` and `0x71468` (0.7) | Two words: the key-on display in 10 ms ticks (150, 0 for none) and whether the slot is kept after key-off (1 or 0). |
| File `0x4B554` and `0x71470` | Eight bytes each. ASCII `H4SW`, layout `01` (`02` from 0.7 on), mode `01` (pedal), `02` (live) or `82` (bench), followed by `B8 9A`. |
| RAM `0x41AB8..0x41AC5` (to `0x41ACB` in 0.7) | 14 or 20 bytes outside the live pools. The first little-endian word is `A500`, `A501` or `A502` for slots 1, 2 or 3. Invalid state falls back to slot 1. The word at `0x41AC6` names the slot the pedal tables follow. |
| EEPROM record `0x37E` (0.7) | The kept slot, `A1`, `A2` or `A3`, in its second byte. The first byte stays 0. |
| RAM `0xE7F8` and `0xE7FA` (0.7) | The slot word and its complement, behind the range the start-up memory test clears. Used after a reset when they agree. |

On Firmware `0.5`, the `LTOV` wire protocol is 11.1 (`C0DC` magic); on Firmware `0.6`, it is 11.2 (`C0DD` magic,
28-byte presence bitmap); on Firmware `0.6.1`, it is 11.3 (`C0DE` magic, the same bitmap). Firmware `0.6.5` uses 11.4 (`C0DF`, 203 entries) and firmware `0.7` uses 11.5 (`C0E0`, the same 203 entries). In every build the
`H4SW` marker moves the code start to `0C:B55C`. MS43 Tuner detects `H4SW` automatically on Firmware `0.5` and later, reads per-slot baselines and limiter hysteresis, binds `6D 0A` sessions
to the active slot, reloads automatically on slot switches, and routes Copy-to-Tune and Android calibration writes
to the active slot's bank. Earlier clients without `H4SW` support stay restricted to Slot 1 or reject the header.

- `6D 0A` accepts the usual four-byte nonzero session followed by a one-byte expected slot (1–3).
  The expected slot must match the current one. Omitting the slot requests slot 1 only.
- Firmware 0.7 implements `6D 0D` in every map-switch build, and earlier versions in mode `82` only. Send the current
  four-byte session, four-byte revision (both big-endian) and requested slot. An accepted change returns `A0` and
  the selected slot, and ends the session: open a new one with `6D 0A`. A stale request or a blocked change leaves the
  slot unchanged.
- From 0.7 on, a refused `6D 0D` answers `B1` and the reason: `04` no such slot or already active, `07` a live copy is
  loaded, `0E` the pedal is at or above the threshold, `0F` busy (a menu, cruise control, a launch feature, pops, a blip or a cut),
  `10` the other slot is for another fuel and the engine turns, `11` the engine is at or above an rpm limit of the other
  slot, `12` the calibration does not carry this firmware's slot banks.
- From 0.7 on, loading entry 136, 137, 189 or 190 answers `B1 0F` while the pedal still follows the slot before. Release
  the pedal and send it again.

## Reproduce the checks

Set `MS43_X001_BIN` to the donor, `MS43_X001_XDF` to the base definition and optionally `MS43_ASL_DIR`
to the assembler directory. Run `python -m unittest discover -s overlay -v`. Tests without fixtures
cover the layout, hook list and overlapping XDF storage. Fixture tests also check program identities,
donor preservation, checksums and cloned definitions.

The optional [switch tests](../overlay/simulation) use .NET 10 and a clean checkout of
[MS43_EMULATOR v0.4.0](https://github.com/raph559/MS43_EMULATOR/tree/v0.4.0).
Set `SimRoot` to its absolute path. They check layout 1: build the images with `--version 0.6.5` and the default settings.
Firmware 0.7's own tests are `OverlayFw07Tests` in [MS43 Emulator](https://github.com/raph559/MS43_EMULATOR#overlay-and-flash-tests).

```sh
dotnet build overlay/simulation/SwitchTests.csproj -c Release -p:SimRoot="$SimRoot"
runner=overlay/simulation/bin/Release/net10.0/SwitchTests.dll
for mode in pedal live bench; do dotnet "$runner" "$mode.bin" "$mode" || exit 1; done
dotnet "$runner" pedal.bin inputs
for mode in live bench; do
    dotnet "$runner" "$mode.bin" wheel || exit 1
    dotnet "$runner" "$mode.bin" wheel-running || exit 1
done
```

The direct calls give the banks distinct values in emulator memory and check reader addresses, RAM
precedence, watches and refusal paths. Whole-image runs exercise pedal inputs at key-on and decoded
wheel pulses at zero and 1,000 RPM in both directions, including cruise cancellation.

### Physical bench results

Both tests used one isolated 8 KiB M54B25 MS43 running the firmware 0.5 bench build
(`d2ead922a89752d3fe7229299b77a4b97b38444fc02c22d6604380fdbcbd8883`). They have not been repeated with
later firmware.
The three profiles were identical. Only the emulator exercised differing values across banks.

**Steering-wheel input at 0 RPM.** On 16 December 2026 an ESP32 sent simulated button pulses to
X60004 pin 27. With cruise off, three `NEXT` commands selected **1 → 2 → 3 → 1** and three `PREV`
commands selected **1 → 3 → 2 → 1**. Independent RAM reads confirmed all six previews and selections.
K-line carried only 893 reads and three status requests. The diagnostic selector was never invoked
during this test. The final check showed slot 1, the menu closed, no session and 1,264 bytes free.

Starting the signal after power-up left the decoded button at 0 with P1567 present on this unit.
Sending neutral frames through a full DME power cycle produced the released value 7. The wheel
fault records were clear while neutral frames were still running. See the
[circuit and startup procedure](https://github.com/IvanFogel/ms43-esp32-crank-sim/blob/ffdd9a150084e1b17b8d302896634d7132b168d8/docs/wheel-input.md)
and [six recorded changes](https://github.com/IvanFogel/ms43-esp32-crank-sim/blob/ffdd9a150084e1b17b8d302896634d7132b168d8/docs/wheel-results.csv).
No factory steering wheel, running engine or vehicle was tested.

**Separate diagnostic test.** The bench selector changed slots 1 → 2 → 3 → 1. Independent RAM
reads confirmed each change. At about 1,000 simulated RPM, one ignition byte in slot 2 changed
from 74 to 73 and back to 74. Reads of the full 320-byte table confirmed that flash stayed unchanged.

## Credits

The table selection, control scheme and thresholds come from
[HRT Performance](https://github.com/HRT-Bin/MS43-Map-Switch-Patcher). The original
[MIT notice](../overlay/LICENSE-HRT.txt) is retained. The XDFs named in that upstream notice belong to
the original patcher distribution. This repository supplies no XDF or ECU image.

The firmware integration, XDF generator, emulator switch tests and isolated 8 KiB bench validation
were contributed by [@IvanFogel](https://github.com/IvanFogel). The integration follows the project's
[GPL-3.0-only license](../LICENSE).
