; Bard's Tale BBC Master port - the C64 version's music player, translated line for line from EA4 $7330-$752B (C64 labels in the
; comments).  Its SID register writes land in SIDSH (25 shadow registers); musconv.s turns them into SN76489 writes every tick.
; tools/music_test.py runs the original C64 code and this translation side by side and compares the SID registers after every frame.
;
; Two sets of six tunes (data: build/data/music_data.inc, tools/make_music.py):
;   MUSTRAV  (L74AA) a travel song: a = tune 0-5.  The stream's $FF end restarts it until mrep ($E7) runs out; the C64 sets mrep = 8
;            after starting it and mcur ($E9) = the tune.  When the last pass ends MUS_SONGEND (L4959: the song's effect ends) is called.
;   MUSCOMB  (L74C0) a combat song: a = tune 0-5, cut after MCLEN items; the C64's fight waits until mus_on ($F6) is 0 again.
;   MUSFRAME (L7330) one tick (the C64 calls it from its 60 Hz KERNAL timer interrupt).
;   MUSSTOP  (L7371) silence.
; The includer provides MZP (two zero-page bytes, the C64's $E5/$E6), MUS_SONGEND, and the segment.

mus_on: .byte 0                         ; $F6   a song is playing
mrep:   .byte 0                         ; $E7   passes left (travel songs)
mcur:   .byte 0                         ; $E9   the travel song that $FF restarts
m57:    .byte 0                         ; L7657 tune * 4: the row of MDUR
m58:    .byte 0                         ; L7658 frames left of the note
m59:    .byte 0                         ; L7659 the note
m5A:    .byte 0                         ; L765A $FE: jumped back already
m5B:    .byte 0                         ; L765B voice 2's interval
m5C:    .byte 0                         ; L765C combat song: items left
m5D:    .byte 0                         ; L765D the tune
m5E:    .byte 0                         ; L765E frames left at which the gate goes off
m5F:    .byte 0                         ; L765F control byte (waveform, gate off)
m60:    .byte 0                         ; L7660 1 = combat song
m61:    .byte $AD                       ; L7661 voice 3's control after a stop
msnd:   .byte $C0                       ; L7663 $C0 = sound on, $20 = off (the C64's V key)
mt7:    .byte 0                         ; L74A7
mt8:    .byte 0                         ; L74A8
mt9:    .byte 0                         ; L74A9
mtc:    .byte 0                         ; L752C
mtd:    .byte 0                         ; L752D
SIDSH:  .res 25                         ; $D400-$D418

; L7330: one tick
MUSFRAME:
        lda mus_on
        beq @r
        dec m58
        beq MUSNEXT
        lda m58
        cmp m5E
        bne @r
        lda m5F                         ; the release point: gate off
        sta SIDSH+4
        sta SIDSH+11
@r:     rts

; L734B: the next stream item
MUSNEXT:
        lda mus_on
        beq MUSSTOP
        lda m60
        beq mn_rd
        dec m5C
        beq MUSSTOP
mn_rd:    ldy #0
        lda (MZP),y
        cmp #$FC
        bcc mn_note
        cmp #$FF
        bne mn_fe
        dec mrep                        ; $FF: the end - again, or the last pass is over
        beq mn_end
        lda mcur
        jmp MUSTRAV
mn_end:   jsr MUS_SONGEND                 ; (L736E: jsr L4959)
MUSSTOP:                                ; L7371
        lda #0
        sta mus_on
        lda m5F
        sta SIDSH+4
        lda m60
        sta SIDSH+11
        lda m61
        sta SIDSH+18
        rts
mn_fe:    cmp #$FE                        ; L7388  $FE n: jump back n bytes, once
        bne mn_fd
        lda m5A
        bne mn_fe2
        inc m5A
        iny
        sec
        lda MZP
        sbc (MZP),y
        sta MZP
        lda MZP+1
        sbc #0
        sta MZP+1
        jmp MUSNEXT
mn_fe2:   dec m5A                         ; L73A5
mn_skip2: clc                             ; L73A8
        lda MZP
        adc #2
        sta MZP
        bcc :+
        inc MZP+1
:       jmp MUSNEXT
mn_fd:    cmp #$FD                        ; L73B6  $FD length note
        bne mn_fc
        iny
        lda (MZP),y
        sta m58
        iny
        lda (MZP),y
        sta m59
        clc
        lda MZP
        adc #2
        sta MZP
        bcc :+
        inc MZP+1
:       jmp mn_play
mn_fc:    iny                             ; L73D4  $FC n: voice 2's interval
        lda (MZP),y
        sta m5B
        jmp mn_skip2
mn_note:  pha                             ; L73DD  a note: bits 0-5 the note, bits 6-7 the length
        and #$3F
        sta m59
        pla
        lsr a
        lsr a
        lsr a
        lsr a
        lsr a
        lsr a
        clc
        adc m57
        tax
        lda MDUR,x
        sta m58
mn_play:  lda m59                         ; L73F5
        tax
        beq :+
        clc
        adc m5B
:       tay
        jsr mn_freq
        stx SIDSH+7
        sta SIDSH+8

        ldy m59
        jsr mn_freq
        stx SIDSH+0
        sta SIDSH+1
        lda m5F
        ora #$01
        sta SIDSH+4
        sta SIDSH+11
        inc MZP
        bne :+
        inc MZP+1
:       clc
        rts
mn_freq:  tya                             ; L7428
        beq mn_f0
.ifdef MUSGAME
        tax                             ; (the game, BBC: the note number in the low byte, 1 in the high byte - the converter looks the SN period up by note;
        lda #1                          ;  tools/music_test.py maps it back through the C64's note table)
.else
        ldx MNLO,y
        lda MNHI,y
.endif
        rts
mn_f0:    ldx #0
        lda #0
        rts

; L744F: instrument a on voice x (0, 1)
MUSINST:
        ldy MVOFS,x
        sta mt7
        asl a
        asl a
        clc
        adc mt7
        tax
        lda #5
        sta mt7
@cp:    lda MINST,x
        sta SIDSH+2,y
        inx
        iny
        dec mt7
        bne @cp
        sta mt9
        stx mt7
        lda MINST-5,x                   ; (L7634,x: the instrument's byte 0 again) - a filter triple
        beq @nf
        sta mt8
        asl a
        clc
        adc mt8
        tay
        ldx #0
@ft:    lda MVOFS,y
        sta SIDSH+$16,x
        iny
        inx
        cpx #3
        bcc @ft
@nf:    ldx mt7
        lda mt9
        ldy MINST-3,x                   ; (L7636,x: byte 2, the control byte)
        and #$0F
        tax
        lda MREL,x
        sta m5E
        tya
        sta m5F
        rts

; L74AA: travel song a
MUSTRAV:
        sta m5D
        asl a
        tax
        lda #0
        sta m60
        lda MTRAV,x
        sta MZP
        lda MTRAV+1,x
        sta MZP+1
        bne MUSSTART                    ; (always)
; L74C0: combat song a
MUSCOMB:
        sta m5D
        tax
        lda #1
        sta m60
        lda MINTV,x
        sta m5B
        lda MCLEN,x
        sta m5C
        txa
        asl a
        tax
        lda MCOMB,x
        sta MZP
        lda MCOMB+1,x
        sta MZP+1
MUSSTART:                               ; L74E2
        lda #0
        sta m5A
        txa
        asl a
        sta m57
        ldy #1
        sty m58
        dey
        sty SIDSH+$16
        sty SIDSH+$17
        lda m5D
        asl a
        tay
        ldx #0
        stx mtd
@v:     lda MINSP,y
        sty mtc
        jsr MUSINST
        ldy mtc
        iny
        inc mtd
        ldx mtd
        cpx #2
        bcc @v
        ldy #1
        sty mus_on
        ldy #0
        lda msnd
        cmp #$C0
        bne :+
        ldy #8
:       sty SIDSH+$18
        rts

; L4715: the V key - sound on / off
MUSVKEY:
        lda msnd
        eor #$E0
        sta msnd
        cmp #$C0
        beq :+
        lda #0
        beq @w
:       lda #8
@w:     sta SIDSH+$18
        rts

.include "music_data.inc"
.assert >MSONGS <> 0, error, "MUSTRAV's bne needs the songs out of page 0"
