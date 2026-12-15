# Live-tuning firmware 0.4

The source is [`overlay/src`](../overlay/src) and the build is [`overlay/build_overlay.py`](../overlay/build_overlay.py) (`--version 0.4`).

From `0.4` on, MS43 Tuner, the custom firmware and MS43 Emulator share one release number.

## Identification

The overlay starts at `0C:B544` (file `0x4B544`) with the header `LTOV`, version word `010Bh` (protocol `11`, minor `1`), `N_TABLES = 183` and magic `0C0DCh`. Existing `V10.4`, `V10.5` and `V11` (firmware `0.3`) builds keep their own headers and remain buildable.

## What changes in 0.4

- **1,264 B live RAM (`Pool A` + `Pool B`).** Reclaims 368 B of unused second-CAN driver RAM (`041B90..041CFF`) on 8 KiB ECUs, relocates the 28 active bytes (`041CE4..041CFF` -> `041B74..041B8F`, 46 operands) and fences off the second-CAN dispatcher entries (`37h..39h`, `FDEE.12`), after-run call and development start-up branch.
  - Pool A spans `041B90..041F9B` (`1,036` B, logical offsets `0..1035`).
  - Pool B spans `00E6E0..00E7C3` (`228` B, logical offsets `1040..1267`).
  - Directory data starts are stored as `offset / 8` (8-byte aligned), and the allocation bitmap expands to 24 bytes (`W_BITMAP = 0E7ACh`, capacity 192 entries) for overflow records (`<= 49`).
- **4-tier sparse VE zones (`IDs 151..182`).** Each of `VE1..VE8` gets four reserved tiers (`2, 4, 6, 8` edited `4x4` squares = `80, 144, 208, 272` B, packed tiles plus a 16-byte square index) usable in either Pool A or Pool B.
  - Lookup priority: `Full (143..150) > 8-slot > 6-slot > 4-slot > 2-slot > Flash`.
  - Untouched squares read straight from flash through the stock reader and interpolator (`0D:0180`), and live zone reads update the map watch counter (`W_COUNT`, `W_ROW`, `W_COL`).
  - Capacity examples: all 8 VEs at once in 2-square (`80` B) or 4-square (`144` B) zones, 3 VEs in 8-square (`272` B) zones, or 2 full 512 B VEs plus a 6-square (`208` B) zone in Pool B.
- **Relocated CRC-32 tables (`0A:DD70`).** The two constant CRC-32 lookup tables (`2,176` B) move into verified blank flash at `0A:DD70..0A:E5EF` (`file 0x2DD70..0x2E5EF`, read via `EXTS #0Ah`), freeing space in segment `0C` (`code 0C:B554..0C:E2C4`, `data_end 0C:F864`, `1,922` B free before the program identity at `0C:FFE6`). The build recomputes the program CRC-16 (`0C0000..0CF863`, `0A0000..0AFFFB`) and all five checksums.

## Validation status

- **Emulator ([MS43_EMULATOR](https://github.com/raph559/MS43_EMULATOR)):** 31/31 CPU checks across all four zone tiers in Pool A and Pool B, priority (`Full > 8 > 6 > 4 > 2 > Flash`), 8 simultaneous VEs, out-of-range slot fallback, fractional blends, watch counts and the dev-CAN fence, plus a full-load pull with two active 8-square zones (369 zone reads, identical queue state).
- **Physical 8 KiB bench MS43 by [@IvanFogel](https://github.com/IvanFogel) (2026-12-15, full 512 KiB flash, raw DS2 at 125 kbaud, simulated 60-2 crank at 1,000 RPM, stock VE values; also shared independent RAM audit findings):** confirmed pre-flash 8 KiB RAM and `0A:DD70` blank flash, full post-flash readback (`74c8bf86...`), relocated variables live at `041B74..041B8F` with clean Pool A, all 8 VEs `On` together (`8x80 B` and `8x144 B` with VE8 in Pool B), mixed `3x272 + 2x208 B` and `2x512 + 144 B`, live `80 -> 144 -> 208 -> 272 -> 512 B` growth, `B0 05` overlap refusal, Running gate, ~3 s watchdog timeout and `Revert`.
- **Vehicle:** tested on my car; wider validation across other engines and vehicles is still pending.
