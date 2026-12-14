; Firmware 0.4: the VE reader of V11 (live_overlay_ve.inc), with multi-size VE "zones".
; All three VE call sites have already resolved R12:R13 from the pointer vector.
; Preserve R6 (next pointer for a blend), the PSW and the stock reader's return address.
; A non-catalogue pointer always reaches the original word reader unchanged.
;
; Priority order: Full (143..150) > 8-slot (tier 3) > 6-slot (tier 2) > 4-slot (tier 1) > 2-slot (tier 0) > Flash.
; Zones occupy IDs 151..182 (4 contiguous tiers per VE: 2, 4, 6, 8 squares = 80, 144, 208, 272 bytes) and may live in
; either Pool A (page 10h) or Pool B (page 3). Each zone holds N*32 slot bytes followed by a 16-byte square index.
ZONE_FIRST      EQU     151

ve_reader:
        PUSH    0FF10h
        MOV     [-R0], R4
        CMP     R13, #1Fh
        JMPR    NZ, ve_stock
        MOV     R4, R12
        SUB     R4, #2E20h
        CMP     R4, #0E00h
        JMPR    UGT, ve_stock
        AND     R4, #01FFh
        JMPR    NZ, ve_stock
        EXTP    #3, #1
        MOV     R4, W_MAGIC
        CMP     R4, #MAGIC
        JMPR    NZ, ve_stock
        MOV     [-R0], R2
        MOV     [-R0], R3
        MOV     [-R0], R5
        MOV     R2, R12
        SUB     R2, #2E20h
        SHR     R2, #9
        ADD     R2, #143
        CALLA   UC, ve_present
        JMPR    Z, ve_zone_try
        CALLA   UC, word_address
        CMP     R4, #1Fh
        JMPR    Z, ve_zone_try
        MOV     R12, R3                 ; the full copy is live
        MOV     R13, R4
        JMPR    UC, ve_restore
ve_zone_try:
        SUB     R2, #143
        SHL     R2, #2
        ADD     R2, #ZONE_FIRST         ; zone_base = 151 + 4*(ve - 143)
        CALLA   UC, ve_zone_mask        ; R5 = 4-bit mask of allocated tiers; preserves R2, R6, R12, R13
        CMP     R5, #0
        JMPR    Z, ve_restore
        MOV     R4, #3
vzt_loop:
        MOV     R3, #1
        SHL     R3, R4
        AND     R3, R5
        JMPR    Z, vzt_next
        MOV     [-R0], R2
        MOV     [-R0], R4
        MOV     [-R0], R5
        ADD     R2, R4
        CALLA   UC, word_address        ; R3 = offset, R4 = page (1Fh if not On)
        CMP     R4, #1Fh
        JMPR    NZ, vzt_hit
        MOV     R5, [R0+]
        MOV     R4, [R0+]
        MOV     R2, [R0+]
vzt_next:
        SUB     R4, #1
        CMP     R4, #4
        JMPR    ULT, vzt_loop
ve_restore:
        MOV     R5, [R0+]
        MOV     R3, [R0+]
        MOV     R2, [R0+]
ve_stock:
        MOV     R4, [R0+]
        POP     0FF10h
        JMPS    0Dh, 00168h
vzt_hit:
        MOV     R5, [R0+2]              ; winning tier 0..3
        ADD     R0, #14                 ; drop mask, tier, zone_base and saved R5/R3/R2/R4
        POP     0FF10h
        JMPR    UC, ve_zone

; Sets R5 bits 0..3 for allocated zone tiers [R2..R2+3]. Preserves R2, R6, R12, R13; uses R3, R4.
ve_zone_mask:
        EXTP    #3, #1
        MOVBZ   R4, W_DIR+35
        CMP     R4, #255
        JMPR    Z, vzm_scan
        MOV     R4, R2
        SHR     R4, #3
        ADD     R4, #W_BITMAP
        EXTP    #3, #2
        MOVB    RL5, [R4+]
        MOVB    RH5, [R4]
        MOV     R4, R2
        AND     R4, #7
        SHR     R5, R4
        AND     R5, #0Fh
        RET
vzm_scan:
        MOV     R5, #0
        MOV     R4, #W_DIR
vzm_loop:
        EXTP    #3, #1
        MOV     R3, [R4]                ; RL3 = state, RH3 = ID
        CMPB    RL3, #ST_FREE
        JMPR    Z, vzm_next
        SUBB    RH3, RL2
        CMPB    RH3, #4
        JMPR    UGE, vzm_next
        MOVBZ   R3, RH3                 ; tier 0..3
        MOV     [-R0], R4
        MOV     R4, #1
        SHL     R4, R3
        OR      R5, R4
        MOV     R4, [R0+]
vzm_next:
        ADD     R4, #8
        CMP     R4, #(W_DIR+8*BASE_SLOTS)
        JMPR    ULT, vzm_loop
        RET

; Z set when ID R2 is not allocated, so the directory walk can be skipped: through the lookup index when there is one
; (as V11 does), else by the five base records. Keeps R2, R6; uses R4, R5.
ve_present:
        EXTP    #3, #1
        MOVBZ   R4, W_DIR+35
        CMP     R4, #255
        JMPR    Z, vp_scan
        MOV     [-R0], R6
        CALLA   UC, bitmap_bit
        EXTP    #3, #1
        MOVB    RL5, [R4]
        ANDB    RL5, RL6
        MOV     R6, [R0+]
        CMPB    RL5, #0
        RET
