; All three VE call sites have already resolved R12:R13 from the pointer vector.
; Preserve R6 (next pointer for a blend), the PSW and the stock reader's return address.
; A non-catalogue pointer always reaches the original word reader unchanged.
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
        ; As for the other word maps, skip a long directory walk when this ID is absent.
        EXTP    #3, #1
        MOVBZ   R4, W_DIR+35
        CMP     R4, #255
        JMPR    Z, ve_find
        MOV     [-R0], R6
        CALLA   UC, bitmap_bit
        EXTP    #3, #1
        MOVB    RL5, [R4]
        ANDB    RL5, RL6
        MOV     R6, [R0+]
        CMPB    RL5, #0
        JMPR    Z, ve_restore
ve_find:
        CALLA   UC, word_address
        MOV     R12, R3
        MOV     R13, R4
ve_restore:
        MOV     R5, [R0+]
        MOV     R3, [R0+]
        MOV     R2, [R0+]
ve_stock:
        MOV     R4, [R0+]
        POP     0FF10h
        JMPS    0Dh, 00168h
