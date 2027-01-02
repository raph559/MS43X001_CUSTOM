; HRT Performance R1.2 controls, adapted for FW04. See LICENSE-HRT.txt.
; 10 ms CAN task. Preserve R4/R5 and replay MOVB EFE7h, RL4. The preview
; changes only the outgoing tachometer field. Selection is a single word.
hrt_tick:
        MOVB    0EFE7h, RL4
        PUSH    0FF10h
        MOV     [-R0], R4
        MOV     [-R0], R5
        MOV     R4, HRT_SLOT
        SUB     R4, #0A500h
        CMP     R4, #2
        JMPR    ULE, ht_valid
        MOV     R4, #0A500h
        MOV     HRT_SLOT, R4
        JMPA    UC, ht_clear
ht_valid:
        IFDEF   FW07
        CALLA   UC, ht_show_tick
        CALLA   UC, ht_pedal_tick
        CALLA   UC, ht_banks
        JMPA    NZ, ht_clear            ; slot 1 only, and no menu
        JNB     0FDF8h.0, ht_menu_free
        JMPA    UC, ht_clear            ; launch control has the wheel's buttons
ht_menu_free:
        ENDIF
        IFDEF   HRT_LIVE
        INCLUDE "hrt_live.inc"
        ELSE
        INCLUDE "hrt_pedal.inc"
        ENDIF

; Changes to the pending slot only affect the preview.
ht_next:
        MOV     R4, HRT_PENDING
        ADD     R4, #1
        CMP     R4, #0A502h
        JMPR    ULE, ht_put
        MOV     R4, #0A500h
        JMPR    UC, ht_put
        IFDEF   HRT_LIVE
ht_previous:
        MOV     R4, HRT_PENDING
        SUB     R4, #1
        CMP     R4, #0A500h
        JMPR    UGE, ht_put
        MOV     R4, #0A502h
        ENDIF
ht_put:
        MOV     HRT_PENDING, R4
        JMPA    UC, ht_refresh
ht_open:
        MOV     R4, HRT_SLOT
        MOV     HRT_PENDING, R4
        MOV     R4, #1
        MOV     HRT_MENU, R4
ht_refresh:
        MOV     R4, #0
        MOV     HRT_HOLD, R4
        MOV     HRT_KEY, R4
        IFDEF   HRT_LIVE
        MOV     R4, 146Eh
        ELSE
        MOV     R4, 1402h
        ENDIF
        MOV     HRT_TIME, R4
        JMPA    UC, ht_done

; Interlock: a loaded, ready or active copy, an overflow chain or a confirmed
; limiter must be reverted explicitly. Never throw an edit away on a switch.
ht_commit:
        PUSH    0FF10h
        BCLR    0FF10h.11
        MOV     R4, HRT_BUSY
        CMP     R4, #0
        JMPR    NZ, ht_unlock
        MOV     R5, HRT_PENDING
        CALLA   UC, ht_change
ht_unlock:
        POP     0FF10h
ht_clear:
        MOV     R4, #0
        MOV     HRT_MENU, R4
        MOV     HRT_TIME, R4
        MOV     HRT_HOLD, R4
        MOV     HRT_KEY, R4
ht_done:
        MOV     R5, [R0+]
        MOV     R4, [R0+]
        POP     0FF10h
        RETS

hrt_tacho:
        PUSH    0FF10h
        MOV     R12, HRT_MENU
        CMP     R12, #0
        IFDEF   FW07
        JMPR    Z, ht_closed
        ELSE
        JMPR    Z, ht_rpm
        ENDIF
        CMP     R12, #3
        JMPR    UGT, ht_rpm
        MOV     R12, HRT_PENDING
ht_slot_rpm:
        CMP     R12, #0A500h
        JMPR    Z, ht_rpm1
        CMP     R12, #0A501h
        JMPR    Z, ht_rpm2
        CMP     R12, #0A502h
        JMPR    NZ, ht_rpm
        POP     0FF10h
        MOV     R12, 140Ch
        RETS
ht_rpm2:
        POP     0FF10h
        MOV     R12, 140Ah
        RETS
ht_rpm1:
        POP     0FF10h
        MOV     R12, 1408h
        RETS
ht_rpm:
        POP     0FF10h
        MOV     R12, 0E0E4h
        RETS
        IFDEF   FW07
ht_closed:
        MOV     R12, HRT_SHOW
        JMPR    Z, ht_rpm
        MOV     R12, HRT_SLOT
        JMPR    UC, ht_slot_rpm

; The key-on display ends with its time, or as soon as the engine turns. Uses R4.
ht_show_tick:
        MOV     R4, HRT_SHOW
        JMPR    Z, hst_done
        SUB     R4, #1
        MOV     HRT_SHOW, R4
        MOV     R4, 0E0E4h
        JMPR    Z, hst_done
        MOV     R4, #0
        MOV     HRT_SHOW, R4
