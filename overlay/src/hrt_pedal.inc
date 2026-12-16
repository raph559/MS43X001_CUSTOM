; Stationary and engine off. Arm with both brake signals high, then release.
; One complete pedal stroke advances the preview. Five brake ticks confirm.
        MOVBZ   R4, 0847Fh
        CMP     R4, #0
        JMPA    NZ, ht_clear
        MOVBZ   R4, 0807Fh
        CMP     R4, #2
        JMPA    UGE, ht_clear
        MOV     R4, 0E0E4h
        CMP     R4, #0
        JMPA    NZ, ht_clear
        MOV     R4, HRT_MENU
        CMP     R4, #0
        JMPR    NZ, hp_active
        JNB     0FD2Eh.3, hp_abort
        JNB     0FD2Eh.4, hp_abort
        MOV     R4, HRT_HOLD
        ADD     R4, #1
        MOV     HRT_HOLD, R4
        CMP     R4, 1400h
        JMPA    UGE, ht_open
        JMPA    UC, ht_done
hp_abort:
        JMPA    UC, ht_clear
hp_active:
        MOV     R4, HRT_TIME
        CMP     R4, #1
        JMPR    ULE, hp_abort
        SUB     R4, #1
        MOV     HRT_TIME, R4
        MOV     R4, HRT_MENU
        CMP     R4, #2
        JMPR    Z, hp_choose
        JB      0FD2Eh.3, hp_done
        MOV     R4, #2
        MOV     HRT_MENU, R4
        JMPA    UC, ht_refresh
hp_choose:
        JNB     0FD2Eh.3, hp_pedal
        MOV     R4, HRT_HOLD
        ADD     R4, #1
        MOV     HRT_HOLD, R4
        CMP     R4, #5
        JMPA    UGE, ht_commit
hp_done:
        JMPA    UC, ht_done
hp_pedal:
        MOV     R4, #0
        MOV     HRT_HOLD, R4
        MOVBZ   R4, 0E0FFh
        CMP     R4, 1404h
        JMPR    ULT, hp_release
        MOV     R4, #1
        MOV     HRT_KEY, R4
        JMPR    UC, hp_done
hp_release:
        CMP     R4, 1406h
        JMPR    UGE, hp_done
        MOV     R4, HRT_KEY
        CMP     R4, #1
        JMPA    Z, ht_next
        JMPR    UC, hp_done
