; Cruise OFF. Open with +, release, tap +/- to select, hold + to confirm.
; Cruise, timeout and a prolonged wait for throttle release cancel the preview.
        JB      0FD18h.1, hl_abort
        MOVBZ   R5, 080B6h
        CMP     R5, #4
        JMPR    NZ, hl_minus
        MOV     R5, #2
hl_minus:
        CMP     R5, #6
        JMPR    NZ, hl_dispatch
        MOV     R5, #3
hl_dispatch:
        MOV     R4, HRT_MENU
        CMP     R4, #0
        JMPR    NZ, hl_active
        CMP     R5, #2
        JMPR    NZ, hl_abort
        MOV     R4, HRT_HOLD
        ADD     R4, #1
        MOV     HRT_HOLD, R4
        CMP     R4, 146Ch
        JMPA    UGE, ht_open
        JMPA    UC, ht_done
hl_abort:
        JMPA    UC, ht_clear
hl_active:
        ; A learned wheel reports 7 when released. Normalize only the menu's
        ; private copy. Keep the closed-menu path unchanged on every tick.
        CMP     R5, #7
        JMPR    NZ, hl_time
        MOV     R5, #0
hl_time:
        MOV     R4, HRT_TIME
        CMP     R4, #1
        JMPR    ULE, hl_abort
        SUB     R4, #1
        MOV     HRT_TIME, R4
        MOV     R4, HRT_MENU
        CMP     R4, #3
        JMPR    Z, hl_lift
        CMP     R4, #2
        JMPR    Z, hl_choose
        CMP     R5, #0
        JMPA    NZ, ht_done
        MOV     R4, #2
        MOV     HRT_MENU, R4
        JMPA    UC, ht_refresh
hl_choose:
        CMP     R5, #0
        JMPR    Z, hl_released
        CMP     R5, #2
        JMPR    Z, hl_pressed
        CMP     R5, #3
        JMPR    NZ, hl_abort
hl_pressed:
        MOV     R4, HRT_KEY
        CMP     R4, #0
        JMPR    Z, hl_new
        CMP     R4, R5
        JMPR    NZ, hl_abort
hl_new:
        MOV     HRT_KEY, R5
        MOV     R4, HRT_HOLD
        ADD     R4, #1
        MOV     HRT_HOLD, R4
        CMP     R5, #2
        JMPA    NZ, ht_done
        CMP     R4, 140Eh
        JMPA    ULT, ht_done
        MOV     R4, #3
        MOV     HRT_MENU, R4
        MOV     R4, 146Eh
        MOV     HRT_TIME, R4
hl_lift:
        IFDEF   FW07
        MOV     R5, HRT_PENDING
        CALLA   UC, ht_ready            ; waits for the pedal, for the rpm, and for a cut or a launch feature to end
        CMP     R4, #0
        JMPA    Z, ht_commit
        ELSE
        MOVBZ   R4, 0E0FFh
        CMP     R4, 146Ah
        JMPA    ULT, ht_commit
        ENDIF
        JMPA    UC, ht_done
hl_released:
        MOV     R4, HRT_KEY
        CMP     R4, #2
        JMPA    Z, ht_next
        CMP     R4, #3
        JMPA    NZ, ht_done
        MOV     R4, HRT_HOLD
        CMP     R4, 140Eh
        JMPA    ULT, ht_previous
        JMPA    UC, ht_refresh          ; leave long minus to the existing control
