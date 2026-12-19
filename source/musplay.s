; Bard's Tale BBC Master port - stand-alone music player (make music -> build/bardstale-music.ssd): the C64 version's twelve tunes through the
; translated player (music.s) and the SID -> SN76489 converter (musconv.s), to listen to before they go into the game.
; Ticks: the User VIA's timer 1, free-running at 60 Hz (the C64 runs the player from the KERNAL's 60 Hz timer interrupt), on IRQ1V.
; Keys: 1-6 travel song (played 8 times as on the C64), Q W E R T Y combat song 1-6, 0 or SPACE stop, V sound on/off (the C64's V),
;       F filter-routed voice muted / heard, P pitch NTSC / PAL.

OSWRCH = $FFEE
OSBYTE = $FFF4
IRQ1V  = $0204
MZP    = $70                    ; the player's stream pointer (the C64's $E5/$E6)
SP     = $72                    ; string pointer
UVIA   = $FE60
T1LEN  = 16665                  ; 1 MHz / 60 Hz - 2

.segment "CODE"
START:
        lda #22                 ; MODE 7
        jsr OSWRCH
        lda #7
        jsr OSWRCH
        lda #23                 ; cursor off
        jsr OSWRCH
        lda #1
        jsr OSWRCH
        ldx #8
        lda #0
:       jsr OSWRCH
        dex
        bne :-
        ldx #<TXT_MENU
        ldy #>TXT_MENU
        jsr PRINT
        jsr MUS_SETPITCH
        sei
        jsr SN_BEGIN
        jsr SN_SILENCE
        jsr SN_END
        lda IRQ1V               ; hook IRQ1V
        sta oldirq
        lda IRQ1V+1
        sta oldirq+1
        lda #<IRQH
        sta IRQ1V
        lda #>IRQH
        sta IRQ1V+1
        lda UVIA+$0B            ; ACR: timer 1 free-running, PB7 untouched
        and #$3F
        ora #$40
        sta UVIA+$0B
        lda #<T1LEN
        sta UVIA+$04
        lda #>T1LEN
        sta UVIA+$05            ; (loads the counter and starts it)
        lda #$C0                ; enable the timer 1 interrupt
        sta UVIA+$0E
        cli

LOOP:   jsr STATUS
        lda #$81                ; INKEY(5)
        ldx #5
        ldy #0
        jsr OSBYTE
        bcc @key
        cpy #27
        bne LOOP
        lda #$7E                ; Escape: acknowledge
        jsr OSBYTE
        jmp LOOP
@key:   txa
        cmp #'a'
        bcc :+
        and #$DF                ; upper case
:       cmp #'1'
        bcc @nt
        cmp #'7'
        bcs @nt
        sec
        sbc #'1'
        sei
        sta mcur                ; as the C64 (L46EE...): $E9 = the tune, jsr L74AA, $E7 = 8
        jsr MUSTRAV
        lda #8
        sta mrep
        lda #0
        sta kind
        cli
        jmp LOOP
@nt:    ldx #5
:       cmp CKEYS,x
        beq @comb
        dex
        bpl :-
        cmp #'0'
        beq @stop
        cmp #' '
        beq @stop
        cmp #'V'
        bne :+
        sei
        jsr MUSVKEY
        cli
        jmp LOOP
:       cmp #'F'
        bne :+
        lda MUS_FMUTE
        eor #1
        sta MUS_FMUTE
        sei
        jsr MUS_RESET           ; (rewrite every channel)
        cli
        jmp LOOP
:       cmp #'P'
        bne LOOP
        lda MUS_PITCH
        eor #1
        sta MUS_PITCH
        sei
        jsr MUS_SETPITCH
        cli
        jmp LOOP
@comb:  txa
        sei
        sta mcur
        jsr MUSCOMB
        lda #1
        sta kind
        cli
        jmp LOOP
@stop:  sei
        jsr MUSSTOP
        cli
        jmp LOOP

CKEYS:  .byte "QWERTY"
kind:   .byte 0                 ; 0 travel, 1 combat
oldirq: .word 0
ticks:  .byte 0

; IRQ1V: the OS has put A in $FC
IRQH:   lda UVIA+$0D
        and #$40
        beq @old
        lda UVIA+$04            ; clear the timer 1 flag
        txa
        pha
        tya
        pha
        jsr MUSFRAME
        jsr MUS_CONVERT
        inc ticks
        pla
        tay
        pla
        tax
        lda $FC
        rti
