# Three-slot map switching (Firmware 0.5 and later)

**Firmware 0.5, 0.6, 0.6.1 and 0.6.5** integrate [HRT Performance's three-slot map switch](https://github.com/HRT-Bin/MS43-Map-Switch-Patcher/tree/3e43e4c48a25e23f843ffe56e1fb5237918e9199)
on top of the [1,264 B live overlay and 4-tier sparse VE zones](live-overlay-0.4.md). The three slots start with identical values. Slot 1 uses
the donor. Slots 2 and 3 each get copies of 18 tables and 24 one-byte constants. VE tables and the
remaining calibration stay shared. Selecting a slot changes which values the ECU reads without writing
flash. The selection is held in RAM.

## Build from the repository root

Use a fresh, supported 512 KiB MS43X001 M54B25 donor and the [normal build tools](../overlay/README.md#build).
The builder integrates the readers and hooks in one pass. Do not apply a separate patcher to either image.

```sh
# Firmware 0.6.5 (default, with steering-wheel cruise +/- controls)
python -I overlay/build_overlay.py YOUR.bin --out live.bin

# Firmware 0.6.5 with stationary brake + accelerator pedal controls
python -I overlay/build_overlay.py YOUR.bin --map-switch pedal --out pedal.bin

# Isolated bench build (steering-wheel controls + diagnostic 6D 0D slot selector)
python -I overlay/build_overlay.py YOUR.bin --bench-select --out bench.bin
```

`--version 0.6.5` is the default and includes steering-wheel (`live`) switching out of the box; pass
`--map-switch pedal` for cars without cruise buttons, or `--map-switch none` for a single-slot build.
Keep `--bench-select` on an isolated bench only.
Use `--version 0.6.1` for the previous 202-entry catalogue. Passing `--version 0.6` builds the 198-table firmware with the same switch; `--version 0.5` builds the 183-table three-slot firmware; `--version 0.4` builds the single-slot 183-table firmware (`--version 0.4 --map-switch live|pedal` remains supported as an alias).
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
| `live` | With cruise off, hold `+` for 2 seconds and release. | Tap `+` or `−` to step in either direction. Hold `+` for 1 second to confirm. The change waits for pedal position below the configured threshold. Cruise or a 5-second timeout cancels it. |
| `live --bench-select` | Same wheel logic, plus a diagnostic selector for fixtures without buttons. | Requires an idle menu, zero RPM, no engine sync, stationary inputs and an empty overlay. |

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
| File `0x2E5F0..0x2FCE3` | Reserved erased program range after the 0.4 CRC tables. The builder checks 21 (`0.5`) or 19 (from `0.6` on) additional sites against [write_list.json](../overlay/write_list.json). |
| File `0x71400..0x7219F` | Erased calibration range for settings, two scalar banks, a marker and paired table copies starting at `0x71480`. |
| File `0x4B554` and `0x71470` | Eight bytes each. ASCII `H4SW`, layout `01`, mode `01` (pedal), `02` (live) or `82` (bench), followed by `B8 9A`. |
| RAM `0x41AB8..0x41AC5` | 14 bytes outside the live pools. The first little-endian word is `A500`, `A501` or `A502` for slots 1, 2 or 3. Invalid state falls back to slot 1. |

On Firmware `0.5`, the `LTOV` wire protocol is 11.1 (`C0DC` magic); on Firmware `0.6`, it is 11.2 (`C0DD` magic,
28-byte presence bitmap); on Firmware `0.6.1`, it is 11.3 (`C0DE` magic, the same bitmap). Firmware `0.6.5` uses 11.4 (`C0DF`, 203 entries). In every build the
`H4SW` marker moves the code start to `0C:B55C`. **MS43 Tuner 0.6.5** (Windows and Android) detects `H4SW`
automatically on Firmware `0.5` and later, reads per-slot baselines and limiter hysteresis, binds `6D 0A` sessions
to the active slot, reloads automatically on slot switches, and routes Copy-to-Tune and Android calibration writes
to the active slot's bank. Earlier clients without `H4SW` support stay restricted to Slot 1 or reject the header.

- `6D 0A` accepts the usual four-byte nonzero session followed by a one-byte expected slot (1–3).
  The expected slot must match the current one. Omitting the slot requests slot 1 only.
- Only mode `82` implements `6D 0D`. Send the current four-byte session, four-byte revision (both
  big-endian) and requested slot. An accepted change returns `A0` and the selected slot. A stale
  request or a blocked change leaves the slot unchanged.

## Reproduce the checks

Set `MS43_X001_BIN` to the donor, `MS43_X001_XDF` to the base definition and optionally `MS43_ASL_DIR`
to the assembler directory. Run `python -m unittest discover -s overlay -v`. Tests without fixtures
cover the layout, hook list and overlapping XDF storage. Fixture tests also check program identities,
donor preservation, checksums and cloned definitions.

The optional [switch tests](../overlay/simulation) use .NET 10 and a clean checkout of
[MS43_EMULATOR v0.4.0](https://github.com/raph559/MS43_EMULATOR/tree/v0.4.0).
Set `SimRoot` to its absolute path. Use the freshly built images above with the default settings.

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
firmware 0.6 or 0.6.1.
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
