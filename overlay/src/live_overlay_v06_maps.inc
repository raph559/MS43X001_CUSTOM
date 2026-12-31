; Firmware 0.6 (protocol 11.2) call-site adapters for IDs 183..197:
;   - 183..188: direct 1D u16 curves via 0D:022A (5 Drive/A/C idle curves + ICV-delete pedal/ISAPWM curve)
;               (under HRT, 183 and 185 also route canonical flash reads through hrt_word183/hrt_word185)
;   - 189:      2D u16 descriptor map via 0D:0B4A (ip_tqi_pvs__n__pvs, desc 0x6C122 / 4122h)
;   - 190:      2D u16 descriptor map via 0D:0888 (ip_pvs_tqi__n__tqi, desc 0x6C01E / 401Eh)
;   - 191..193: 2D u8 descriptor maps via 0D:05B2 (ip_iga_tqr__n__maf, ip_iga_tqr_amt__n__maf, ip_ti_pvs__pvs__n)
;   - 194..197: 1D u8 descriptor curves via 0D:06D6 (tip-in / fast wall-film decay curves)
;
; All descriptor adapters unpack identically to stock, substitute only R10/R12 via word_address,
; preserve post-unpack PSW, and enter at V9's watch_ds1/3/5/9 hooks so both flash and live reads
; update the live cursor.

        IF      ($ & 1) <> 0
        ERROR   "live_overlay_v06_maps.inc must be word-aligned"
        ENDIF

; Expected DPP1 descriptor pointers for IDs 189..197 (9 words, indexed by (id - 189) * 2).
v06_descs:
        DW      04122h                  ; 189 ip_tqi_pvs__n__pvs          (0x6C122)
        DW      0401Eh                  ; 190 ip_pvs_tqi__n__tqi          (0x6C01E)
        DW      0409Eh                  ; 191 ip_iga_tqr__n__maf          (0x6C09E)
        DW      0414Eh                  ; 192 ip_iga_tqr_amt__n__maf      (0x6C14E)
        DW      04F08h                  ; 193 ip_ti_pvs__pvs__n           (0x6CF08)
        DW      04F00h                  ; 194 ip_ti_pvs_cr_ae__n          (0x6CF00)
        DW      04EECh                  ; 195 ip_ti_pvs_cr_pur__n         (0x6CEEC)
        DW      04F1Ch                  ; 196 ip_ti_cr_pos_fast_wf__n     (0x6CF1C)
        DW      04F14h                  ; 197 ip_ti_cr_neg_fast_wf__n     (0x6CF14)

; v06_may_be_live: R2 = catalogue ID. Returns R4 = 1 when runtime magic matches and either
; no overflow records exist or the ID's bit in W_BITMAP is set; else R4 = 0. Preserves R2; uses R3, R4.
v06_may_be_live:
        EXTP    #3, #1
        MOV     R4, W_MAGIC
        CMP     R4, #MAGIC
        JMPR    NZ, v06_mbl_no
        EXTP    #3, #1
        MOVBZ   R4, W_DIR+35
        CMP     R4, #255
        JMPR    Z, v06_mbl_yes
        MOV     R3, R2
        SHR     R3, #3
        ADD     R3, #W_BITMAP
        EXTP    #3, #1
        MOVB    RL4, [R3]
        MOVBZ   R4, RL4
        MOV     R3, R2
        AND     R3, #7
        SHR     R4, R3
        AND     R4, #1
        RET
v06_mbl_yes:
        MOV     R4, #1
        RET
v06_mbl_no:
        MOV     R4, #0
        RET

; v06_desc_resolve: R2 = catalogue ID (189..197), R12 = incoming DPP1 descriptor pointer.
; Returns R3 = data offset, R4 = data page (non-zero) when active and R12 matches v06_descs[R2-189];
; returns R4 = 0 to take the original stock helper untouched. Preserves R2, R12, R13, R14.
v06_desc_resolve:
        CALLA   UC, v06_may_be_live
        CMP     R4, #0
        JMPR    Z, v06_dr_no
        MOV     R3, R2
        SUB     R3, #189
        SHL     R3, #1
        ADD     R3, #(v06_descs & 0FFFFh)
        EXTS    #0Ch, #1
        MOV     R4, [R3]
        CMP     R12, R4
        JMPR    NZ, v06_dr_no
        CALLA   UC, word_address
        IFDEF   PEDAL_TABLES
        CMP     R4, #1Dh
        JMPR    UGE, v06_dr_no          ; its copy is off
        ENDIF
        RET