hst_done:
        RET

; After a slot change the throttle and torque tables of the pedal stay on the slot before until nothing asks for
; torque: the stock pedal-released flag (pedal and cruise control) with no traction or gearbox intervention. So a
; change never moves the throttle under the driver's foot. With the engine stopped they follow at once. Uses R4, R5.
ht_pedal_tick:
        MOV     R4, HRT_SLOT
        CMP     R4, PEDAL_SLOT
        JMPR    Z, hpt_done
        MOVBZ   R5, F_STATE
        CMP     R5, #2
        JMPR    NZ, hpt_follow
        JNB     0FD44h.3, hpt_done
        MOVBZ   R5, 08023h              ; the stock torque arbitration: 2 traction control asks for more, 5 the gearbox
        CMP     R5, #2
        JMPR    Z, hpt_done
        CMP     R5, #5
        JMPR    Z, hpt_done
        MOVBZ   R5, 0FB58h
        JMPR    NZ, hpt_done
hpt_follow:
        MOV     PEDAL_SLOT, R4
hpt_done:
        RET

; Start-up: the stock load of the EEPROM record 37E, then the slot. The stock key-off writes the record's two bytes
; back every time. They switched on the second-CAN module that 0.4 fenced off, so nothing else uses them. The slot goes
; into the second byte; the first stays 0, so an original MS43X001 flashed later finds that flag off.
; Newer than the record: the slot itself after a key cycle without a reset, and its checked copy after a reset.
hrt_restore:
        CALLS   0Bh, 0F5F0h
        CALLA   UC, ht_banks
        JMPR    NZ, hrs_no_banks
        MOV     R4, HRT_SLOT
        SUB     R4, #0A500h
        CMP     R4, #2
        JMPR    ULE, hrs_set
        MOV     R4, SLOT_CHECK
        CPL     R4
        CMP     R4, SLOT_COPY
        JMPR    NZ, hrs_record
        SUB     R4, #0A500h
        CMP     R4, #2
        JMPR    ULE, hrs_set
hrs_record:
        MOV     R4, 1468h
        JMPR    Z, hrs_set              ; not kept: R4 = 0, slot 1
        MOVBZ   R4, SLOT_FLAG
        JMPR    NZ, hrs_first
        MOVBZ   R4, SLOT_KEPT
        SUB     R4, #0A1h
        CMP     R4, #2
        JMPR    ULE, hrs_set
hrs_first:
        MOV     R4, #0                  ; nothing kept yet, or an unreadable record
hrs_set:
        MOV     R5, R4
        ADD     R5, #0A500h
        CALLA   UC, hrs_store
        MOV     R4, 1466h
        MOV     HRT_SHOW, R4
        RETS
hrs_no_banks:
        MOV     R5, #0A500h
        CALLA   UC, hrs_store
        MOV     R4, #0                  ; the display's time and rpm are not there either
        MOV     HRT_SHOW, R4
        RETS

; Z = 1 when the calibration has the banks of slots 2 and 3 where this firmware reads them: the builder's stamp, H4SW and
; layout 2, at 0x71470. A calibration written on its own, of the original MS43X001 or of an earlier version, has erased
; flash there: no usable pedal, fuel or limit. Uses R4.
ht_banks:
        MOV     R4, 1470h
        CMP     R4, #3448h
        JMPR    NZ, hbk_done
        MOV     R4, 1472h
        CMP     R4, #5753h
        JMPR    NZ, hbk_done
        MOVB    RL4, 1474h
        CMPB    RL4, #2
hbk_done:
        RET

hrs_store:
        MOV     HRT_SLOT, R5
        MOV     PEDAL_SLOT, R5
; R5 = a slot word: into the record for the next key-off, and into the copy that outlives a reset before it. Uses R4.
ht_keep:
        MOV     SLOT_COPY, R5
        MOV     R4, R5
        CPL     R4
        MOV     SLOT_CHECK, R4
        MOV     R4, R5
        SUB     R4, #(0A500h-0A1h)
        MOVB    SLOT_KEPT, RL4
        MOV     R4, #0
        MOVB    SLOT_FLAG, RL4
        MOVB    LC_OFS, RL4             ; each slot has its own launch rpm
        RET
        ENDIF

