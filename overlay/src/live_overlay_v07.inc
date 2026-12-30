; Firmware 0.7 (protocol 11.5), the part every build has.

; Start-up, at the stock load of the EEPROM record 37E (0B:04A0). It also runs on a key cycle without a reset.
v07_start:
        IFDEF   HRT
        JMPS    0Ah, hrt_restore & 0FFFFh ; the stock load, then the slot it kept
        ELSE
        JMPS    0Bh, 0F5F0h
        ENDIF
