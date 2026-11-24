; Boot-file unpacker (format: tools/btlz.py).  In: SRC -> the packed stream (2-byte length, then the bit stream), DST -> where it goes (a sideways bank is already
; paged in by the caller when DST is in &8000-&BFFF).  Y stays 0.  The includer defines SRC, DST (zero page pairs), UMS (zero page pair: the match source, DST - offset) and the
; variables UBITS (1 byte), UEND, ULEN, UGV (2 bytes each: DST when everything is out, bytes left in the match, the gamma value): loader.s in zero page, ovl.s in RAM / pS / pQ.

unpack: ldy #0
        lda (SRC),y
        clc
        adc DST
        sta UEND
        iny
        lda (SRC),y
        adc DST+1
        sta UEND+1
        dey
        lda SRC
        clc
        adc #2
        sta SRC
        bcc :+
        inc SRC+1
:       lda #$80                ; the bit buffer: empty (just the marker bit)
        sta UBITS
@item:  asl UBITS               ; (getbit, inline: the commonest thing the loop does)
        bne @flag
        jsr refill
@flag:  bcs @match
        lda (SRC),y             ; literal (getbyte inline)
        inc SRC
        bne :+
        inc SRC+1
:       sta (DST),y
        inc DST
        bne @chk
        inc DST+1
@chk:   lda DST+1
        cmp UEND+1
        bne @item
        lda DST
        cmp UEND
        bne @item
        rts
@match: jsr gamma               ; offset high byte + 1
        lda UGV
        sec
        sbc #1
        sta UMS+1               ; (high byte of the offset for now)
        jsr getbyte             ; offset low byte
        sta UMS
        lda DST                 ; source = DST - offset
        sec
        sbc UMS
        sta UMS
        lda DST+1
        sbc UMS+1
        sta UMS+1
        jsr gamma               ; length - 1
        lda UGV                 ; length = value + 1
        clc
        adc #1
        sta ULEN
        lda UGV+1
        adc #0
        sta ULEN+1
        ldx ULEN+1              ; copy, forwards (an offset shorter than the length repeats the bytes): whole pages with Y as the index, then the rest
        beq @rest
@pg:    lda (UMS),y
        sta (DST),y
        iny
        bne @pg
        inc UMS+1
        inc DST+1
        dex
        bne @pg
@rest:  ldx ULEN
        beq @fin
@lp:    lda (UMS),y
        sta (DST),y
        iny
        dex
        bne @lp
        tya
        clc
        adc DST
        sta DST
        bcc @fin
        inc DST+1
@fin:   ldy #0
        jmp @chk

; gamma value -> UGV (1 = '0', 2..3 = '1d0', 4..7 = '1d1d0' ...)
gamma:  lda #1
        sta UGV
        sty UGV+1
@g:     jsr getbit
        bcc @gd
        jsr getbit
        rol UGV
        rol UGV+1
        jmp @g
@gd:    rts

getbit: asl UBITS
        bne okr
refill: jsr getbyte             ; the marker came out: fetch the next byte, its top bit is the result, a new marker goes in below
        sec
        rol a
        sta UBITS
okr:    rts

getbyte: lda (SRC),y
        inc SRC
        bne :+
        inc SRC+1
:       rts