v06_dr_no:
        IFDEF   PEDAL_TABLES
; 189 and 190 from flash: the slot the pedal follows, R4 = 0 for slot 1 and for every other descriptor.
        CMP     R2, #189
        JMPR    Z, v06_dr_189
        CMP     R2, #190
        JMPR    NZ, v06_dr_stock
        CMP     R12, #0401Eh
        JMPR    NZ, v06_dr_stock
        CALLS   0Ah, hrt_desc190 & 0FFFFh
        RET
v06_dr_189:
        CMP     R12, #04122h
        JMPR    NZ, v06_dr_stock
        CALLS   0Ah, hrt_desc189 & 0FFFFh
        RET
v06_dr_stock:
        ENDIF
        MOV     R4, #0
        RET

; Direct 0D:022A curves (IDs 183..188): check incoming R12/R13 against tables[id], then substitute.
        IFDEF   FW065
v065_map202:
        PUSH    0FF10h
        MOV     [-R0], R2
        MOV     R2, #202
        JMPR    UC, v06_direct_022a
        ENDIF
v06_map183:
        PUSH    0FF10h
        MOV     [-R0], R2
        MOV     R2, #183
        JMPR    UC, v06_direct_022a
v06_map184:
        PUSH    0FF10h
        MOV     [-R0], R2
        MOV     R2, #184
        JMPR    UC, v06_direct_022a
v06_map185:
        PUSH    0FF10h
        MOV     [-R0], R2
        MOV     R2, #185
        JMPR    UC, v06_direct_022a
v06_map186:
        PUSH    0FF10h
        MOV     [-R0], R2
        MOV     R2, #186
        JMPR    UC, v06_direct_022a
v06_map187:
        PUSH    0FF10h
        MOV     [-R0], R2
        MOV     R2, #187
        JMPR    UC, v06_direct_022a
v06_map188:
        PUSH    0FF10h
        MOV     [-R0], R2
        MOV     R2, #188
v06_direct_022a:
        MOV     [-R0], R3
        MOV     [-R0], R4
        CALLA   UC, v06_may_be_live
        CMP     R4, #0
        JMPR    Z, v06_d022a_flash
        MOV     [-R0], R5
        MOV     R3, R2
        SHL     R3, #3
        ADD     R3, #(tables & 0FFFFh)
        EXTS    #0Ch, #2
        MOV     R4, [R3]
        MOV     R5, [R3+2]
        CMP     R12, R5
        JMPR    NZ, v06_d022a_pop5
        CMP     R13, R4
        JMPR    NZ, v06_d022a_pop5
        CALLA   UC, word_address
        MOV     R12, R3
        MOV     R13, R4
v06_d022a_pop5:
        MOV     R5, [R0+]
v06_d022a_flash:
        MOV     R4, [R0+]
        MOV     R3, [R0+]
        IFDEF   HRT
        IFDEF   FW065
        CMP     R2, #202
        JMPR    NZ, v06_d022a_hrt183
        CALLS   0Ah, hrt_word202 & 0FFFFh
        JMPR    UC, v06_d022a_hrt_done
v06_d022a_hrt183:
        ENDIF
        CMP     R2, #183
        JMPR    NZ, v06_d022a_hrt185
        CALLS   0Ah, hrt_word183 & 0FFFFh
        JMPR    UC, v06_d022a_hrt_done
v06_d022a_hrt185:
        CMP     R2, #185
        JMPR    NZ, v06_d022a_hrt_done
        CALLS   0Ah, hrt_word185 & 0FFFFh
v06_d022a_hrt_done:
        ENDIF
        MOV     R2, [R0+]
        POP     0FF10h
        JMPS    0Dh, 0022Ah

; 2D u16 descriptor map via 0D:0B4A (ID 189: ip_tqi_pvs__n__pvs).
v06_map189:
        PUSH    0FF10h
        MOV     [-R0], R2
        MOV     R2, #189
        MOV     [-R0], R3
        MOV     [-R0], R4
        CALLA   UC, v06_desc_resolve
        CMP     R4, #0
        JMPR    Z, v06_d0b4a_flash
        POP     0FF10h
        MOV     R10, R3
        MOV     R2, [R12+4]
        MOV     R3, [R12+8]
        MOV     R5, [R12+6]
        MOV     R11, [R12+10]
        MOV     R12, [R12+2]
        PUSH    0FF10h
        MOV     R12, R4
        MOV     R4, [R0+]
        ADD     R0, #4
        POP     0FF10h
        JMPS    0Dh, 00B60h