; Caller holds the short critical section. R5 is the requested slot word.
; R4 returns zero only for an accepted change.
ht_change:
        IFDEF   FW07
        CMP     R5, #0A500h
        JMPR    ULT, ht_no_slot
        CMP     R5, #0A502h
        JMPR    UGT, ht_no_slot
        CMP     R5, HRT_SLOT
        JMPR    Z, ht_no_slot
        CALLA   UC, ht_fuel
        CMP     R4, #0
        JMPR    NZ, ht_fuel_held
        ELSE
        CMP     R5, #0A500h
        JMPR    ULT, ht_refuse
        CMP     R5, #0A502h
        JMPR    UGT, ht_refuse
        CMP     R5, HRT_SLOT
        JMPR    Z, ht_refuse
        ENDIF
        EXTP    #3, #1
        MOV     R4, W_MAGIC
        CMP     R4, #MAGIC
        JMPR    NZ, ht_empty
        EXTP    #3, #1
        MOVBZ   R4, W_DIR+35
        CMP     R4, #255
        JMPR    NZ, ht_refuse
        EXTP    #3, #1
        MOVBZ   R4, W_DIR
        JMPR    NZ, ht_refuse
        EXTP    #3, #1
        MOVBZ   R4, W_DIR+8
        JMPR    NZ, ht_refuse
        EXTP    #3, #1
        MOVBZ   R4, W_DIR+16
        JMPR    NZ, ht_refuse
        EXTP    #3, #1
        MOVBZ   R4, W_DIR+24
        JMPR    NZ, ht_refuse
        EXTP    #3, #1
        MOVBZ   R4, W_DIR+32
        JMPR    NZ, ht_refuse
        MOVBZ   R4, W_HARD+7
        AND     R4, #0A0h
        JMPR    NZ, ht_refuse
ht_empty:
        BCLR    W_ON
        BCLR    W_CP
        MOV     R4, #0FFFFh
        MOV     W_WPAGE, R4
        MOV     W_APAGE, R4
        MOV     R4, #0
        MOVB    W_KIND, RL4
        MOVB    W_COUNT, RL4
        EXTP    #3, #3
        MOV     W_SESSION, R4
        MOV     W_SESSION+2, R4
        MOV     W_MAGIC, R4             ; reload selected limiter on next frame
        MOV     HRT_SLOT, R5
        IFDEF   FW07
        CALLA   UC, ht_keep
        ENDIF
        MOV     R4, #0
        RET
ht_refuse:
        IFDEF   FW07
        MOV     R4, #7                  ; the DS2 reasons: 7 a live copy, 4 no such change
        RET
ht_no_slot:
        MOV     R4, #4
        RET
ht_fuel_held:
        MOV     R4, #16                 ; the other slot is for another fuel: stop the engine first
        RET

; R5 = a slot word. R4 = 0 when that slot has the active slot's four fuel substitutes, or when the change is free: with
; the engine stopped, or with a flex-fuel sensor fitted (c_conf_ff) and not failed (FDFA.2), as the stock code uses them.
ht_fuel:
        MOV     R4, 0E0E4h
        JMPR    Z, hf_free
        MOVBZ   R4, 0DF8h
        JMPR    Z, hf_compare
        JNB     0FDFAh.2, hf_free
hf_compare:
        MOV     [-R0], R2
        MOV     [-R0], R3
        MOV     R4, HRT_SLOT
        CALLA   UC, hf_place
        MOV     R3, R2
        MOV     R4, R5
        CALLA   UC, hf_place
        MOV     R4, [R2+]
        CMP     R4, [R3+]
        JMPR    NZ, hf_other
        MOV     R4, [R2]
        CMP     R4, [R3]
        JMPR    NZ, hf_other
        MOV     R3, [R0+]
        MOV     R2, [R0+]
hf_free:
        MOV     R4, #0
        RET
hf_other:
        MOV     R3, [R0+]
        MOV     R2, [R0+]
        MOV     R4, #1
        RET
; R4 = a slot word. R2 <- where its fuel substitutes start in page 1Ch.
hf_place:
        MOV     R2, #0A10h
        CMP     R4, #0A501h
        JMPR    NZ, hf_not_2
        MOV     R2, #HRT_FUEL_2
        RET
hf_not_2:
        CMP     R4, #0A502h
        JMPR    NZ, hf_placed
        MOV     R2, #HRT_FUEL_3
hf_placed:
        RET

; What holds the change to slot word R5 back. R4 = 18 when the calibration has no slot banks; 14 with the pedal at or above
; the switch threshold; 15 while cruise control holds a speed, launch control, no-lift shift, anti-lag, a pops window or a
; blip is active, or the limiter cuts; 17 with the engine at or above an rpm limit of that slot; else 0.
ht_ready:
        CALLA   UC, ht_banks
        JMPR    Z, hy_banks
        MOV     R4, #18
        RET
hy_banks:
        MOVBZ   R4, 0E0FFh
        CMP     R4, 146Ah
        JMPR    ULT, hy_pedal_up
        MOV     R4, #14
        RET
