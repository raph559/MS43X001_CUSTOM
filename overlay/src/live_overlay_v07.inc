; Firmware 0.7 (protocol 11.5), the part every build has.

; Start-up, at the stock load of the EEPROM record 37E (0B:04A0). It also runs on a key cycle without a reset.
v07_start:
        MOV     R4, #0
        MOV     LC_OFS, R4              ; and LC_KEY
        IFDEF   HRT
        JMPS    0Ah, hrt_restore & 0FFFFh ; the stock load, then the slot it kept
        ELSE
        JMPS    0Bh, 0F5F0h
        ENDIF

; Which launch features run (0B:FCCC, JB FDF8.0). On an ECU coded for an automatic gearbox the stock code only runs rolling
; anti-lag. Launch control now runs there as well when its slot arms it with the brake, and until it lets go. No-lift shift
; still does not: the clutch bit it reads is the P/N switch there.
lc_dispatch:
        JB      0FD9Ch.0, ld_automatic
        JB      0FDF8h.0, ld_launch
        JMPS    0Bh, 0FCD0h
ld_launch:
        JMPS    0Bh, 0FCDCh
ld_automatic:
        JB      0FDF8h.0, ld_hold
        JB      0FDF8h.2, ld_rolling
        CALLA   UC, lc_contact
        CMP     R4, #0
        JMPR    Z, ld_rolling
ld_hold:
        CALLS   0Bh, 0FCF2h
        JB      0FDF8h.0, ld_done
ld_rolling:
        JMPS    0Bh, 0FCECh
ld_done:
        RETS

; R4 <- group 139 byte 0 of the active slot: 0 the clutch, as stock; 1 the brake, for an automatic or a DCT.
lc_contact:
        MOV     [-R0], R2
        MOV     [-R0], R3
        MOV     R2, #139
        MOV     R3, #0
        CALLA   UC, v10_setting
        MOV     R3, [R0+]
        MOV     R2, [R0+]
        RET

; What arms launch control (0B:FD0E, JNB FD2E.6), after the stock code has checked its mode, the standstill and before it
; checks the pedal. Both brake switches must agree, so one stuck switch never arms it. Once armed, the stock exits apply:
; the speed and the pedal. The clutch bit itself is left alone for no-lift shift and the other tasks.
lc_entry:
        CALLA   UC, lc_contact
        CMP     R4, #0
        JMPR    NZ, lc_brake
        JNB     0FD2Eh.6, lc_refused
        JMPS    0Bh, 0FD12h
lc_brake:
        JNB     0FD2Eh.3, lc_refused
        JNB     0FD2Eh.4, lc_refused
        JMPS    0Bh, 0FD12h
lc_refused:
        JMPS    0Bh, 0FD42h

; The limiter's automatic path (0D:8C2E, JB FDF8.2) knows rolling anti-lag but not launch control, so an ECU coded for an
; automatic gearbox would launch against its normal limit. Launch control takes the same branch as on the manual path.
lc_automatic:
        JB      0FDF8h.0, lc_auto_launch
        JB      0FDF8h.2, lc_auto_rolling
        JMPS    0Dh, 08C32h
lc_auto_launch:
        JMPS    0Dh, 08CA2h
lc_auto_rolling:
        JMPS    0Dh, 08CA8h

; Every 10 ms from housekeeping, which saves R3 and R4. While launch control holds the engine, each press of + or - on the
; wheel moves its rpm by group 139 byte 1. A key already down when it engages does not count. The offset lasts until the
; engine stops or the slot changes.
LC_MOST         EQU     62              ; 1,984 rpm each way
lc_wheel_tick:
        MOV     R3, 0E0E4h
        JMPR    NZ, lw_turning
        MOVB    LC_OFS, RL3
lw_turning:
        MOVBZ   R3, 080B6h              ; the decoded key: 2 or 4 plus, 3 or 6 minus (just pressed or held), 0 or 7 none
        CMP     R3, #4
        JMPR    NZ, lw_plus_read
        MOV     R3, #2
lw_plus_read:
        CMP     R3, #6
        JMPR    NZ, lw_read
        MOV     R3, #3
lw_read:
        MOVBZ   R4, LC_KEY
        MOVB    LC_KEY, RL3
        JNB     0FDF8h.0, lw_done
        CMP     R3, R4
        JMPR    Z, lw_done
        CMP     R3, #2
        JMPR    Z, lw_press
        CMP     R3, #3
        JMPR    NZ, lw_done
lw_press:
        MOV     [-R0], R2
        MOV     [-R0], R3
        MOV     R2, #139
        MOV     R3, #1
        CALLA   UC, v10_setting
        MOV     R3, [R0+]
        CMP     R3, #2
        JMPR    Z, lw_add
        NEG     R4
lw_add:
        MOVBS   R2, LC_OFS
        ADD     R4, R2
        CMP     R4, #LC_MOST
        JMPR    SLE, lw_most_ok
        MOV     R4, #LC_MOST
lw_most_ok:
        CMP     R4, #(-LC_MOST & 0FFFFh)
        JMPR    SGE, lw_least_ok
        MOV     R4, #(-LC_MOST & 0FFFFh)
lw_least_ok:
        MOVB    LC_OFS, RL4
        MOV     R2, [R0+]
lw_done:
        RET

; RL2 = the launch rpm setting, 32 rpm units. RL2 <- with the wheel's offset: never below 1,280 rpm, nor above the soft
; limit of the lowest gear, unless the setting itself is already past them. R3, R4 and R5 are free.
LC_LOW          EQU     40
lc_rpm_adjust:
        MOVBS   R3, LC_OFS
        CMP     R3, #0
        JMPR    Z, lj_done
        MOVBZ   R4, RL2
        MOV     R5, R3
        ADD     R3, R4
        JB      R5.15, lj_lower
        MOV     [-R0], R12
        MOV     [-R0], R13
        MOV     R12, #1D47h
        JNB     0FD9Ch.0, lj_gearbox
        MOV     R12, #1D2Ch
lj_gearbox:
        MOV     R13, #1Dh
        IFDEF   HRT
        CALLS   0Ah, hrt_soft_limits & 0FFFFh
        ENDIF
        EXTP    R13, #1
        MOVB    RL5, [R12]
        MOVBZ   R5, RL5
        MOV     R13, [R0+]
        MOV     R12, [R0+]
        CMP     R3, R5
        JMPR    ULE, lj_set
        MOV     R3, R5
        JMPR    UC, lj_not_below
lj_lower:
        CMP     R3, #LC_LOW
        JMPR    SGE, lj_set
        MOV     R3, #LC_LOW
        CMP     R3, R4
        JMPR    ULE, lj_set
        MOV     R3, R4
        JMPR    UC, lj_set
lj_not_below:
        CMP     R3, R4
        JMPR    UGE, lj_set
        MOV     R3, R4
lj_set:
        MOVB    RL2, RL3
lj_done:
        RET