v06_d0b4a_flash:
        MOV     R4, [R0+]
        MOV     R3, [R0+]
        MOV     R2, [R0+]
        POP     0FF10h
        JMPS    0Dh, 00B4Ah

; 2D u16 descriptor map via 0D:0888 (ID 190: ip_pvs_tqi__n__tqi).
v06_map190:
        PUSH    0FF10h
        MOV     [-R0], R2
        MOV     R2, #190
        MOV     [-R0], R3
        MOV     [-R0], R4
        CALLA   UC, v06_desc_resolve
        CMP     R4, #0
        JMPR    Z, v06_d0888_flash
        POP     0FF10h
        MOV     R10, R3
        MOV     R2, [R12+4]
        MOV     R3, [R12+8]
        MOV     R5, [R12+6]
        MOV     R11, [R12+10]
        MOV     R12, [R12+2]
        PUSH    0FF10h
        MOV     R12, R4
        MOV     R4, [R0+]
        ADD     R0, #4
        POP     0FF10h
        JMPS    0Dh, 0089Eh
v06_d0888_flash:
        MOV     R4, [R0+]
        MOV     R3, [R0+]
        MOV     R2, [R0+]
        POP     0FF10h
        JMPS    0Dh, 00888h

; 2D u8 descriptor maps via 0D:05B2 (IDs 191..193).
v06_map191:
        PUSH    0FF10h
        MOV     [-R0], R2
        MOV     R2, #191
        JMPR    UC, v06_desc_05b2
v06_map192:
        PUSH    0FF10h
        MOV     [-R0], R2
        MOV     R2, #192
        JMPR    UC, v06_desc_05b2
v06_map193:
        PUSH    0FF10h
        MOV     [-R0], R2
        MOV     R2, #193
v06_desc_05b2:
        MOV     [-R0], R3
        MOV     [-R0], R4
        CALLA   UC, v06_desc_resolve
        CMP     R4, #0
        JMPR    Z, v06_d05b2_flash
        POP     0FF10h
        MOV     R10, R3
        MOV     R2, [R12+4]
        MOV     R3, [R12+8]
        MOV     R5, [R12+6]
        MOV     R11, [R12+10]
        MOV     R12, [R12+2]
        PUSH    0FF10h
        MOV     R12, R4
        MOV     R4, [R0+]
        ADD     R0, #4
        POP     0FF10h
        JMPS    0Dh, 005C8h
v06_d05b2_flash:
        MOV     R4, [R0+]
        MOV     R3, [R0+]
        MOV     R2, [R0+]
        POP     0FF10h
        JMPS    0Dh, 005B2h

; 1D u8 descriptor curves via 0D:06D6 (IDs 194..197).
v06_map194:
        PUSH    0FF10h
        MOV     [-R0], R2
        MOV     R2, #194
        JMPR    UC, v06_desc_06d6
v06_map195:
        PUSH    0FF10h
        MOV     [-R0], R2
        MOV     R2, #195
        JMPR    UC, v06_desc_06d6
v06_map196:
        PUSH    0FF10h
        MOV     [-R0], R2
        MOV     R2, #196
        JMPR    UC, v06_desc_06d6
v06_map197:
        PUSH    0FF10h
        MOV     [-R0], R2
        MOV     R2, #197
v06_desc_06d6:
        MOV     [-R0], R3
        MOV     [-R0], R4
        CALLA   UC, v06_desc_resolve
        CMP     R4, #0
        JMPR    Z, v06_d06d6_flash
        POP     0FF10h
        MOV     R10, R3
        MOV     R2, [R12+4]
        MOV     R5, [R12+6]
        MOV     R12, [R12+2]
        PUSH    0FF10h
        MOV     R12, R4
        MOV     R4, [R0+]
        MOV     R3, [R0+]
        ADD     R0, #2
        POP     0FF10h
        JMPS    0Dh, 006E4h
v06_d06d6_flash:
        MOV     R4, [R0+]
        MOV     R3, [R0+]
        MOV     R2, [R0+]
        POP     0FF10h
        JMPS    0Dh, 006D6h