hy_pedal_up:
        MOV     R4, 0FDF8h
        AND     R4, #010Fh
        JMPR    NZ, hy_busy
        JB      0FD18h.2, hy_busy
        MOVBZ   R4, F_STATE
        CMP     R4, #2
        JMPR    NZ, hy_ready            ; the cut bits mean nothing with the engine stopped
        JB      0FD40h.8, hy_busy       ; the same bits that hold a change of the cut type (hard_refresh)
        JB      0FD9Ah.15, hy_busy
        JB      0FD50h.0, hy_busy
        JB      0FDACh.7, hy_busy
        JB      0FDACh.8, hy_busy
        JB      0FDACh.9, hy_busy
        CALLA   UC, ht_limit
        CMPB    RL4, 0807Fh
        JMPR    ULE, hy_rpm
hy_ready:
        MOV     R4, #0
        RET
hy_busy:
        MOV     R4, #15
        RET
hy_rpm:
        MOV     R4, #17                 ; the other slot would cut the engine at once
        RET

; R5 = a slot word. RL4 = the lower of that slot's soft and hard rpm limits in the gear the stock limiter uses, 32 rpm
; units. Slot 3's tables are 6 bytes behind slot 2's.
ht_limit:
        MOV     [-R0], R3
        MOVBZ   R3, 081ACh
        CMP     R3, #5
        JMPR    ULE, hlm_gear
        MOV     R3, #5
hlm_gear:
        CMP     R5, #0A501h
        JMPR    Z, hlm_bank
        CMP     R5, #0A502h
        JMPR    Z, hlm_third
        JB      0FD9Ch.0, hlm_automatic
        EXTP    #1Dh, #2
        MOVB    RL4, [R3+SOFT_MT_1]
        MOVB    RH4, [R3+HARD_MT_1]
        JMPR    UC, hlm_lower
hlm_automatic:
        EXTP    #1Dh, #2
        MOVB    RL4, [R3+SOFT_AT_1]
        MOVB    RH4, [R3+HARD_AT_1]
        JMPR    UC, hlm_lower
hlm_third:
        ADD     R3, #6
hlm_bank:
        JB      0FD9Ch.0, hlm_bank_automatic
        MOVB    RL4, [R3+SOFT_MT_2]
        MOVB    RH4, [R3+HARD_MT_2]
        JMPR    UC, hlm_lower
hlm_bank_automatic:
        MOVB    RL4, [R3+SOFT_AT_2]
        MOVB    RH4, [R3+HARD_AT_2]
hlm_lower:
        CMPB    RL4, RH4
        JMPR    ULE, hlm_done
        MOVB    RL4, RH4
hlm_done:
        MOV     R3, [R0+]
        RET

; 6D 0D from the app, in every switched build. The handler has checked the session and the revision. The engine may run,
; under the same conditions as the wheel. R4 = 0, or the reason.
hrt_app_select:
        PUSH    0FF10h
        BCLR    0FF10h.11
        MOV     R4, HRT_MENU
        JMPR    NZ, has_menu
        MOVBZ   R5, REQ_ARG
        ADD     R5, #0A4FFh
        CALLA   UC, ht_ready
        CMP     R4, #0
        JMPR    NZ, has_done
        CALLA   UC, ht_change
has_done:
        POP     0FF10h
        RETS
has_menu:
        MOV     R4, #15                 ; the driver is choosing a slot
        POP     0FF10h
        RETS
        ELSE
        MOV     R4, #1
        RET
        ENDIF

        IFDEF   HRT_BENCH
; Isolated fixture only. This entry is absent from both ordinary variants.
; A valid session and revision were checked by the 6D handler. Nothing
; persists in flash. Reject concurrent menu activity, movement and RPM.
hrt_bench_select:
        PUSH    0FF10h
        BCLR    0FF10h.11
        MOV     R4, HRT_MENU
        CMP     R4, #0
        JMPR    NZ, hb_bad
        MOVBZ   R4, F_STATE
        CMP     R4, #2
        JMPR    Z, hb_bad
        MOV     R4, 0E0E4h
        CMP     R4, #0
        JMPR    NZ, hb_bad
        MOVBZ   R4, 0807Fh
        CMP     R4, #2
        JMPR    UGE, hb_bad
        MOVBZ   R4, 0847Fh
        CMP     R4, #0
        JMPR    NZ, hb_bad
        MOVBZ   R5, REQ_ARG
        ADD     R5, #0A4FFh
        CALLA   UC, ht_change
        POP     0FF10h
        RETS
hb_bad:
        MOV     R4, #1
        POP     0FF10h
        RETS
        ENDIF
