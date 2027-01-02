; MS43X001 live overlay. The builder selects V10.4, V10.5, V11 or Firmware 0.4.
; Copyright (C) 2026 raph559. GPL-3.0, as a modification of MS43X001 (MS4X project, GPL-3.0).
; V10.4..V11 XRAM: control 00E6B0..00E6DF; pool B (idle/intake) 00E6E0..00E7C3; revision 00E7C4..00E7C7;
; pool A (main/AFR/exhaust) 041D00..041F9B. FW 0.4 merges reclaimed second-CAN RAM into pool A 041B90..041F9B.
; Private request: 041FC0..041FD7; limiter: 041FD8..041FDF.
; The disabled service monitor must remain disabled. No flash programming occurs at runtime.
;
; This file holds the equates, the header, the flashed settings and the order of the parts; the code is in the
; live_overlay_*.inc files it includes (../README.md lists them). Their order fixes every address, so
; moving an INCLUDE changes the bin.

        CPU     80C167
        ASSUME  DPP0:1Ch, DPP1:3Bh, DPP2:10h, DPP3:3

        IFDEF   FW04
OVL_VERSION     EQU     11
        IFDEF   FW06
        IFDEF   FW061
        IFDEF   FW065
N_TABLES        EQU     203
        IFDEF   FW07
HEADER_VERSION  EQU     050Bh           ; protocol 11.5 / Firmware 0.7
MAGIC           EQU     0C0E0h
        ELSE
HEADER_VERSION  EQU     040Bh           ; protocol 11.4 / Firmware 0.6.5
MAGIC           EQU     0C0DFh
        ENDIF
        ELSE
N_TABLES        EQU     202
HEADER_VERSION  EQU     030Bh           ; the high byte is the minor (protocol 11.3 / Firmware 0.6.1)
MAGIC           EQU     0C0DEh
        ENDIF
        ELSE
N_TABLES        EQU     198
HEADER_VERSION  EQU     020Bh           ; the high byte is the minor (protocol 11.2 / Firmware 0.6)
MAGIC           EQU     0C0DDh
        ENDIF
W_BITMAP        EQU     0E7A8h          ; 28-byte allocation presence index, only with overflow records
BITMAP_BYTES    EQU     28
MAX_OVERFLOW    EQU     48
        ELSE
N_TABLES        EQU     183
HEADER_VERSION  EQU     010Bh           ; the high byte is the minor (protocol 11.1 / Firmware 0.4 & 0.5)
MAGIC           EQU     0C0DCh
W_BITMAP        EQU     0E7ACh          ; 24-byte allocation presence index, only with overflow records
BITMAP_BYTES    EQU     24
MAX_OVERFLOW    EQU     49
        ENDIF
COPY_BYTES      EQU     1268            ; logical end: pool A 0..1035, pool B 1040..1267
POOL_A          EQU     1B90h           ; pool A in page 10h: 041B90..041F9B
POOL_A_END      EQU     1036
POOL_B          EQU     1040            ; XRAM 00E6E0, as before
BUDGET          EQU     1264            ; 1036 + 228
OFFSET_SHIFT    EQU     3               ; directory data starts stored as offset / 8
OFFSET_MASK     EQU     7
CRC_SEG         EQU     0Ah             ; CRC tables moved to blank flash at 0A:DD70
        ELSE
        IFDEF   VE_MAPS
OVL_VERSION     EQU     11
N_TABLES        EQU     151
HEADER_VERSION  EQU     11
        ELSE
OVL_VERSION     EQU     10
N_TABLES        EQU     143
        IFDEF   CAL_DEFAULTS
HEADER_VERSION  EQU     050Ah
        ELSE
HEADER_VERSION  EQU     040Ah
        ENDIF
        ENDIF
MAGIC           EQU     0C0D0h + OVL_VERSION
W_BITMAP        EQU     0E7B0h          ; 20-byte allocation presence index, only with overflow records
BITMAP_BYTES    EQU     20
COPY_BYTES      EQU     932
POOL_A          EQU     1D00h
POOL_A_END      EQU     668
POOL_B          EQU     704
BUDGET          EQU     COPY_BYTES - 36
OFFSET_SHIFT    EQU     2
OFFSET_MASK     EQU     3
MAX_OVERFLOW    EQU     50
CRC_SEG         EQU     0Ch
        ENDIF
RICHER_ONLY     EQU     0

