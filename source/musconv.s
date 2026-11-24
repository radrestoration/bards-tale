; Bard's Tale BBC Master port - SID shadow registers (SIDSH, source/music.s) -> SN76489, once per tick.  Model: tools/music_conv.py
; (tools/music_test.py checks this code against it, write for write).  Taken from the PETSCII Robots BBC port's converter.
; SN channels: tone 0-2 = SID voices 1-3; a voice with the noise waveform drives the noise channel instead.
; MUS_FMUTE: a voice the C64 routes through the filter while no filter mode is set is silent (see music_conv.py).
; MUS_PITCH: 0 = the note table as on an NTSC C64, 1 = as on a PAL one (MUS_SETPITCH copies the table).

MUS_LVL_L: .res 3               ; envelope level (16 bit) per voice
MUS_LVL_H: .res 3
MUS_PH:    .res 3               ; 0 attack, 1 decay, 2 sustain, 3 release
MUS_GATE:  .res 3
MUS_LN_L:  .res 3               ; period last written to the SN (high byte $FF = unknown)
MUS_LN_H:  .res 3
MUS_LA:    .res 3               ; attenuation last written ($FF = unknown)
.ifndef MUSGAME
MUS_CF_L:  .res 3               ; SID frequency last converted ...
MUS_CF_H:  .res 3
MUS_N_L:   .res 3               ; ... and its period
MUS_N_H:   .res 3
MUS_LR:    .res 1               ; noise rate last written ($FF unknown)
MUS_LNA:   .res 1               ; noise attenuation last written
MUS_NATT:  .res 1
MUS_RATE:  .res 1
MUS_FMUTE: .byte 1
.endif
.ifndef MUSGAME
MUS_PITCH: .byte 0
.endif
MT_CTRL:   .res 1               ; the voice being converted
MT_AD:     .res 1
MT_SR:     .res 1
MT_FL:     .res 1
MT_FH:     .res 1
MT_ATT:    .res 1
MT_TG:     .res 1
MT_S:      .res 1
.ifndef MUSGAME                 ; (the division only)
MT_V:      .res 1
MT_M:      .res 2
MT_Q:      .res 2
MT_P:      .res 2
MT_D:      .res 1
MT_F5:     .res 1
.endif
MT_N:      .res 2
.ifndef MUSGAME
MCQ_LO:    .res 129             ; the reciprocal table in use (NTSC or PAL)
MCQ_HI:    .res 129
.include "music_conv.inc"       ; MCQN_*, MCQP_*, MCATK_*, MCDR_*, MCTHR
.else
.include "music_convg.inc"      ; (the game: MCATK_*, MCDR_*, MCTHR, and SNPL / SNPH = the SN period of every note, NTSC - the same numbers MC_PERIOD's division gives)
.endif

MVOFF:  .byte 0, 7, 14
MCH:    .byte $80, $A0, $C0     ; SN latch bytes: tone period
MCA:    .byte $90, $B0, $D0     ;                 attenuation
MBIT:   .byte 1, 2, 4

.ifndef MUSGAME
; the pitch table for MUS_PITCH, and a converter reset
MUS_SETPITCH:
        ldx #128
:       lda MUS_PITCH
        bne @p
        lda MCQN_LO,x
        sta MCQ_LO,x
        lda MCQN_HI,x
        sta MCQ_HI,x
        jmp @n
@p:     lda MCQP_LO,x
        sta MCQ_LO,x
        lda MCQP_HI,x
        sta MCQ_HI,x
@n:     dex
        bpl :-
.endif
; reset the converter: all channels unknown, envelopes idle
MUS_RESET:
        ldx #2
        lda #0
:       sta MUS_LVL_L,x
        sta MUS_LVL_H,x
        sta MUS_GATE,x
.ifndef MUSGAME
        sta MUS_CF_L,x
        sta MUS_CF_H,x
.endif
        lda #3
        sta MUS_PH,x
        lda #$FF
        sta MUS_LN_H,x
        sta MUS_LA,x
        lda #0
        dex
        bpl :-
.ifndef MUSGAME
        lda #$FF
        sta MUS_LR
        sta MUS_LNA
.endif
        rts

.ifdef MUSGAME
; (the game) SN period of voice x's note -> MT_N, from the table: the game's player (music.s, MUSGAME) leaves the note number in the frequency register's low byte
MC_PERIOD:
        ldy MVOFF,x
        lda SIDSH,y
        tay
        lda SNPL,y
        sta MT_N
        lda SNPH,y
        sta MT_N+1
        rts
.else
; SN period for the SID frequency in MT_FL/MT_FH (non-zero) -> MT_N.  See tools/music_conv.py period().
MC_PERIOD:
        stx MT_V
        lda MT_FL
        sta MT_M
        lda MT_FH
        sta MT_M+1
        ldy #0
:       lda MT_M+1              ; shift F up until bit 15 is set; Y = number of shifts
        bmi @n
        asl MT_M
        rol MT_M+1
        iny
        bne :-
@n:     sty MT_S
        lda MT_M+1
        and #$7F
        tax                     ; index into the reciprocal table
        lda MT_M
        lsr a
        lsr a
        lsr a
        lsr a
        lsr a
        sta MT_F5               ; interpolation fraction, 0-7
        sec
        lda MCQ_LO,x
        sbc MCQ_LO+1,x
        sta MT_D
        lda #0
        sta MT_P
        sta MT_P+1
        ldy MT_F5
        beq @pd
@pl:    clc
        lda MT_P
        adc MT_D
        sta MT_P
        bcc :+
        inc MT_P+1
:       dey
        bne @pl
@pd:    lsr MT_P+1              ; (d * fraction) >> 3
        ror MT_P
        lsr MT_P+1
        ror MT_P
        lsr MT_P+1
        ror MT_P
        lda MCQ_LO,x
        sec
        sbc MT_P
        sta MT_Q
        lda MCQ_HI,x
        sbc MT_P+1
        sta MT_Q+1
        lda #8                  ; r = max(4, 8 - s): shifts down to a period of at most 10 bits (lower notes fold up octaves)
        sec
        sbc MT_S
        bcc @r4
        cmp #4
        bcs @rok
@r4:    lda #4
@rok:   tay
        dey                     ; q >> (r - 1) ...
:       lsr MT_Q+1
        ror MT_Q
        dey
        bne :-
        jsr @half               ; ... + 1, >> 1  =  rounded q >> r
        lda MT_N+1
        cmp #4
        bcc @ok
        lsr MT_Q+1              ; over 1023: one more octave up
        ror MT_Q
        jsr @half
@ok:    ldx MT_V
        rts
@half:  lda MT_Q
        clc
        adc #1
        sta MT_N
        lda MT_Q+1
        adc #0
        lsr a
        sta MT_N+1
        ror MT_N
        rts
.endif

; envelope step of voice X (MT_AD, MT_SR set up)
MC_ENV:
        lda MT_SR               ; sustain level target (high byte; the low byte is 0)
        lsr a
        lsr a
        lsr a
        lsr a
        sta MT_S
        asl a
        asl a
        asl a
        asl a
        ora MT_S
        sta MT_TG
        lda MUS_PH,x
        bne @p1
        lda MT_AD               ; attack
        lsr a
        lsr a
        lsr a
        lsr a
        tay
        lda MUS_LVL_L,x
        clc
        adc MCATK_LO,y
        sta MUS_LVL_L,x
        lda MUS_LVL_H,x
        adc MCATK_HI,y
        sta MUS_LVL_H,x
        bcc @x1
        lda #$FF
        sta MUS_LVL_L,x
        sta MUS_LVL_H,x
        lda #1
        sta MUS_PH,x
@x1:    rts
@p1:    cmp #1
        bne @p2
        lda MT_AD               ; decay
        and #15
        tay
        lda MUS_LVL_L,x
        sec
        sbc MCDR_LO,y
        sta MUS_LVL_L,x
        lda MUS_LVL_H,x
        sbc MCDR_HI,y
        sta MUS_LVL_H,x
        bcc @settg
        cmp MT_TG
        bcc @settg
        bne @x2
        lda MUS_LVL_L,x
        bne @x2
@settg: lda MT_TG
        sta MUS_LVL_H,x
        lda #0
        sta MUS_LVL_L,x
        lda #2
        sta MUS_PH,x
@x2:    rts
@p2:    cmp #2
        bne @p3
        lda MUS_LVL_H,x         ; sustain: follow the level down if SR was lowered
        cmp MT_TG
        bcc @x3
        bne @clip
        lda MUS_LVL_L,x
        beq @x3
@clip:  lda MT_TG
        sta MUS_LVL_H,x
        lda #0
        sta MUS_LVL_L,x
@x3:    rts
@p3:    lda MT_SR               ; release
        and #15
        tay
        lda MUS_LVL_L,x
        sec
        sbc MCDR_LO,y
        sta MUS_LVL_L,x
        lda MUS_LVL_H,x
        sbc MCDR_HI,y
        sta MUS_LVL_H,x
        bcs @x4
        lda #0
        sta MUS_LVL_L,x
        sta MUS_LVL_H,x
@x4:    rts

; one tick of conversion: SIDSH -> SN writes (interrupts off)
MUS_CONVERT:
        jsr SN_BEGIN
.ifndef MUSGAME
        lda #15
        sta MUS_NATT
.endif
        ldx #0
@voice: ldy MVOFF,x
        lda SIDSH,y
        sta MT_FL
        lda SIDSH+1,y
        sta MT_FH
        lda SIDSH+4,y
        sta MT_CTRL
        lda SIDSH+5,y
        sta MT_AD
        lda SIDSH+6,y
        sta MT_SR
        lda MT_CTRL             ; gate edges restart the envelope
        and #1
        cmp MUS_GATE,x
        beq @ng
        sta MUS_GATE,x
        lda MUS_GATE,x
        beq @rel
        lda #0
        beq @ph
@rel:   lda #3
@ph:    sta MUS_PH,x
@ng:    jsr MC_ENV
        lda MT_CTRL             ; attenuation from the level; silent without a waveform or a frequency
        and #$F0
        beq @off
        lda MT_FL
        ora MT_FH
        beq @off
        ldy #0
:       lda MUS_LVL_H,x
        cmp MCTHR,y
        bcs @got
        iny
        cpy #15
        bne :-
@got:   sty MT_ATT
        bcs @gt                 ; (always: the carry is set here)
@off:   lda #15
        sta MT_ATT
@gt:    lda SIDSH+24            ; master volume 0 (the C64's V key): silent
        and #15
        beq @mute
.ifndef MUSGAME
        lda MUS_FMUTE           ; routed through the filter with no filter mode: silent (the game: always)
        beq @gd
.endif
        lda SIDSH+23
        and MBIT,x
        beq @gd
        lda SIDSH+24
        and #$70
        bne @gd
@mute:  lda #15
        sta MT_ATT
@gd:
.ifndef MUSGAME                 ; (the game: no noise - no song uses it; a noise voice is a silent tone)
        lda MT_CTRL
        bpl @tone
        lda MT_ATT              ; noise waveform: the noise channel takes it, the louder voice wins
        cmp MUS_NATT
        bcs @nn
        sta MUS_NATT
        lda MT_FH
        bmi @r0
        cmp #$40
        bcs @r1
        lda #2
        bne @rs
@r1:    lda #1
        bne @rs
@r0:    lda #0
@rs:    sta MUS_RATE
@nn:    lda #15
        sta MT_ATT
.endif
@tone:  lda MT_ATT
        cmp #15
        beq @att
.ifdef MUSGAME
        jsr MC_PERIOD           ; (the game: the period by table, every time)
        lda MT_N
        cmp MUS_LN_L,x
        bne @wn
        lda MT_N+1
        cmp MUS_LN_H,x
        beq @att
@wn:    lda MT_N
        sta MUS_LN_L,x
        and #15
        ora MCH,x
        jsr SN_OUT
        lda MT_N
        lsr a
        lsr a
        lsr a
        lsr a
        sta MT_S
        lda MT_N+1
.else
        lda MT_FL               ; period, converted again only when the frequency changed
        cmp MUS_CF_L,x
        bne @conv
        lda MT_FH
        cmp MUS_CF_H,x
        beq @have
@conv:  jsr MC_PERIOD
        lda MT_FL
        sta MUS_CF_L,x
        lda MT_FH
        sta MUS_CF_H,x
        lda MT_N
        sta MUS_N_L,x
        lda MT_N+1
        sta MUS_N_H,x
@have:  lda MUS_N_L,x
        cmp MUS_LN_L,x
        bne @wn
        lda MUS_N_H,x
        cmp MUS_LN_H,x
        beq @att
@wn:    lda MUS_N_L,x
        sta MUS_LN_L,x
        and #15
        ora MCH,x
        jsr SN_OUT
        lda MUS_N_L,x
        lsr a
        lsr a
        lsr a
        lsr a
        sta MT_S
        lda MUS_N_H,x
.endif
        sta MUS_LN_H,x
        asl a
        asl a
        asl a
        asl a
        ora MT_S
        jsr SN_OUT
@att:   lda MT_ATT
        cmp MUS_LA,x
        beq @next
        sta MUS_LA,x
        ora MCA,x
        jsr SN_OUT
@next:  inx
        cpx #3
        beq :+
        jmp @voice
:
.ifndef MUSGAME
        lda MUS_NATT            ; the noise channel
        cmp #15
        beq @na
        lda MUS_RATE
        cmp MUS_LR
        beq @na
        sta MUS_LR
        ora #$E4                ; white noise, shift rate 0-2
        jsr SN_OUT
@na:    lda MUS_NATT
        cmp MUS_LNA
        beq @end
        sta MUS_LNA
        ora #$F0
        jsr SN_OUT
.endif
@end:   jmp SN_END

.ifndef MUSGAME
; the SN76489 is written through the System VIA's port A (slow data bus) and latch bit 0 (/WE); port A is the keyboard's too,
; so call these with interrupts off
SN_BEGIN:
        lda #$FF
        sta $FE43
        rts
SN_END:
        lda #$7F
        sta $FE43
        rts
SN_OUT:
        sta $FE41
        lda #0
        sta $FE40
        nop                     ; /WE low for at least 8 us (16 cycles of 2 MHz)
        nop
        nop
        nop
        nop
        nop
        lda #8
        sta $FE40
        rts
SN_SILENCE:
        lda #$9F
        jsr SN_OUT
        lda #$BF
        jsr SN_OUT
        lda #$DF
        jsr SN_OUT
        lda #$FF
        jmp SN_OUT
.endif
