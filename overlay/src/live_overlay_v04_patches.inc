; Firmware 0.4: relocate the 28 bytes at 041CE4..041CFF down by 170h to 041B74..041B8F,
; and fence off the unused 16 KiB second-CAN driver on 8 KiB ECUs.

        ORG     09DCEEh
        DW      01B78h ; was 1CE8h (extp: MOVB 1CE8h, RL4)
        ORG     09DD08h
        DW      01B7Ah ; was 1CEAh (extp: MOVB 1CEAh, RL4)
        ORG     09DD22h
        DW      01B7Ah ; was 1CEAh (extp: MOVB 1CEAh, RL4)
        ORG     09DD54h
        DW      01B7Ah ; was 1CEAh (extp: MOVB 1CEAh, RL5)
        ORG     0BF25Ch
        DW      01B78h ; was 1CE8h (extp: MOVB 1CE8h, RL4)
        ORG     0C4368h
        DW      09B80h ; was 9CF0h (dir: MOV R4, 9CF0h)
        ORG     0C437Ah
        DW      09B80h ; was 9CF0h (dir: MOV R12, 9CF0h)
        ORG     0C4386h
        DW      09B82h ; was 9CF2h (dir: MOV 9CF2h, R4)
        ORG     0C438Eh
        DW      09B84h ; was 9CF4h (dir: MOV 9CF4h, R4)
        ORG     0C4392h
        DW      09B82h ; was 9CF2h (dir: MOV R4, 9CF2h)
        ORG     0C43BCh
        DW      09B80h ; was 9CF0h (dir: MOV R14, 9CF0h)
        ORG     0C43D4h
        DW      09B88h ; was 9CF8h (dir: MOV 9CF8h, R4)
        ORG     0C43D8h
        DW      09B8Ch ; was 9CFCh (dir: MOV 9CFCh, R4)
        ORG     0C43DEh
        DW      09B8Ch ; was 9CFCh (dir: MOV R13, 9CFCh)
        ORG     0C43E4h
        DW      09B8Ch ; was 9CFCh (dir: MOV 9CFCh, R4)
        ORG     0C440Ch
        DW      09B82h ; was 9CF2h (dir: MOV R13, 9CF2h)
        ORG     0C441Eh
        DW      09B88h ; was 9CF8h (dir: MOV R13, 9CF8h)
        ORG     0C442Ch
        DW      09B88h ; was 9CF8h (dir: MOV 9CF8h, R4)
        ORG     0C444Eh
        DW      09B82h ; was 9CF2h (dir: MOV R13, 9CF2h)
        ORG     0C4456h
        DW      09B86h ; was 9CF6h (dir: MOV 9CF6h, R4)
        ORG     0C4466h
        DW      09B8Eh ; was 9CFEh (dir: MOV 9CFEh, R4)
        ORG     0C4484h
        DW      09B84h ; was 9CF4h (dir: MOV R14, 9CF4h)
        ORG     0C44A0h
        DW      09B8Ah ; was 9CFAh (dir: MOV 9CFAh, R4)
        ORG     0C44B0h
        DW      09B86h ; was 9CF6h (dir: MOV R13, 9CF6h)
        ORG     0C44BAh
        DW      09B88h ; was 9CF8h (dir: MOV R13, 9CF8h)
        ORG     0C460Eh
        DW      09B80h ; was 9CF0h (dir: MOV 9CF0h, R4)
        ORG     0C4614h
        DW      09B80h ; was 9CF0h (dir: MOV 9CF0h, ZEROS)
        ORG     0C487Ch
        DW      09B81h ; was 9CF1h (dir: MOVB RL5, 9CF1h)
        ORG     0E04AEh
        DW      01B7Ah ; was 1CEAh (extp: MOVBZ R12, 1CEAh)
        ORG     0E04BAh
        DW      01B7Ah ; was 1CEAh (extp: SUBB 1CEAh, F11Eh)
        ORG     0E04BEh
        DW      01B7Ah ; was 1CEAh (extp: MOVB RL4, 1CEAh)
        ORG     0E04D4h
        DW      01B7Ah ; was 1CEAh (extp: MOVB 1CEAh, RL4)
        ORG     0E12BEh
        DW      09B74h ; was 9CE4h (imm: MOV R2, #9CE4h)
        ORG     0E12E0h
        DW      09B74h ; was 9CE4h (idx: MOV 9CE4h, [R1])
        ORG     0E12F0h
        DW      09B76h ; was 9CE6h (dir: MOV 9CE6h, R13)
        ORG     0E12F4h
        DW      09B77h ; was 9CE7h (dir: ADDB 9CE7h, RL3)
        ORG     0E133Ch
        DW      09B77h ; was 9CE7h (dir: CMPB RL3, 9CE7h)
        ORG     0E1386h
        DW      09B74h ; was 9CE4h (dir: SUBB RL3, 9CE4h)
        ORG     0E13C4h
        DW      09B76h ; was 9CE6h (dir: MOV R3, 9CE6h)
        ORG     0E13E6h
        DW      09B76h ; was 9CE6h (dir: XOR R12, 9CE6h)
        ORG     0E140Ah
        DW      09B76h ; was 9CE6h (dir: ADD 9CE6h, R3)
        ORG     0E1664h
        DW      09B74h ; was 9CE4h (dir: MOV 9CE4h, R12)
        ORG     0E1668h
        DW      09B75h ; was 9CE5h (dir: ADDB RL1, 9CE5h)
        ORG     0E169Ch
        DW      09B74h ; was 9CE4h (dir: MOV 9CE4h, R12)
        ORG     0E16A0h
        DW      09B75h ; was 9CE5h (dir: MOVBZ R1, 9CE5h)
        ORG     0E4D86h
        DW      01B7Ah ; was 1CEAh (extp: MOVB 1CEAh, RL0)

        ORG     0EE49Ah
        DW      fence_rets & 0FFFFh, 000Ch ; event 37h: second-CAN poll
        ORG     0EE49Eh
        DW      fence_rets & 0FFFFh, 000Ch ; event 38h: development job
        ORG     0EE4A2h
        DW      fence_rets & 0FFFFh, 000Ch ; event 39h: second-CAN start
        ORG     0EE4CAh
        DW      fence_rets & 0FFFFh, 000Ch ; FDEE.12: second-CAN receive
        ORG     0E38D4h
        NOP ; after-run second-CAN call
        NOP
        ORG     0C5C9Ch
        DB      0Dh ; development start-up flag (JMPR cc_UC)