; control in XRAM, reached through EXTP #3
W_MAGIC         EQU     0E6B0h           ; MAGIC once the handler has initialised the window
W_SEEN          EQU     0E6B2h           ; E2A6 at the last 0x6D frame
W_DIR           EQU     0E6B8h           ; base records: state, ID, offset/step, control/link, CRC32
W_COPY          EQU     0E6E0h           ; control end, followed by idle ignition and intake cam
MOST_WRITE      EQU     112             ; data bytes in one write: its request is then 128 bytes, inside the firmware's 129
SILENCE         EQU     300             ; nominal 3 s of processed firmware ticks
W_SESSION       EQU     0E6B4h
W_REV           EQU     0E7C4h
W_PATCH         EQU     09FC0h
REQ_SESSION     EQU     0F6D1h
REQ_REV         EQU     0F6D5h
BASE_SLOTS      EQU     5
W_HARD          EQU     09FD8h
ST_FREE         EQU     0
ST_LOADED       EQU     1
ST_READY        EQU     2
ST_ON           EQU     3

; Firmware RAM addresses.
F_STATE         EQU     0F900h          ; byte: 2 = synchronised
F_MODE          EQU     0FD2Ch          ; bits 9-12: idle, part load, overrun, fuel cut
F_TICKS         EQU     0E2A6h          ; +1 every 10 ms in the main loop
REQ_LEN         EQU     0F6CEh          ; the request: 12h at F6CD, the length, the command, then F6D0 on
REQ_SUB         EQU     0F6D0h
REQ_ARG         EQU     0F6D9h
REP_LEN         EQU     0F74Eh          ; the reply: 12h at F74D, the length, the status, then the payload
REP_STATUS      EQU     0F74Fh
REP_DATA        EQU     0F750h

        IFDEF   FW07
; Firmware 0.7's launch rpm from the wheel, in the free block behind the map switch's state (041AB8..041AEB).
LC_OFS          EQU     09ACAh          ; byte: what the wheel added to the launch rpm, signed, 32 rpm units
LC_KEY          EQU     09ACBh          ; byte: the wheel key one tick ago
        ENDIF

        ORG     0CB544h

header: DB      "LTOV"                  ; the signature the app reads with DS2 command 06 at 0C:B544
        DW      HEADER_VERSION     ; the high byte is the minor
        DW      code_start & 0FFFFh
        DW      code_end & 0FFFFh
        DW      data_end & 0FFFFh
        DW      N_TABLES
        DW      MAGIC
        IFDEF   HRT
; HRT state is separate from both FW04 live pools. 041AB8..041AC5.
HRT_SLOT        EQU     09AB8h          ; aligned A500, A501, A502
HRT_BUSY        EQU     09ABAh          ; 6D handler owns the overlay
HRT_MENU        EQU     09ABCh          ; 0 idle, 1 wait release, 2 select, 3 wait lift
HRT_PENDING     EQU     09ABEh
HRT_HOLD        EQU     09AC0h
HRT_TIME        EQU     09AC2h
HRT_KEY         EQU     09AC4h
        IFDEF   FW07
PEDAL_SLOT      EQU     09AC6h          ; the slot the pedal tables follow, A500, A501 or A502
HRT_SHOW        EQU     09AC8h          ; 10 ms ticks left of the slot display at key-on
SLOT_FLAG       EQU     08492h          ; EEPROM record 37E, loaded at start-up and written at key-off: always 0
SLOT_KEPT       EQU     08493h          ; its second byte: A1h, A2h or A3h for slots 1 to 3
SLOT_COPY       EQU     0E7F8h          ; the slot word again, in XRAM behind the start-up memory test (E000..E7D7)
SLOT_CHECK      EQU     0E7FAh          ; its complement; the stock code names neither word
HRT_SELECT      EQU     1               ; 6D 0D changes the slot: in every switched build, or on the older bench ones
HRT_CUT         EQU     1               ; the cut type follows the slot
PEDAL_TABLES    EQU     1               ; the pedal tables, IDs 136, 137, 189 and 190, follow PEDAL_SLOT
FUN_SLOTS       EQU     1               ; the Fun groups, IDs 138 to 142, follow the slot
        ENDIF
        IFDEF   HRT_BENCH
HRT_SELECT      EQU     1
        ENDIF
        IFDEF   FW07
        DB      "H4SW", 2               ; layout 2: a second bank area behind layout 1's
        ELSE
        DB      "H4SW", 1
        ENDIF
        IFDEF   HRT_BENCH
        DB      082h                    ; isolated bench build, includes 6D/0D
        ELSE
        IFDEF   HRT_LIVE
        DB      2
        ELSE
        DB      1
        ENDIF
        ENDIF
        DW      HRT_SLOT
        ENDIF
code_start:

        INCLUDE "live_overlay_map_stubs.inc"

        INCLUDE "live_overlay_housekeeping.inc"

        INCLUDE "live_overlay_ds2.inc"

        INCLUDE "live_overlay_tables.inc"

        INCLUDE "live_overlay_patch_crc.inc"

