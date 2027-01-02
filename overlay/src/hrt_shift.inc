; EML shift light. Replaces MOVB 0EFC7h, RL4 at file 0x55834, the write of CAN 545h byte 0.
; In: RL4 = the byte the firmware built. Sends it, with the EML bit (4) also set during the on half of
; the blink. Preserves all registers and PSW.
hrt_eml:
        PUSH    0FF10h
        MOV     [-R0], R3
        MOV     [-R0], R4
        CALLS   0Ah, hrt_current & 0FFFFh       ; R4 = active slot 1..3
        MOV     R3, R4
        SUB     R3, #1
        SHL     R3, #2
        EXTP    #1Ch, #1
        MOV     R4, [R3+#1450h]                 ; on/off
        AND     R4, #1
        JMPR    Z, he_stock
        EXTP    #1Ch, #1
        MOV     R4, [R3+#1452h]                 ; threshold, rpm
        CMP     R4, 0E0E4h                      ; engine speed, rpm
        JMPR    UGT, he_stock
        MOV     R4, F_TICKS                     ; 10 ms ticks: 80 ms on, 80 ms off
        AND     R4, #8
        JMPR    Z, he_stock
        MOV     R4, [R0]
        ORB     RL4, #10h
        JMPR    UC, he_send
he_stock:
        MOV     R4, [R0]
he_send:
        MOVB    0EFC7h, RL4
        MOV     R4, [R0+]
        MOV     R3, [R0+]
        POP     0FF10h
        RETS
