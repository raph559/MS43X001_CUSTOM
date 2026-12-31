; Firmware 0.7 (protocol 11.5), the part every build has.

; Start-up, at the stock load of the EEPROM record 37E (0B:04A0). It also runs on a key cycle without a reset.
v07_start:
        IFDEF   HRT
        JMPS    0Ah, hrt_restore & 0FFFFh ; the stock load, then the slot it kept
        ELSE
        JMPS    0Bh, 0F5F0h
        ENDIF

; What arms launch control (0B:FD0E, JNB FD2E.6), after the stock code has checked its mode, the standstill and before it
; checks the pedal. Group 139 byte 0: 0 the clutch, as stock; 1 the brake, for an automatic or a DCT. Both brake switches
; must agree, so one stuck switch never arms it. Once armed, the stock exits apply: the speed and the pedal. The clutch bit
; itself is left alone for no-lift shift and the other tasks.
lc_entry:
        MOV     [-R0], R2
        MOV     [-R0], R3
        MOV     R2, #139
        MOV     R3, #0
        CALLA   UC, v10_setting
        MOV     R3, [R0+]
        MOV     R2, [R0+]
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