; Everything up to code_end is code: the header gives the app that boundary.
        INCLUDE "live_overlay_limiter.inc"

        INCLUDE "live_overlay_feature_helpers.inc"
        INCLUDE "live_overlay_feature_stubs.inc"

        INCLUDE "live_overlay_word_stubs.inc"

        INCLUDE "live_overlay_pops.inc"

        IFDEF   VE_MAPS
        IFDEF   FW04
        INCLUDE "live_overlay_v04_ve.inc"
        IFDEF   FW06
        INCLUDE "live_overlay_v06_maps.inc"
        IFDEF   FW061
        INCLUDE "live_overlay_v061_maps.inc"
        ENDIF
        ENDIF
        IFDEF   FW07
        INCLUDE "live_overlay_v07.inc"
        ENDIF
        IFDEF   BENCH_LC_BRAKE
; Replace just the entry test. Never synthesize a clutch bit for NLS or other tasks.
lc_brake_entry:
        JNB     0FD2Eh.3, lc_brake_reject
        JNB     0FD2Eh.4, lc_brake_reject
        JMPS    0Bh, 0FD12h
lc_brake_reject:
        JMPS    0Bh, 0FD42h
        ENDIF
fence_rets:
        RETS                            ; the fenced second-CAN entries
        ELSE
        INCLUDE "live_overlay_ve.inc"
        ENDIF
        ENDIF
code_end:

        INCLUDE "live_overlay_catalogue.inc"

        IFNDEF  FW04
        INCLUDE "live_overlay_crc_table.inc"
        INCLUDE "live_overlay_crc_zero_powers.inc"
        ENDIF

        INCLUDE "live_overlay_watch.inc"
        INCLUDE "live_overlay_triggers.inc"
        INCLUDE "live_overlay_blip_groups.inc"
        INCLUDE "live_overlay_blip.inc"
        IFDEF   CAL_DEFAULTS
        IF      $ > 0CFFE6h
        ERROR   "the code overruns the program identity at 0C:FFE6"
        ENDIF
data_end:
        ORG     0F1350h
        ELSE
        IF      $ > 0CFF80h
        ERROR   "the code overruns the flashed settings at 0C:FF80"
        ENDIF

; The flashed pops settings: off, 4.0 s, -23.625 deg, a real AFR of 7.0 (70), 4,000 rpm, 70.5 deg C, 3.0 deg TPS, 20 km/h.
        ORG     0CFF80h
        ENDIF
pops_defaults:
        DB      000h, 028h, 000h, 046h, 07Dh, 09Eh, 01Eh, 014h
; 139 reserved up to 0.6.5. From 0.7 on what arms launch control (the clutch) and its rpm step on the wheel (off).
stab_defaults:
        DB      000h, 000h, 000h, 000h, 000h, 000h, 000h, 000h
; 140 downshift blip: off, braking or tap, 30 km/h, 5,984 rpm, 1.5 s, 30.0 and 5.0 deg TPS, +20.25 deg.
blip_defaults:
        DB      000h, 003h, 01Eh, 0BBh, 00Fh, 096h, 019h, 075h
; 141 its gears and tap: 5th-4th, 4th-3rd, 3rd-2nd on, 2nd-1st off; 9.8 deg PVS within 0.4 s; a 150 ms lead.
gears_defaults:
        DB      001h, 001h, 001h, 000h, 015h, 028h, 00Fh, 000h
; 142 its ratios, 0.5 rpm per km/h: 1st 113.0, 2nd 67.0, 3rd 44.5, 4th 33.5.
ratio_defaults:
        DB      0E2h, 086h, 059h, 043h, 000h, 000h, 000h, 000h

        IFNDEF  CAL_DEFAULTS
data_end:
        ENDIF

        INCLUDE "live_overlay_feature_hooks.inc"

        INCLUDE "live_overlay_hooks.inc"

        IFDEF   FW04
; The CRC tables, in flash that is blank in the unpatched image (read with EXTS #0Ah).
        ORG     0ADD70h
        INCLUDE "live_overlay_crc_table.inc"
        INCLUDE "live_overlay_crc_zero_powers.inc"
        IF      $ <> 0AE5F0h
        ERROR   "the CRC tables are not 2176 bytes"
        ENDIF

        INCLUDE "live_overlay_v04_patches.inc"
        IFDEF   HRT
        ORG     0AE5F0h
        INCLUDE "hrt_switch.inc"
        INCLUDE "hrt_overlay.inc"
        INCLUDE "hrt_readers.inc"       ; generated in temporary build directory
        ENDIF
        ENDIF
