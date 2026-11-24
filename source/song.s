; Bard's Tale BBC Master port - the Bard's travel songs: (B) outside a fight (C64 EA4 $462F-$470D, L4915, L4959, L4EBC, L724D; Z80 play_song).
; Resident (MID).  A travel song plays while its music does: on the C64 the tune is repeated 8 times ($E7) and the song ends with the last pass
; (L4959): the C64's music plays here too (snd.s), its last pass ends the song (MUS_SONGEND -> tsend -> TSTICK).
; A fight stops the music and remembers it ($EA); afterwards
; the tune starts again from the beginning of the pass it was in (L4D52 restarts it without touching $E7).
; Effects (strength = SONGSCALE[c_copy], the C64's L4943 / L4FD0):
;   tune 2 (The Seeker's Ballad): a light while it plays (L4915 -> light_the_light; see SONGLIGHT)
;   tune 4 (Badh'r Kilnfest): the singer regenerates hit points as with an item of effect 1 (L7272, clock.s REGENEQUIP)
;   tune 5 (The Traveller's Tune): the party's armour class + strength while it plays ($25: in the C64's armour class sum, so in fights too)
;   tune 1 (Falkentyne's Fury): a fight that starts while it plays gives every blow + strength damage for that fight ($41, L4EBC)
;   tune 6 (Lucklaran): a fight that starts while it plays starts with the party's defence bonus = strength ($83, L4EBC)
;   tune 3 (Wayland's Watch): nothing outside a fight.
.segment "CODE"

SONGSCALE: .byte 1,1,2,2,2,3,3,4         ; DAYPART_DMG_SCALE / C64 L4943, L4FD0, L60B5: a song's strength by the visible daypart
tsong:  .byte $FF                       ; the travel song playing: tune 0-5 ($E9), $FF = none
.pushseg
.segment "BSSC"                         ; (variables in free RAM, cleared by INIT: mid.s CLRBSS)
tsing: .res 1 ; the singer's slot ($F4)
.popseg
cspeed: .byte 5                         ; the combat speed (fight.s PACE; the C64's $88, set to 5 at start, kept between fights)
.pushseg
.segment "BSSC"                         ; (variables in free RAM, cleared by INIT: mid.s CLRBSS)
tsend: .res 1 ; the music says the song's last pass is over (MUS_SONGEND, from the interrupt)
.popseg
.pushseg
.segment "BSSC"                         ; (variables in free RAM, cleared by INIT: mid.s CLRBSS)
tspau: .res 1 ; 1 = stopped by a fight (the C64's $EA)
.popseg
.pushseg
.segment "BSSC"                         ; (variables in free RAM, cleared by INIT: mid.s CLRBSS)
tsac: .res 1 ; The Traveller's Tune: the party's armour class bonus while it plays ($25)
.popseg
.pushseg
.segment "BSSC"                         ; (variables in free RAM, cleared by INIT: mid.s CLRBSS)
tsdmg: .res 1 ; Falkentyne's Fury carried into this fight: damage on every blow ($41)
.popseg

; a Bard (class 6) with an instrument in his hands (an item of type 6, state 1): carry clear = yes.  pH = the hero
BARDOK: ldy #CH_CLASS
        lda (pH),y
        cmp #6
        beq INSTROK
        sec
        rts
; an instrument in his hands: carry clear = yes (L72F4)
INSTROK:ldx #0
@i:     txa
        asl
        clc
        adc #CH_INV
        tay
        lda (pH),y
        cmp #1
        bne @n
        iny
        lda (pH),y
        beq @n
        tay
        lda B4_SPEC,y
        and #$0F
        cmp #6
        beq @yes
@n:     inx
        cpx #8
        bne @i
        sec
        rts
@yes:   clc
        rts

.segment "CODE9"                        ; (&0900-&0AFF, loaded by the loader: snd.s / bt.cfg)
S_NBARD: .byte "He is not a bard!",0
S_NINST: .byte "He is not using an instrument!",0
S_NVOICE:.byte "He has lost his voice! Try a cool drink...",0

; (B) outside a fight (C64 EA4 $462F): who plays, then the tune; 0 stops the song that is playing
FIELDSONG:
        jsr CLRP
        ldx #<S_WHOP
        ldy #>S_WHOP
        jsr PRINTZ6
        jsr ENTERHERO
        bcs @x
        ldx hb
        jsr HEROPTR
        ldy #0
        lda (pH),y
        beq @x
        ldy #CH_STATUS                  ; dead, stoned, paralysed: nothing ($464C)
        lda (pH),y
        cmp #3
        bcc :+
        cmp #6
        bcc @x
:       ldy #CH_CLASS
        lda (pH),y
        cmp #6
        beq :+
        ldx #<S_NBARD
        ldy #>S_NBARD
        bne @say2
:       jsr INSTROK
        bcc @ins
        ldx #<S_NINST
        ldy #>S_NINST
@say2:  jmp @say
@x:     jmp @r
@ins:   lda #5                          ; a magical instrument sings for free; otherwise one of his songs (spent before the tune is chosen, as the original)
        jsr EQUIPPED
        bne @free
        ldx hb
        jsr HEROPTR
        ldy #CH_BARD
        lda (pH),y
        bne :+
        ldx #<S_NVOICE
        ldy #>S_NVOICE
        bne @say
:       sec
        sbc #1
        sta (pH),y
@free:  jsr CLRP
        lda #1
        jsr PMAIN                       ; "Play tune"
        lda #$44
        jsr PMAIN                       ; "(1-6)"
        jsr GETKEY
        cmp #'0'
        bne :+
        jsr TSSTOP                      ; 0: the song stops
        jmp @r
:       sec
        sbc #'1'
        cmp #6
        bcs @r                          ; (any other key: the song is spent and nothing plays)
        pha
        jsr TSSTOP                      ; a new song replaces the one playing
        pla
        sta tsong
        lda hb
        sta tsing
        lda #0
        sta tspau
        sta tsend
        lda tsong
        jsr MPLAY                       ; (snd.s: the tune, 8 passes)
        ldx c_copy
        lda SONGSCALE,x
        ldx tsong
        cpx #1
        bne :+
        jsr SONGLIGHT                   ; The Seeker's Ballad
        ldx #<S_DOTS
        ldy #>S_DOTS
        jsr SAYLINE
        jmp @r
:       cpx #4
        bne @r
        sta tsac                        ; The Traveller's Tune
        jmp @r
@say:   jsr PS
        jsr NEWLINE
        jsr ANYKEY
@r:     jmp ROSTER

.segment "CODE"
; the light of The Seeker's Ballad: a = strength 1-4.  Both originals pass SPELL_HANDLER_PARAM[strength + 7] (the parameters of MAST LERE LEVI WAST:
; 0 1 0 4) to light_the_light, which then uses the lights of MAFL / LERE / MAFL / GRRE; the C64's light tables have four more entries (8-11:
; distance 2-5, reveal 0 / 16 / 24 / 32, duration 32-56) that nothing else uses - the song's own lights.  ORIGINAL BUG FIXED: entry strength + 7.
SONGLIGHT:
        clc
        adc #7
        sta spparam
        jmp SPLIGHTQ

; a clock tick (CLOCKTICK): the music has played the song's last pass (L4959) - its effects end
TSTICK: lda tsend
        beq @r
        lda #0
        sta tsend
        jmp TSSTOP
@r:     rts

; the song stops (L4959 / L494B): its effects end - The Seeker's Ballad's light goes out ($7C, $D8), The Traveller's Tune's armour class goes
TSSTOP: lda tsong
        bmi @r
        jsr MSTOP                       ; (its music too)
        lda tsong
        cmp #1
        bne :+
        lda #0
        sta eff1f
        sta dlight
:       lda #0
        sta tsac
        sta tspau
        lda #$FF
        sta tsong
        lda #1
        sta rdraw
@r:     rts

; a fight starts (L49B9 / L4EBC): the music stops; Falkentyne's Fury and Lucklaran set this fight's damage / defence bonus.  (defbon: cleared at
; every fight's start, as the C64's $83 - ANMA's bonus no longer outlives its fight.)
TSFIGHT:lda #0
        sta tsdmg
        sta defbon
        lda tsong
        bmi @r
        jsr MSTOP                       ; (the C64 stops the music, L49C0, and remembers it)
        lda #1
        sta tspau
        ldx c_copy
        lda SONGSCALE,x
        ldx tsong
        bne :+
        sta tsdmg
        rts
:       cpx #5
        bne @r
        sta defbon
@r:     rts

; the fight is over (L4D52): the song goes on from the start of its pass - unless its singer was struck down or turned to stone (L5747 stops it then)
TSAFTER:lda #0
        sta tsdmg
        lda tsong
        bmi @r
        lda tspau                       ; (only a song a fight stopped: a wandering creature that joins or leaves is no fight)
        beq @r
        ldx tsing
        jsr HEROPTR
        ldy #0
        lda (pH),y
        beq @stop
        ldy #CH_STATUS
        lda (pH),y
        cmp #3
        beq @stop
        cmp #4
        beq @stop
        lda #0
        sta tspau
        jmp MAGAIN                      ; (snd.s: the tune from the start of its pass, the passes left kept - L4D58)
@stop:  jmp TSSTOP
@r:     rts

; Badh'r Kilnfest on the road: is hero tn its singer?  Carry set = yes (REGENEQUIP regenerates him like an item of effect 1, L7272)
TSKILN: lda tsong
        cmp #3
        bne @n
        lda tspau
        bne @n
        lda tn
        cmp tsing
        bne @n
        sec
        rts
@n:     clc
        rts

.pushseg
.segment "STRK"                         ; (ANDY &8900: printed through COPY6 - moved here 2026-11-21 for room)
S_WHOP:  .byte "Who will play? (1-6)",0
.popseg