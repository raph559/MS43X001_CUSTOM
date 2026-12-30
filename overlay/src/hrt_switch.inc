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

; Start-up: the stock load of the EEPROM record 37E, then the slot. The stock key-off writes the record's two bytes
; back every time. They switched on the second-CAN module that 0.4 fenced off, so nothing else uses them. The slot goes
; into the second byte; the first stays 0, so an original MS43X001 flashed later finds that flag off.
; A key cycle without a reset comes here with the slot still in RAM, which is newer than the record.
hrt_restore:
        CALLS   0Bh, 0F5F0h
        MOV     R4, HRT_SLOT
        SUB     R4, #0A500h
        CMP     R4, #2
        JMPR    ULE, hrs_set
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
        MOV     HRT_SLOT, R5
        CALLA   UC, ht_keep
        MOV     R4, 1466h
        MOV     HRT_SHOW, R4
        RETS

; R5 = a slot word: into the record for the next key-off. Uses R4.
ht_keep:
        MOV     R4, R5
        SUB     R4, #(0A500h-0A1h)
        MOVB    SLOT_KEPT, RL4
        MOV     R4, #0
        MOVB    SLOT_FLAG, RL4
        RET
        ENDIF

; Caller holds the short critical section. R5 is the requested slot word.
; R4 returns zero only for an accepted change.
ht_change:
        CMP     R5, #0A500h
        JMPR    ULT, ht_refuse
        CMP     R5, #0A502h
        JMPR    UGT, ht_refuse
        CMP     R5, HRT_SLOT
        JMPR    Z, ht_refuse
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
        MOV     R4, #1
        RET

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
