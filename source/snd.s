; Bard's Tale BBC Master port - sound: the C64's music (bank 7, musgame.s) driven from a 60 Hz User VIA timer interrupt (the C64 runs its player from the KERNAL's
; 60 Hz interrupt), the C64's beeps (EA3 $191D) played straight on the SN76489's third channel, the V key, and the music held while the disc is read (the C64 mutes
; around disc access too, EA4 $7B4D).  Resident (MID).
.segment "CODE"

MZP    = $3E                    ; the player's stream pointer (the C64's $E5/$E6), $3E/$3F: free BASIC workspace ($00-$3F; $40/$41 is events.s's pV)
UVIA   = $FE60
IRQ1V  = $0204
MOSCLI = $FFF7
MUSBANK = 7

mbusy:  .byte 1                 ; > 0: no music this tick (until SNDINIT; the disc being read)
sndon:  .byte 1                 ; the V key (the C64's L7663): 0 = sound off
.pushseg
.segment "BSSC"                         ; (variables in free RAM, cleared by INIT: mid.s CLRBSS)
oldirq: .res 2 
.popseg

; SNDINIT (once, from INIT) is in mid.s's INIT segment: page 4, run once at the start

; ---- the palette split (user's choice 2026-11-19): Mode 1 has 4 colours for the whole screen; a picture (or the dungeon) changes logical 1 / 2, and the frame,
; the key legend and the roster bars used to change with it.  At each vertical sync (System VIA CA1, raised as CRTC row R7 = 34 starts: 40 lines before display
; line 0 - b-em video.c) the top's colours go to the video ULA and User VIA timer 2 is started; 238 lines later (display line 198: the frame's last coloured line
; is 195, the legend's first coloured pixel is on line 201 - a window of about 320 us) its interrupt writes the game's red / blue for the legend and the roster.
; Nothing happens while the top has the game's colours.  ULA palette byte = index * 16 + (physical EOR 7); Mode 1 logical 1 = indices 2 3 6 7, 2 = 8 9 12 13.
; Late interrupts (code with interrupts off) move the switch: the bottom edge can flicker then.
T2LEN  = 238 * 64 - 20          ; (less the time to get here from the sync)
ptop1:  .byte 1 ^ 7             ; the top's physical colours for logical 1 / 2 (EOR 7), set by SETPAL (mid.s)
ptop2:  .byte 4 ^ 7
.pushseg
.segment "BSSC"                         ; (variables in free RAM, cleared by INIT: mid.s CLRBSS)
pw1: .res 1 
.popseg
.pushseg
.segment "BSSC"                         ; (variables in free RAM, cleared by INIT: mid.s CLRBSS)
pw2: .res 1 
.popseg
PIDX1:  .byte $20,$30,$60,$70
PIDX2:  .byte $80,$90,$C0,$D0
PALW:   ldx #3
@l:     lda PIDX1,x
        ora pw1
        sta $FE21
        lda PIDX2,x
        ora pw2
        sta $FE21
        dex
        bpl @l
        rts

; IRQ1V (A is in $FC): the vertical sync (the palette split), timer 2 (the bottom's colours), timer 1 (the music in bank 7)
SNDIRQ: lda $FE4D
        and #2
        beq @u
        lda ptop1               ; the vertical sync: the OS clears it after us (jmp (oldirq))
        cmp #1 ^ 7
        bne @sp
        lda ptop2
        cmp #4 ^ 7
        beq @os
@sp:    txa
        pha
        lda ptop1
        sta pw1
        lda ptop2
        sta pw2
        jsr PALW
        lda #<T2LEN
        sta UVIA+$08
        lda #>T2LEN
        sta UVIA+$09            ; (starts timer 2)
        pla
        tax
@os:    jmp (oldirq)
@u:     lda UVIA+$0D
        and #$20
        beq @t1
        lda UVIA+$08            ; (clears the flag)
        txa
        pha
        lda #1 ^ 7
        sta pw1
        lda #4 ^ 7
        sta pw2
        jsr PALW
        pla
        tax
        lda $FC
        rti
@t1:    lda UVIA+$0D
        and #$40
        bne :+
        jmp (oldirq)
:       lda UVIA+$04            ; (clears the flag)
        lda mbusy
        bne @x
        txa
        pha
        tya
        pha
        lda ROMSEL_SH
        pha
        lda #MUSBANK
        sta ROMSEL_SH
        sta ROMSEL
        jsr MUSFRAME
        jsr MUS_CONVERT
        pla
        sta ROMSEL_SH
        sta ROMSEL
        pla
        tay
        pla
        tax
@x:     lda $FC
        rti

; call the bank-7 routine at a/y with x as its A (interrupts off meanwhile; the bank in force is restored)
.pushseg
.segment "BSSC"                         ; (variables in free RAM, cleared by INIT: mid.s CLRBSS)
c7a: .res 2 
.popseg
CALL7:  sta c7a
        sty c7a+1
        php
        sei
        lda ROMSEL_SH
        pha
        lda #MUSBANK
        sta ROMSEL_SH
        sta ROMSEL
        txa
        jsr @go
        tax
        pla
        sta ROMSEL_SH
        sta ROMSEL
        txa
        plp
        rts
@go:    jmp (c7a)

; a travel song: a = tune 0-5 (the C64 L46EE: $E9 = tune, L74AA, $E7 = 8)
MPLAY:  tax
        lda #<MUSPLAY7
        ldy #>MUSPLAY7
        jmp CALL7
; the travel song again from the start of its pass, the passes left kept (after a fight, L4D52)
MAGAIN: lda #<MUSAGAIN7
        ldy #>MUSAGAIN7
        jmp CALL7
; silence (L7371)
MSTOP:  lda #<MUSSTOP
        ldy #>MUSSTOP
        jmp CALL7
; a combat song: a = tune 0-5; the fight waits until it is over (EA4 $6041 / $6049)
MCOMBAT:tax
        lda #<MUSCOMB
        ldy #>MUSCOMB
        jsr CALL7
        lda mbusy               ; (no interrupt running the music - before SNDINIT, or the simulator: no waiting)
        bne @r
@w:     lda #<MUSON7
        ldy #>MUSON7
        jsr CALL7
        txa
        bne @w
@r:     rts
; the V key (L4715): sound on / off
MVKEY:  lda sndon
        eor #1
        sta sndon
        lda #<MUSVKEY
        ldy #>MUSVKEY
        jmp CALL7

; a beep (EA3 $191D: voice 3, sawtooth, attack 0 / decay 9, frequency high byte P, gate on for L * 256 short loops, ~1.75 ms each): x = which -
; 0 a wall in the city (nm09: P $8C, L 6), 1 the click of a step or a turn in the city ($F0, 2), 2 a wall in the dungeon (nm02: $C8, 8),
; 3 a secret door at hand (state 2: $28, 4).  SN period = 125000 / (P * 256 * 1022727 / 2^24) = 8010 / P.  Nothing while the sound is off.
BEEPN:  .byte 57, 33, 40, 200, 200
BEEPL:  .byte 6, 2, 8, 4, 3             ; (4: a dungeon trap, nm1d: $28, 3)
BEEP:   lda sndon
        beq @r
        php
        sei
        jsr SN_BEGIN
        lda BEEPN,x
        pha
        and #15
        ora #$C0
        jsr SN_OUT
        pla
        lsr
        lsr
        lsr
        lsr
        jsr SN_OUT
        lda #$D0                ; full loudness
        jsr SN_OUT
        jsr SN_END
        plp
        lda BEEPL,x
        tax
@l:     ldy #0                  ; ~1.75 ms: 256 * 7 cycles of 1 MHz on the C64 = 3500 cycles here
@i:     nop
        nop
        nop
        nop
        dey
        bne @i
        dex
        bne @l
        php
        sei
        jsr SN_BEGIN
        lda #$DF
        jsr SN_OUT
        jsr SN_END
        plp                     ; (channel 3 silent again - what the converter has on record for the music's voice 3)
@r:     rts

; the game's *commands (disc reads): the music held and the chip silent meanwhile, the converter reset after
OSCLI:  inc mbusy
        pha
        php
        sei
        jsr SN_BEGIN
        jsr SN_SILENCE
        jsr SN_END
        plp
        pla
        jsr MOSCLI
        php
        pha
        lda #<MUS_RESET
        ldy #>MUS_RESET
        jsr CALL7
        dec mbusy
        pla
        plp
        rts

; the SN76489 through the System VIA's port A (slow data bus) and latch bit 0 (/WE); port A is the keyboard's too, so with interrupts off
SN_BEGIN:
        lda #$FF
        sta $FE43
        rts
SN_END: lda #$7F
        sta $FE43
        rts
SN_OUT: sta $FE41
        lda #0
        sta $FE40
        nop                     ; /WE low for at least 8 us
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

; ---- bank 7 (above the fight's save area): the player, its data and the converter ----
.segment "MUS7"
MUSPLAY7:
        sta mcur
        jsr MUSTRAV
        lda #8
        sta mrep
        rts
MUSAGAIN7:
        lda mcur
        jmp MUSTRAV
MUSON7: lda mus_on
        rts
MUS_SONGEND:                    ; (L4959, from the interrupt: song.s TSTICK ends the song's effects)
        lda #1
        sta tsend
        rts
MUSGAME = 1
.include "music.s"
.include "musconv.s"
