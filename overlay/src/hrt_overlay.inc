; Keep catalogue addresses canonical. Translate ROM addresses only when the
; reader or a DS2 copy needs them, leaving FW04 RAM precedence unchanged.
; R4 <- active slot 1..3. An uninitialised or invalid slot always means 1.
hrt_current:
        EXTP    #10h, #1
        MOV     R4, HRT_SLOT
        SUB     R4, #0A500h
        CMP     R4, #2
        JMPR    ULE, hrt_current_ok
        MOV     R4, #0
hrt_current_ok:
        ADD     R4, #1
        RETS

        IFDEF   FW07
; R3 is the byte offset in page 1Ch of a setting: 132C..1343 launch control, no-lift shift and anti-lag, 1350..1377 pops
; and the blip. R3 <- the active slot's. 1343 is the read-only neighbour in group 126. R5 scratch.
hrt_group:
        EXTP    #10h, #1
        MOV     R5, HRT_SLOT
        SUB     R5, #0A501h
        CMP     R5, #1
        JMPR    UGT, hg_return
        CMP     R3, #1343h
        JMPR    Z, hg_return
        CMP     R3, #1350h
        JMPR    UGE, hg_fun
        ADD     R3, #(HRT_GROUPS_2-132Ch)
        CMP     R5, #0
        JMPR    Z, hg_return
        ADD     R3, #(HRT_GROUPS_3-HRT_GROUPS_2)
        RETS
hg_fun:
        ADD     R3, #(HRT_FUN_2-1350h)
        CMP     R5, #0
        JMPR    Z, hg_return
        ADD     R3, #(HRT_FUN_3-HRT_FUN_2)
hg_return:
        RETS

        ELSE
; R3 is a 1C:132C..1343 byte offset. R5 scratch. Shared LC and RAL fields
; stay in their stock location. 1343 is the read-only neighbour in group 126.
hrt_group:
        CMP     R3, #132Ch
        JMPR    Z, hg_lookup
        CMP     R3, #132Fh
        JMPR    ULT, hg_return
        CMP     R3, #133Bh
        JMPR    ULE, hg_lookup
        CMP     R3, #133Fh
        JMPR    ULT, hg_return
        CMP     R3, #1340h
        JMPR    UGT, hg_return
hg_lookup:
        EXTP    #10h, #1
        MOV     R5, HRT_SLOT
        CMP     R5, #0A501h
        JMPR    Z, hg_second
        CMP     R5, #0A502h
        JMPR    NZ, hg_return
        ADD     R3, #20h
hg_second:
        ADD     R3, #(1410h-132Ch)
hg_return:
        RETS
        ENDIF

; DS2 load: R2 row, R11:R12 source, R14:R13 target. Only group loads
; need per-byte selection. Return zero length for those already copied.
hrt_load:
        CMP     R2, #124
        JMPR    ULT, hld_map
        IFDEF   FW07
        CMP     R2, #126
        JMPR    ULE, hld_group
        CMP     R2, #138
        JMPR    ULT, hld_map
        CMP     R2, #142
        JMPR    UGT, hld_map
hld_group:
        ELSE
        CMP     R2, #126
        JMPR    UGT, hld_map
        ENDIF
        MOV     [-R0], R3
hld_byte:
        MOV     R3, R12
        CALLS   0Ah, hrt_group & 0FFFFh
        EXTP    R11, #1
        MOVB    RL4, [R3]
        EXTP    R14, #1
        MOVB    [R13], RL4
        ADD     R12, #1
        ADD     R13, #1
        SUB     R10, #1
        JMPR    NZ, hld_byte
        MOV     R3, [R0+]
        RETS
hld_map:
        MOV     [-R0], R13
        MOV     R13, R11
        CALLS   0Ah, hrt_by_index & 0FFFFh
        MOV     R11, R13
        MOV     R13, [R0+]
        RETS

; Watch keeps the canonical catalogue index and an alias for the active RAM
; address. Compare unmodified reader inputs against the selected ROM copy.
hrt_watch:
        MOV     [-R0], R12
        MOV     [-R0], R13
        MOV     R12, R5
        MOV     R13, R4
        CALLS   0Ah, hrt_by_index & 0FFFFh
        MOV     R4, R13
        MOV     R5, R12
        MOV     R13, [R0+]
        MOV     R12, [R0+]
        RETS

        IFDEF   FW07
; R13:R12 <- the active slot's soft limits per gear, automatic or manual as the ECU is coded.
hrt_soft_limits:
        JB      0FD9Ch.0, hsl_automatic
        JMPA    UC, hrt_n_max_mt
hsl_automatic:
        JMPA    UC, hrt_n_max_at

; R2 = a table to load. R4 = 15 for a pedal table while the pedal still follows the slot before, else 0.
hrt_pedal_load:
        CMP     R2, #136
        JMPR    Z, hpl_table
        CMP     R2, #137
        JMPR    Z, hpl_table
        CMP     R2, #189
        JMPR    Z, hpl_table
        CMP     R2, #190
        JMPR    NZ, hpl_ready
hpl_table:
        MOV     R4, PEDAL_SLOT
        CMP     R4, HRT_SLOT
        JMPR    Z, hpl_ready
        MOV     R4, #15
        RETS
hpl_ready:
        MOV     R4, #0
        RETS
        ENDIF