vp_scan:
        MOV     R4, #W_DIR
vp_loop:
        EXTP    #3, #1
        MOV     R5, [R4]                ; state, then catalogue ID
        CMPB    RH5, RL2
        JMPR    NZ, vp_next
        CMPB    RL5, #ST_FREE
        JMPR    NZ, vp_done             ; allocated: Z clear
vp_next:
        ADD     R4, #8
        CMP     R4, #(W_DIR+8*BASE_SLOTS)
        JMPR    ULT, vp_loop
        CMP     R4, R4                  ; absent: Z set
vp_done:
        RET

; The zone is live: R3 = RAM offset, R4 = RAM page (10h or 3), R5 = tier (0..3), R12:R13 = VE's flash address.
ve_zone:
        MOV     [-R0], R9
        MOV     [-R0], R11
        MOV     [-R0], R14
        MOV     R10, R3                 ; zone RAM base offset
        MOV     R11, R4                 ; zone RAM page (10h or 3)
        ADD     R5, #1
        ADD     R5, R5
        MOV     R14, R5                 ; R14 = slots (2, 4, 6 or 8)
        SHL     R5, #5
        ADD     R5, R10
        MOV     R9, R5                  ; R9 = index base (R10 + slots * 32)
        CALLA   UC, vz_watch
        MOVBZ   R3, 0FB6Bh
        MOVBZ   R5, 0FB6Dh
        MULU    R3, R5
        MOVBZ   R2, 0FB6Ch
        ADD     R2, 0FE0Eh              ; MDL: k = row * columns + column, as 0D:016C computes it
        SUB     R0, #8
        MOV     R4, R2
        CALLA   UC, vz_cell
        MOV     [R0], R4
        MOV     R4, R2
        ADD     R4, #1
        CALLA   UC, vz_cell
        MOV     [R0+2], R4
        MOV     R4, R2
        ADD     R4, R5
        CALLA   UC, vz_cell
        MOV     [R0+4], R4
        MOV     R4, R2
        ADD     R4, R5
        ADD     R4, #1
        CALLA   UC, vz_cell
        MOV     [R0+6], R4
vz_interpolate:
        MOV     R12, R0                 ; the 2x2 cells on the user stack, page 3
        MOV     R13, #3
        MOV     R5, #4                  ; their row stride
        CALLS   0Dh, 00180h             ; the stock interpolation; R4 = the value
        ADD     R0, #8
        MOV     R14, [R0+]
        MOV     R11, [R0+]
        MOV     R9, [R0+]
        MOV     R13, #1Fh               ; the VE's page, as the stock reader leaves it
        RETS

; R4 = a linear cell index of the VE; R9 = index base, R10 = zone RAM, R11 = zone page, R14 = slots, R12:R13 = flash.
; Returns R4 = its word. Cells at 256 and beyond are past the table: the flash, as stock reads them. Uses R3 and R15.
vz_cell:
        CMP     R4, #256
        JMPR    UGE, vz_flash
        MOV     R3, R4
        SHR     R3, #6
        SHL     R3, #2
        MOV     R15, R4
        SHR     R15, #2
        AND     R15, #3
        OR      R3, R15                 ; the square, 0..15
        ADD     R3, R9
        EXTP    R11, #1
        MOVB    RL3, [R3]
        MOVBZ   R15, RL3
        CMP     R15, R14
        JMPR    UGE, vz_flash           ; FFh or out-of-tier slot: the flash
        SHL     R15, #4                 ; the slot's first word
        MOV     R3, R4
        SHR     R3, #2
        AND     R3, #0Ch                ; (row & 3) * 4
        ADD     R15, R3
        MOV     R3, R4
        AND     R3, #3                  ; col & 3
        ADD     R15, R3
        ADD     R15, R15                ; words
        ADD     R15, R10
        EXTP    R11, #1
        MOV     R4, [R15]
        RET
vz_flash:
        MOV     R3, R4
        ADD     R3, R3
        ADD     R3, R12
        EXTP    R13, #1
        MOV     R4, [R3]
        RET

; The watch's hook at the word reader compares R12:R13 with the watched map's flash address; a zone read never reaches
; it with that address, so the same record is made here. Uses R3.
vz_watch:
        JNB     W_ON, vw_done
        CMP     R12, W_WOFF
        JMPR    NZ, vw_done
        CMP     R13, W_WPAGE
        JMPR    NZ, vw_done
        PUSH    0FF10h
        BCLR    0FF10h.11
        MOVBZ   R3, 0FB6Bh
        MOV     W_ROW, R3
        MOV     R3, 0E390h
        MOV     W_ROWF, R3
        MOVBZ   R3, 0FB6Ch
        MOV     W_COL, R3
        MOV     R3, 0E392h
        MOV     W_COLF, R3
        MOVB    RL3, 0FB6Dh
        MOVB    W_COLS, RL3
        MOVB    RL3, #1
        MOVB    W_KIND, RL3
        MOVB    RL3, W_COUNT
        ADDB    RL3, #1
        MOVB    W_COUNT, RL3
        POP     0FF10h
vw_done:
        RET