@old:   jmp (oldirq)

MUS_SONGEND:                    ; the last pass of a travel song is over (the C64 ends the song's effect here)
        rts

; the status lines (rows 19-23)
STATUS: lda #31
        jsr OSWRCH
        lda #0
        jsr OSWRCH
        lda #19
        jsr OSWRCH
        lda mus_on
        bne @on
        ldx #<TXT_STOP
        ldy #>TXT_STOP
        jsr PRINT
        jmp @flags
@on:    lda kind
        bne @c
        ldx #<TXT_TRAV
        ldy #>TXT_TRAV
        jsr PRINT
        lda mcur
        clc
        adc #'1'
        jsr OSWRCH
        ldx #<TXT_PASS
        ldy #>TXT_PASS
        jsr PRINT
        lda #'9'
        sec
        sbc mrep
        jsr OSWRCH
        ldx #<TXT_OF8
        ldy #>TXT_OF8
        jsr PRINT
        jmp @flags
@c:     ldx #<TXT_COMB
        ldy #>TXT_COMB
        jsr PRINT
        lda mcur
        clc
        adc #'1'
        jsr OSWRCH
        ldx #<TXT_PAD
        ldy #>TXT_PAD
        jsr PRINT
@flags: ldx #<TXT_SND
        ldy #>TXT_SND
        jsr PRINT
        lda msnd
        cmp #$C0
        beq :+
        ldx #<TXT_OFF
        ldy #>TXT_OFF
        bne :++
:       ldx #<TXT_ON
        ldy #>TXT_ON
:       jsr PRINT
        ldx #<TXT_FIL
        ldy #>TXT_FIL
        jsr PRINT
        lda MUS_FMUTE
        bne :+
        ldx #<TXT_HEARD
        ldy #>TXT_HEARD
        bne :++
:       ldx #<TXT_MUTED
        ldy #>TXT_MUTED
:       jsr PRINT
        ldx #<TXT_PIT
        ldy #>TXT_PIT
        jsr PRINT
        lda MUS_PITCH
        bne :+
        ldx #<TXT_NTSC
        ldy #>TXT_NTSC
        bne :++
:       ldx #<TXT_PAL
        ldy #>TXT_PAL
:       jmp PRINT

; print the zero-terminated string at X/Y
PRINT:  stx SP
        sty SP+1
        ldy #0
:       lda (SP),y
        beq @r
        jsr OSWRCH
        iny
        bne :-
        inc SP+1
        bne :-
@r:     rts

TXT_MENU:
        .byte 134,"Bard's Tale - the C64 music",13,10
        .byte 134,"SID player translated, SN76489 output",13,10,13,10
        .byte 131,"Travel songs (8 passes, as on the C64)",13,10
        .byte "  1 Falkentyne's Fury",13,10
        .byte "  2 The Seeker's Ballad",13,10
        .byte "  3 Wayland's Watch",13,10
        .byte "  4 Badh'r Kilnfest",13,10
        .byte "  5 The Traveller's Tune",13,10
        .byte "  6 Lucklaran",13,10,13,10
        .byte 131,"Combat songs 1-6:  Q W E R T Y",13,10,13,10
        .byte 130,"0/SPACE stop   V sound on/off",13,10
        .byte 130,"F filter-routed voice   P NTSC/PAL",13,10,0
TXT_STOP:  .byte "Stopped                       ",13,10,0
TXT_TRAV:  .byte "Playing travel song ",0
TXT_PASS:  .byte "  pass ",0
TXT_OF8:   .byte "/8 ",13,10,0
TXT_COMB:  .byte "Playing combat song ",0
TXT_PAD:   .byte "          ",13,10,0
TXT_SND:   .byte "Sound (V): ",0
TXT_ON:    .byte "on ",13,10,0
TXT_OFF:   .byte "off",13,10,0
TXT_FIL:   .byte "Filter-routed voice (F): ",0
TXT_MUTED: .byte "muted (as the C64 code)",13,10,0
TXT_HEARD: .byte "heard                  ",13,10,0
TXT_PIT:   .byte "Pitch (P): ",0
TXT_NTSC:  .byte "NTSC C64",0
TXT_PAL:   .byte "PAL C64 ",0

.include "music.s"
.include "musconv.s"
