# The live-tuning overlay (0.7 and earlier)

A small add-on to **MS43X001**, the MS4X project's custom firmware for the Siemens MS43. It lives in
MS43X001's free flash space and lets MS43 Tuner change maps and settings in the ECU's RAM over DS2 on
the K-line, with no reflash. Nothing you send survives a power cycle until you copy it into the bin
and flash it.

> [!NOTE]
> Keep your original bin, flash the overlay bin only if you can flash back, and use the Fun features
> only on a closed road or a track.

## What it adds

- **Three-slot map switch (0.5 and later):** three calibrations in one bin, switched with the steering-wheel cruise
  `+/-` buttons (default), with the brake and throttle at a standstill (`--map-switch pedal`) or, from 0.7 on, from
  MS43 Tuner. Firmware 0.6 and later also allow `--map-switch none` for a single-slot build.
  [What each slot holds](../docs/map-switch.md#what-each-slot-holds)
- **Live maps:** the ECU reads chosen maps (ignition, AFR target, VANOS, VE and more) from RAM, where the
  app writes them, and can switch between them and the flashed ones at once.
- **Live settings:** the rev limiter, and MS43X001's own launch control, no-lift shift and rolling
  anti-lag settings. From 0.7 on, launch control can arm on the brake and its rpm can follow the wheel's buttons.
- **Pops & bangs** on lift-off, with a real AFR target and the throttle held at its set opening.
- **A downshift blip:** an automatic rev-match on braking downshifts, with a spark cap above the target
  engine speed.
- **Switch triggers:** pops and the blip can follow cruise control armed, ASC off or A/C on.
- **A map watch:** the app's live cursor can show which map the firmware read last.

Every feature is off until you turn it on in the app.

## Auto-Blip speed

The wired speed can still reflect the start of a braking manoeuvre when the driver presses the clutch.
On cars with ASC1, Auto-Blip uses, from 0.6.5 on, the lower of that speed and the most recent vehicle speed
accepted by the ECU from [CAN 0x153](https://www.ms4x.net/wiki/CAN_Bus_ID_0x153_ASC1).
The minimum-speed check and the target use the same whole km/h value throughout each pass.
The gear ratios, rpm cap, pedal and brake conditions are unchanged. Auto-Blip still defaults to off.

The stock decoder at `0D:50E8` stores the speed in `86F4` at 128 units per km/h. Each accepted store
allows five 10 ms housekeeping passes, including passes with the clutch up. A speed fault, a rejected
speed or an expired sample blocks the blip and clears any active throttle addition. A blip interrupted
this way cannot restart during the same clutch press. Cars without an ASC1 partner keep the original
wired behaviour and its delay. The overlay leaves the CAN receive configuration and the speeds used
by other features unchanged.

## What the build changes

[`build_overlay.py`](build_overlay.py) takes **your own MS43X001 bin** and writes a patched copy next to
it. **Firmware `0.7` is the default.** The input is an unpatched bin, or one built here before.

- **A bin built before is updated.** [`previous_build.py`](previous_build.py) recognises V10.4 to 0.7 from the header,
  puts back the original bytes of every hook from the write list, erases the overlay's own areas and checks the
  program identity. The new build then gets the calibration, the Fun settings, the switch settings and the slots of the
  old one. It keeps the kind of controls unless you give `--map-switch`. Going back to an older version, or dropping
  slots 2 and 3, is refused.

- All builds write the overlay inside the erased block from `0x4B544` up to but excluding `0x4FFE6`.
  They check every hook against [the original bytes](write_list.json) and verify five checksums.
- V10.4 and V10.5 install 216 hooks. V11 and every later version add three VE lookup hooks, check the original pointer vector,
  and keep the VE data at `0x7EE20..0x7FE1F` intact. Entries 143 through 150 map to VE1 through VE8 in order.
- V10.5 and every later version require 40 erased bytes at `0x71350..0x71377` for the five Fun groups (138 through 142).
  The build stops if any byte is in use. V10.4 keeps those groups in the program.
- Firmware 0.4 and later add 50 checked program edits (46 RAM relocations from `041CE4..041CFF` to `041B74..041B8F`
  and 4 dev-CAN fences), reserve IDs `151..182` for 4-tier VE zones (`80/144/208/272` B), and place the
  2,176 B CRC-32 tables in erased flash at `0x2DD70..0x2E5EF` (`0A:DD70`).
- **Firmware 0.7** (default) makes the slots complete and keeps the slot after key-off. In a map-switch build it adds
  hooks on the four pedal tables, the rev limits of both gearboxes, the cut type and the four fuel constants, and
  reserves `0x721A0..0x7292F` for the new banks. Every build gets the launch control contact and wheel step (group 139),
  and the live rev limiter now also works on an ECU coded for an automatic gearbox. LTOV 11.5 keeps the 203 entries and
  the RAM layout of 0.6.5. [What firmware 0.7 changes](../docs/map-switch.md#what-firmware-07-changes)
- **Firmware 0.6.5** adds `ip_bc_fixed_pwm__n` (ID 202, twelve 16-bit cells) for fixed-duty boost control.
  The curve follows the active map-switch slot. LTOV 11.4 uses 203 entries and the same RAM layout as 0.6.1.
  The fuel-cut air counter now adds to its own previous value. The 100 ms task also resumes ambient pressure readings.
  Its optional `--bench-select --bench-lc-brake` variant is for an isolated bench only. It requires both brake
  switch inputs for launch entry. Its ordinary builds retain the clutch check.
- **Firmware 0.6.1** adds the four full-load VANOS setpoint curves (IDs `198..201`, 202 catalogue entries,
  same RAM and presence bitmap as 0.6): `ip_cam_sp_ron98_in_fl__n` (198), `ip_cam_sp_ron98_ex_fl__n` (199),
  `ip_cam_sp_e85_in_fl__n` (200) and `ip_cam_sp_e85_ex_fl__n` (201). The ECU reads them in place of the part-load maps
  above the load in `id_maf_fl_ivvt__n`. They are shared by the three map-switch slots.
- **Firmware 0.6** adds 15 new live-tunable tables (IDs `183..197`, 198 catalogue entries, 28-byte
  presence bitmap):
  - Idle / load compensation: `ip_dri_n_sp_is__tco` (183), `ip_isapwm_dri__tco` (184), `ip_dri_acin_n_sp_is__tco` (185),
    `ip_isapwm_acin__tco` (186), `ip_isapwm_dri_acin__tco` (187)
  - ICV delete: `ip_pvs_isa_isapwm__isapwm` (188)
  - Torque management (8HP/DCT/auto): `ip_tqi_pvs__n__pvs` (189), `ip_pvs_tqi__n__tqi` (190),
    `ip_iga_tqr__n__maf` (191), `ip_iga_tqr_amt__n__maf` (192)
  - Tip-in & fast wall-film transients: `ip_ti_pvs__pvs__n` (193), `ip_ti_pvs_cr_ae__n` (194),
    `ip_ti_pvs_cr_pur__n` (195), `ip_ti_cr_pos_fast_wf__n` (196), `ip_ti_cr_neg_fast_wf__n` (197)

  `ip_tqi_pvs__n__pvs` and `ip_pvs_tqi__n__tqi` set how the pedal becomes torque and throttle. The ECU and the
  app check where an edit goes, not its values, and a large change can trip the ECU's own torque monitoring.
  Start with small steps and the car stationary.
- **Three-slot map switching (`0.5` and later)** checks its own hook sites against the same write list and reserves erased space at `0x2E5F0..0x2FCE3` for switch code and `0x71400..0x7219F` for
  settings and the two additional calibration banks. See [Three-slot map switching](../docs/map-switch.md) for the
  bench-only flag and `--xdf` generation.
- Apart from those settings, map-switch banks and checksum words at `0x72FFC` and `0x73FE0`, calibration must match the input.
  The builder rejects unexpected writes and protects the boot block, validity tags and programming signature.

V11 supports one 512-byte VE table at a time in the 896-byte RAM budget. Firmware 0.4 expands live RAM to
1,264 B across Pool A (1,036 B) and Pool B (228 B) and adds multi-size VE zones so up to all 8 VEs (in 2-
or 4-square zones) or two full 512 B VEs plus a zone can run together. See
[docs/live-overlay-0.4.md](../docs/live-overlay-0.4.md) for emulator and bench test details.

The builder accepts the October 2025 MS43X001 program shared by the M54B22, M54B25 and M54B30 files
listed in [Compatibility](../README.md#compatibility). Use the file matching your engine and market.

## Build

You need Python 3.10 or later, and AS, Alfred Arnold's Macro Assembler
([asl and p2hex](http://john.ccac.rwth-aachen.de:8000/as/)), for the C167.

```bash
# Firmware 0.7 with steering-wheel map switching
python -I build_overlay.py YOUR.bin --xdf BASE.xdf

# Firmware 0.7 with stationary brake + throttle pedal switch
python -I build_overlay.py YOUR.bin --map-switch pedal --xdf BASE.xdf

# Firmware 0.7 single-slot (no map switch)
python -I build_overlay.py YOUR.bin --map-switch none

# Previous versions
python -I build_overlay.py YOUR.bin --version 0.6.5 --xdf BASE.xdf
python -I build_overlay.py YOUR.bin --version 0.6.1 --xdf BASE.xdf
python -I build_overlay.py YOUR.bin --version 0.6 --xdf BASE.xdf
python -I build_overlay.py YOUR.bin --version 0.5 --xdf BASE.xdf
python -I build_overlay.py YOUR.bin --version 0.4
python -I build_overlay.py YOUR.bin --version 11
python -I build_overlay.py YOUR.bin --version 10.5
python -I build_overlay.py YOUR.bin --version 10.4
```

- With `asl` on PATH it runs natively. Otherwise give its folder with `--asl-dir`; on Windows without a
  native AS, the build runs it in WSL (`--wsl`, default `Ubuntu-24.04`), and `--asl-dir` is a WSL path.
- `--out OUT.bin` names the result; the default is `YOUR-live-overlay-v0_7.bin` (or `-pedal.bin` / `-single.bin` with `--map-switch`).
- The build prints the result's program identity (SHA-256 of the program code, excluding calibration).
  Include the version and identity when reporting a problem.

Flash the result with MS4X Flasher (full 512 KiB write). **MS43 Tuner 0.7** detects firmware `0.7`
and its three-slot layout automatically on Windows, Linux and Android.

## Verification

Run `python -m unittest discover -s overlay -v` from the repository root. Set `MS43_X001_BIN` to an
unpatched, supported donor and optionally `MS43_ASL_DIR` to the assembler directory to exercise every
version and the switch variants. Set `MS43_X001_XDF` for the definition test. Tests use
temporary copies. The [switch tests](../docs/map-switch.md#reproduce-the-checks) exercise the assembled
firmware. To run the VE tests on the result, see
[MS43 Emulator](https://github.com/raph559/MS43_EMULATOR#build-and-test).

## The source

[`src/live_overlay.asm`](src/live_overlay.asm) is the only file the assembler is given. It holds the equates, the
header, the flashed settings and the order of the parts, and includes the section files next to it. It is C167
assembly for AS, written with physical addresses and the firmware's DPP assumptions. The order of the `INCLUDE`
lines fixes every address, so moving one changes the bin.

| File | What it holds |
|---|---|
| [`live_overlay_map_stubs.inc`](src/live_overlay_map_stubs.inc) | One stub per byte map, and the substitution of its live copy |
| [`live_overlay_housekeeping.inc`](src/live_overlay_housekeeping.inc) | The 10 ms task: the ticks of pops, the guard, the blip and the watch, and the switch-off |
| [`live_overlay_ds2.inc`](src/live_overlay_ds2.inc) | The DS2 `0x6D` handler and its commands (load, write, on, off, free, revert, status, patch) |
| [`live_overlay_tables.inc`](src/live_overlay_tables.inc) | The tables' state: the switch-off, the directory and its overflow records |
| [`live_overlay_patch_crc.inc`](src/live_overlay_patch_crc.inc) | The CRC a patch will give, from the CRC before it |
| [`live_overlay_limiter.inc`](src/live_overlay_limiter.inc) | The rev limiter per gear |
| [`live_overlay_feature_helpers.inc`](src/live_overlay_feature_helpers.inc) | The settings groups' addresses and validation |
| [`live_overlay_feature_stubs.inc`](src/live_overlay_feature_stubs.inc) | Launch control, no-lift shift and rolling anti-lag reads (generated) |
| [`live_overlay_word_stubs.inc`](src/live_overlay_word_stubs.inc) | The 16-bit maps' stubs (generated) |
| [`live_overlay_pops.inc`](src/live_overlay_pops.inc) | Pops on lift-off, the real AFR targets, and the spark and throttle hooks the blip shares |
| [`live_overlay_catalogue.inc`](src/live_overlay_catalogue.inc) | The catalogue: each table's flash page, offset, size and flags |
| [`live_overlay_crc_table.inc`](src/live_overlay_crc_table.inc) | CRC-32 lookup table (segment `0C`, or `0A:DD70` on `0.4`) |
| [`live_overlay_crc_zero_powers.inc`](src/live_overlay_crc_zero_powers.inc) | CRC advance matrices (generated) |
| [`live_overlay_watch.inc`](src/live_overlay_watch.inc) | The watched map |
| [`live_overlay_triggers.inc`](src/live_overlay_triggers.inc) | Switch triggers for launch control, no-lift shift and anti-lag |
| [`live_overlay_blip_groups.inc`](src/live_overlay_blip_groups.inc) | Groups 139 to 142: limits, reads and validation |
| [`live_overlay_blip.inc`](src/live_overlay_blip.inc) | The torque guard and the downshift blip |
| [`live_overlay_feature_hooks.inc`](src/live_overlay_feature_hooks.inc) | The patched sites of the LC, NLS and RAL reads (generated) |
| [`live_overlay_ve.inc`](src/live_overlay_ve.inc) | V11 16-bit VE lookup and watch support |
| [`live_overlay_v04_ve.inc`](src/live_overlay_v04_ve.inc) | Firmware 0.4+ 16-bit VE lookup with 4-tier sparse zones |
| [`live_overlay_v06_maps.inc`](src/live_overlay_v06_maps.inc) | Firmware 0.6 stubs and descriptor adapters for tables 183 to 197 |
| [`live_overlay_v061_maps.inc`](src/live_overlay_v061_maps.inc) | Firmware 0.6.1 adapters for the full-load VANOS curves 198 to 201 |
| [`live_overlay_v07.inc`](src/live_overlay_v07.inc) | Firmware 0.7's start-up hook, launch control contact and launch rpm from the wheel |
| [`live_overlay_hooks.inc`](src/live_overlay_hooks.inc) | Every other patched site in the firmware |
| [`live_overlay_v04_patches.inc`](src/live_overlay_v04_patches.inc) | Firmware 0.4+ RAM relocations and second-CAN fence sites |

Firmware 0.5 and later use [map_switch.py](map_switch.py) to generate `hrt_readers.inc` in a temporary
directory. [hrt_switch.inc](src/hrt_switch.inc) handles menu state and [hrt_overlay.inc](src/hrt_overlay.inc)
selects the flash data for the overlay. See the [HRT Performance notice](LICENSE-HRT.txt).

The files marked generated come from scripts in the author's lab; the rest is edited by hand.

## License

GPL-3.0, as a modification of MS43X001 (MS4X project,
[MS43X-Custom-Firmware](https://github.com/ms4x-net/MS43X-Custom-Firmware), GPL-3.0). MS43X001 is
built on Siemens's MS430069 software, which is not part of this repository. No bin is published. See [LICENSE](../LICENSE).
