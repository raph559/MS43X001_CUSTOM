; Firmware 0.6.1 (protocol 11.3) call-site adapters for IDs 198..201: the four full-load VANOS setpoint curves,
; direct 1D u8 curves via 0D:0262 (ip_cam_sp_{ron98,e85}_{in,ex}_fl__n, 16 bytes over ldpm_n_32, page 1Dh).
; The ECU reads them in place of the part-load maps above the load in id_maf_fl_ivvt__n.
;
; As v06_direct_022a does for the u16 curves: R12/R13 are changed only when they hold the ID's own flash address and
; its live copy is on. Every other register and PSW reach the reader as the stock call left them, and the reader is
; entered at its first instruction, where watch_rd1 records the watched map.

        IF      ($ & 1) <> 0
        ERROR   "live_overlay_v061_maps.inc must be word-aligned"
        ENDIF

v061_map198:
        PUSH    0FF10h
        MOV     [-R0], R2
        MOV     R2, #198
        JMPR    UC, v061_direct_0262
v061_map199:
        PUSH    0FF10h
        MOV     [-R0], R2
        MOV     R2, #199
        JMPR    UC, v061_direct_0262
v061_map200:
        PUSH    0FF10h
        MOV     [-R0], R2
        MOV     R2, #200
        JMPR    UC, v061_direct_0262
v061_map201:
        PUSH    0FF10h
        MOV     [-R0], R2
        MOV     R2, #201
v061_direct_0262:
        MOV     [-R0], R3
        MOV     [-R0], R4
        CALLA   UC, v06_may_be_live
        CMP     R4, #0
        JMPR    Z, v061_d0262_flash
        MOV     [-R0], R5
        MOV     R3, R2
        SHL     R3, #3
        ADD     R3, #(tables & 0FFFFh)
        EXTS    #0Ch, #2
        MOV     R4, [R3]
        MOV     R5, [R3+2]
        CMP     R12, R5
        JMPR    NZ, v061_d0262_pop5
        CMP     R13, R4
        JMPR    NZ, v061_d0262_pop5
        CALLA   UC, word_address
        MOV     R12, R3
        MOV     R13, R4
v061_d0262_pop5:
        MOV     R5, [R0+]
v061_d0262_flash:
        MOV     R4, [R0+]
        MOV     R3, [R0+]
        MOV     R2, [R0+]
        POP     0FF10h
        JMPS    0Dh, 00262h
