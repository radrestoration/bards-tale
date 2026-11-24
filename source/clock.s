; Bard's Tale BBC Master port - the game clock (process_game_turn / process_daynight / regenerate_hp_sp / process_poison).
; The original ticks from the 50 Hz frame interrupt while the game is not paused; here GETKEY ticks it once per 20 ms of waiting for a key
; (menus waiting for a key are not "paused" in the original either), so time passes in shops and menus.  Counter values and rules as in the source.
.segment "CODE2"

c_inner:  .byte 10                      ; VAR_DAY_INNER (frames)
c_octr:   .byte 10                      ; VAR_DAY_OUTER_CTR
c_outer:  .byte 31                      ; VAR_DAY_OUTER
.pushseg
.segment "BSSD"                         ; (variables in free RAM, page 9: cleared by INIT)
c_part: .res 1 ; VAR_DAY_PART: 0 = day, 1 = night
.popseg
.pushseg
.segment "BSSD"                         ; (variables in free RAM, page 9: cleared by INIT)
c_copy: .res 1 ; VAR_COPY_DAYPART: the visible daypart (frozen underground)
.popseg
c_mid:    .byte 80                      ; VAR_DAY_MID_CTR
c_ictr:   .byte 32                      ; VAR_DAY_INNER_CTR
.pushseg
.segment "BSSD"                         ; (variables in free RAM, page 9: cleared by INIT)
c_tchk: .res 1 ; VAR_DAY_TIMER_CHK
.popseg
.pushseg
.segment "BSSD"                         ; (variables in free RAM, page 9: cleared by INIT)
c_night: .res 1 ; VAR_NIGHT_TIMER
.popseg
.pushseg
.segment "BSSD"                         ; (variables in free RAM, page 9: cleared by INIT)
dunder: .res 1 ; VAR_UNDERGROUND
.popseg
.pushseg
.segment "BSSD"                         ; (variables in free RAM, page 9: cleared by INIT)
eff1f: .res 1 ; timed effect slots (0 inactive, $FF permanent): light, reveal, ...
.popseg
.pushseg
.segment "BSSD"                         ; (variables in free RAM, page 9: cleared by INIT)
eff20: .res 1 
.popseg
.pushseg
.segment "BSSD"                         ; (variables in free RAM, page 9: cleared by INIT)
eff21: .res 1 
.popseg
.pushseg
.segment "BSSD"                         ; (variables in free RAM, page 9: cleared by INIT)
eff22: .res 1 
.popseg
.pushseg
.segment "BSSD"                         ; (variables in free RAM, page 9: cleared by INIT)
eff23: .res 1 
.popseg
.pushseg
.segment "BSSD"                         ; (variables in free RAM, page 9: cleared by INIT)
eff28: .res 1 
.popseg
.pushseg
.segment "BSSD"                         ; (variables in free RAM, page 9: cleared by INIT)
rdraw: .res 1 ; the roster needs a redraw (VAR_REDRAW_STATS)
.popseg
POISONTAB: .byte 1, 2, 4, 6, 8, 10, 16, 20           ; DICE_SIDES_TABLE: poison damage per daypart

; one frame of game time
CLOCKTICK:
        jsr TSTICK                      ; (song.s: a travel song's music runs on)
        dec c_inner
        beq @a
        rts
@a:     jsr ICONTICK                    ; (the icons: the end of the C64's clock tick, EA3 L1CC2)
        lda #10
        sta c_inner
        dec c_octr
        beq @b
        jmp @mid
@b:     dec c_outer
        beq @reset
        lda c_outer
        cmp #15
        beq @flip
        jmp @age
@reset: lda #31
        sta c_outer
@flip:  lda c_part                      ; dawn / dusk: flip day and night
        eor #1
        sta c_part
        lda dunder
        bne @age                        ; underground the visible daypart is left as it was
        lda c_part
        sta c_copy
@age:   lda eff1f                       ; timed effects: light
        beq @a20
        cmp #$FF
        beq @a20
        dec eff1f
        bne @a20
        lda #0
        sta dlight                      ; the light goes out
        sta reveal
@a20:   lda eff20
        beq @a28
        cmp #$FF
        beq @a28
        dec eff20
@a28:   lda eff28
        beq @a21
        dec eff28
@a21:   lda eff21
        beq @a22
        cmp #$FF
        beq @a22
        dec eff21
@a22:   lda eff22
        beq @a23
        cmp #$FF
        beq @a23
        dec eff22
@a23:   lda eff23
        beq @mid
        cmp #$FF
        beq @mid
        dec eff23
@mid:   dec c_mid
        bne @ictr
        lda #80
        sta c_mid
        lda c_tchk
        bne @ictr
        jsr REGENEQUIP
        lda c_night
        bne @daybreak
        lda dunder
        bne @ictr
        lda c_part
        bne @ictr
@daybreak:
        ldx #$34
        jsr REGENALL                    ; regenerate_hp_sp
@ictr:  dec c_ictr
        beq @p
        rts
@p:     lda #32
        sta c_ictr
        lda c_tchk
        bne @r
        jsr POISON
@r:     rts
.pushseg
.segment "BSSD"                         ; (variables in free RAM, page 9: cleared by INIT)
reveal: .res 1 ; VAR_REVEAL_SECRET
.popseg

; regenerate the pair at +x (maximum) / +x+2 (current) by one point for every eligible hero (regen_stat_all_heroes): $34 = spell points, $30 = hit points
REGENALL:
        stx tmp4
        lda #6
        sta tn
@h:     ldx tn
        jsr HEROPTR
        ldy #0
        lda (pH),y
        beq @n                          ; no hero
        ldy #CH_STATUS
        lda (pH),y
        cmp #3
        beq @n                          ; dead and stoned heroes do not regenerate
        cmp #4
        beq @n
        jsr REGEN1
@n:     dec tn
        bne @h
        lda #1
        sta rdraw
        rts
REGEN1: lda tmp4                        ; pH = hero, tmp4 = offset of the maximum
        clc
        adc #2
        tay
        lda (pH),y                      ; current high
        sta tmp3
        lda tmp4
        tay
        lda (pH),y                      ; maximum high
        cmp tmp3
        bne @inc
        lda tmp4
        clc
        adc #3
        tay
        lda (pH),y                      ; current low
        sta tmp3
        lda tmp4
        clc
        adc #1
        tay
        lda (pH),y                      ; maximum low
        cmp tmp3
        beq @done
@inc:   lda tmp4
        clc
        adc #3
        tay
        lda (pH),y
        clc
        adc #1
        sta (pH),y
        bne @done
        dey
        lda (pH),y
        clc
        adc #1
        sta (pH),y
@done:  rts
; items that regenerate (effect 2 -> pair $34, effect 1 -> pair $30), for every hero that wears one (regen_equipped_effects; no regeneration spell yet)
REGENEQUIP:
        lda #6
        sta tn
@h:     ldx tn
        jsr HEROPTR
        ldy #0
        lda (pH),y
        beq @n
        lda #2
        jsr EQUIPPED                    ; a = 1 if an equipped item has effect 2
        beq @e1
        lda #$34
        sta tmp4
        jsr REGEN1
        jmp @n
@e1:    jsr TSKILN                      ; (song.s: Badh'r Kilnfest's singer, as with an item of effect 1)
        bcs @hp
        lda #1
        jsr EQUIPPED
        beq @n
@hp:    lda #$30
        sta tmp4
        jsr REGEN1
@n:     dec tn
        bne @h
        lda #1
        sta rdraw
        rts
; pH hero: a = 1 if he wears an item (state 1) whose effect is in a
EQUIPPED:
        sta tmp3
        ldy #CH_INV
        ldx #8
@i:     lda (pH),y
        cmp #1
        bne @n
        iny
        lda (pH),y
        dey
        beq @n
        stx stk
        tax
        lda B4_EFFECT,x
        ldx stk
        cmp tmp3
        beq @y
@n:     iny
        iny
        dex
        bne @i
        lda #0
        rts
@y:     lda #1
        rts
; every poisoned hero loses hit points per tick (process_poison): amount by daypart; below zero = dead
POISON: lda #6
        sta tn
@h:     ldx tn
        jsr HEROPTR
        ldy #0
        lda (pH),y
        beq @n
        ldy #CH_STATUS
        lda (pH),y
        cmp #1
        bne @n
        ldx c_copy
        lda POISONTAB,x
        sta tmp3
        ldy #CH_COND_LO
        lda (pH),y
        sec
        sbc tmp3
        sta (pH),y
        dey
        lda (pH),y
        sbc #0
        sta (pH),y
        bcs @n
        lda #0                          ; underflow: condition 0 and dead
        sta (pH),y
        iny
        sta (pH),y
        ldy #CH_STATUS
        lda #3
        sta (pH),y
@n:     dec tn
        bne @h
        lda #1
        sta rdraw
        rts

; the roster is redrawn from here at a safe moment, with the text cursor put back where the foreground left it
ROSTERSAFE:
        lda rdraw
        beq @r
        lda #0
        sta rdraw
        jsr SAVECUR                     ; the text cursor (pixel column and row) of the foreground
        jsr ROSTER                      ; (leaves the window set, cursor at its home)
        jsr RESTCUR
@r:     rts

; a key, ticking the clock every 20 ms while waiting (OSBYTE 129 with a 2 cs timeout); preserves x and y
GETKEY: stx gk_x
        sty gk_y
@w:     lda #129
        ldx #2
        ldy #0
        jsr OSBYTE
        cpy #$FF
        beq @t
        txa                             ; the key
        ldx gk_x
        ldy gk_y
        rts
@t:     jsr CLOCKTICK
        jsr ROSTERSAFE
        lda idleamb                     ; the walking loops only: the C64's timed key wait ($1955 / $19C1) gives up now and then and the caller starts a fight
        beq @w
        lda encon
        beq @w
        jsr RND
        cmp #0
        bne @wd                         ; 1 in 256 ...
        jsr RND
        cmp #24
        bcs @wd                         ; ... and 24 in 256: about 1 per 2730 ticks of 20 ms = one ambush per 55 s of idling (the C64 passes the 1/2048 test once per 27 ms)
        ldx gk_x
        ldy gk_y
        lda #0                          ; a = 0: no key, an ambush
        rts
@wd:    lda dunder                      ; underground only: the level's hook_gamecycle, a wandering creature, rolled 1 in 64 and 1 in 128 per frame (1 in 8192, as in the Z80 game_cycle)
        beq @w
        jsr RND
        and #$3F
        bne @w
        jsr RND
        and #$7F
        bne @w
        ldx gk_x
        ldy gk_y
        lda #1                          ; a = 1: no key, a wandering creature
        rts
.pushseg
.segment "BSSD"                         ; (variables in free RAM, page 9: cleared by INIT)
idleamb: .res 1 ; 1 while the walking loop waits for a key
.popseg
; ESCAPE while walking (C64 EA4 $45D9: L1EE5 clears the text window, L1AD2 prints "[Pausing]" and waits for a key with L09DF set - the interrupt's game
; clock stands still).  OSRDCH waits without CLOCKTICK; the music's interrupt goes on.  The callers redraw afterwards (the C64's city / dungeon loop does).
WPAUSE: jsr CLRP
        ldx #<S_PAUSE
        ldy #>S_PAUSE
        jsr PS6
        jmp OSRDCH
; "OUCH!" - the dungeon's first wall bump since a step / turn (C64 nm02 LB744): three ever larger pictures over the view, centred, with a short wait
; between them; it stays until the next redraw.  The pixels replace the view's where non-zero (the C64 masks with not (b or b << 1), which also
; clears the low bit of a blank pixel left of a set one - not reproduced).  Data: build/data/ouch.inc (in &0900-&0AFF).
OUCH:   lda #1
        sta drawmode
        lda #0
        sta opqp
        sta opqp+1
        ldx #2
@p:     stx ouchk
        lda OUCHLO,x
        sta inkp
        lda OUCHHI,x
        sta inkp+1
        lda OUCHW,x
        sta spr_e
        lda OUCHH,x
        sta spr_h
        lda OUCHX,x
        sta spr_x0
        lda OUCHY,x
        sta spr_y0
        jsr DRAW_SPRITE
        ldx ouchk
        beq @d                          ; the large one drawn: done
        dex
        lda OUCHD,x                     ; (x = 1: after the small one, 0: after the middle one)
        sta ouchk+1
@w:     lda #19                         ; (OSBYTE 19 returns junk in X and Y: the counters are in memory)
        jsr OSBYTE
        dec ouchk+1
        bne @w
        ldx ouchk
        dex
        jmp @p
@d:     lda #0
        sta drawmode
        rts
OUCHLO: .lobytes OUCH0, OUCH1, OUCH2
OUCHHI: .hibytes OUCH0, OUCH1, OUCH2
OUCHW:  .byte OUCH0_W, OUCH1_W, OUCH2_W
OUCHH:  .byte OUCH0_H, OUCH1_H, OUCH2_H
OUCHX:  .byte OUCH0_X, OUCH1_X, OUCH2_X
OUCHY:  .byte OUCH0_Y, OUCH1_Y, OUCH2_Y
.pushseg
.segment "CODE9"
.include "ouch.inc"
.popseg
.pushseg
.segment "BSSD"
ouchk:  .res 2
.popseg
; the walking loops' key wait: Z set (a = 0) = the wait ended in an ambush
GETWALK:lda #1
        sta idleamb
        jsr GETKEY
        pha
        lda #0
        sta idleamb
        pla
        rts
.pushseg
.segment "BSSD"                         ; (variables in free RAM, page 9: cleared by INIT)
gk_x: .res 1 
.popseg
.pushseg
.segment "BSSD"                         ; (variables in free RAM, page 9: cleared by INIT)
gk_y: .res 1 
.popseg

.pushseg
.segment "STRK"                         ; (ANDY &8900: printed through COPY6 - moved here 2026-11-21 for room)
S_PAUSE:.byte "[Pausing]",0
.popseg
; ---- the active-spell icons (C64 EA4 $70C1..$71BE, run at the end of every game-clock tick, EA3 L1CC2): the torch (the light, eff1f), levitation (eff20),
; the compass (eff21, its picture by facing), the eye (eff22), the shield (eff23).  On the C64 a column right of the view (cell columns 16-18); here a strip in
; the message panel's bottom three rows (21-23: the panel's text window ends at row 20), the five side by side, 3 cells each.  Pictures and frame timing are the
; C64's (EA4 $99A6..$9D06: tools/make_data.py, ICONA in ANDY, ICONB in bank 6); each multicolour pixel is two Mode 1 pixels, its value the game's logical
; colour (1 red, 2 blue, 3 white: the C64 colours of those frame cells are not reproduced, nor the torch's colour by the light's strength, EA4 L96FC) ----
.pushseg
.segment "CODE2"
.assert eff23 = eff1f + 4, error, "the icons read the effect timers by index"
ICOL:   .byte 24,27,30,33,36            ; cell column per icon: torch, levitation, compass, eye, shield
ITOP:   .byte 1,5,4,6,4                 ; first line in the 24-line strip (the heights centred)
IRLO:   .byte <(SCR+21*CELLROW), <(SCR+22*CELLROW), <(SCR+23*CELLROW)
IRHI:   .byte >(SCR+21*CELLROW), >(SCR+22*CELLROW), >(SCR+23*CELLROW)
INIB:   .byte $00,$03,$30,$33,$0C,$0F,$3C,$3F,$C0,$C3,$F0,$F3,$CC,$CF,$FC,$FF     ; two multicolour pixels -> one Mode 1 byte (each pixel doubled)
idirty: .byte 0                         ; 1: the frame was drawn again (DRAWCHROME) - every icon again, or its box cleared
icx:    .byte 0
ilen:   .byte 0
iclr:   .byte 0
iy:     .byte 0
icl:    .byte 0
ich:    .byte 0
ii:     .byte 0
ICLEAR: php
        sei
        lda #24*3
        sta ilen
        lda #1
IPL:    sta iclr
        lda ACCCON
        ora #ACC_X
        sta ACCCON
        ldx icx
        lda #0
        ldy iclr
        bne :+
        lda ITOP,x
:       sta iy
        lda ICOL,x                      ; the column's offset in a row: 16 bytes a cell
        sta icl
        lda #0
        sta ich
        sta ii
        ldy #4
:       asl icl
        rol ich
        dey
        bne :-
@ln:    lda iy
        lsr
        lsr
        lsr
        tax                             ; the strip's row 0..2
        lda iy
        and #7
        clc
        adc IRLO,x
        sta pD
        lda IRHI,x
        adc #0
        sta pD+1
        lda pD
        clc
        adc icl
        sta pD
        lda pD+1
        adc ich
        sta pD+1
        ldy #0
@b:     lda #0
        ldx iclr
        bne :+
        ldx ii
        lda S6BUF,x
:       inc ii
        pha
        lsr
        lsr
        lsr
        lsr
        tax
        lda INIB,x
        sta (pD),y
        pla
        and #$0F
        tax
        lda INIB,x
        pha
        tya
        clc
        adc #8
        tay
        pla
        sta (pD),y
        tya
        clc
        adc #8
        tay
        cpy #48
        bne @b
        inc iy
        lda ii
        cmp ilen
        bne @ln
        lda ACCCON
        and #<~ACC_X
        sta ACCCON
        plp
        rts
.popseg
.pushseg
.segment "CODE2"
.pushseg
.segment "CODE9"                        ; (the icons' tables: room)
ILEN:   .byte 21*3,14*3,16*3,11*3,16*3  ; bytes per frame ($70F7 $15 lines, $7129 $0E, $715A $10, $7195 $0B, $71B3 $10)
IBLO:   .byte <ICONA, <(ICONA+$C0), <ICONB, <(ICONB+$F0), <(ICONB+$C0)
IBHI:   .byte >ICONA, >(ICONA+$C0), >ICONB, >(ICONB+$F0), >(ICONB+$C0)
INF:    .byte 3,5,4,6,1                 ; frames ($D5 mod 3, $77 mod 5, the facing, $7D mod 6, one)
IFST:   .byte 64,48,48,32,0             ; frame stride (L99A3, L999E, L999E, L9992)
EYED:   .byte 1,18,1,1,2,1              ; the eye's frame times in ticks (L9998)
.popseg
idrawn: .byte 0,0,0,0,0
ianim:  .byte 0,0,0,0,0
idly:   .byte 1
ICONTICK:
        lda widemode
        beq :+
        sta idirty                      ; (the shop's wide window covers the strip: all again when the panel is back)
        rts
:       ldx #4
@i:     stx icx
        lda eff1f,x
        bne @on
        lda idrawn,x
        ora idirty
        beq @nx
        lda #0
        sta idrawn,x
        jsr ICLEAR
        jmp @nx
@on:    sta idrawn,x
        cpx #2
        bne :+
        lda face                        ; the compass: its facing's picture
        jmp @have
:       cpx #3
        bne @step
        dec idly                        ; the eye: when its time is up
        bne @cur
@step:  inc ianim,x
        lda ianim,x
        cmp INF,x
        bcc :+
        lda #0
        sta ianim,x
:       cpx #3
        bne @cur
        ldy ianim,x
        lda EYED,y
        sta idly
@cur:   lda ianim,x
@have:  tay                             ; the frame's offset: index * stride (at most 192)
        lda #0
:       dey
        bmi :+
        clc
        adc IFST,x
        jmp :-
:       jsr IDRAW
@nx:    ldx icx
        dex
        bpl @i
        lda #0
        sta idirty
        rts
; icon icx, frame offset a: copied to S6BUF (ANDY and bank 6 paged: ROMSEL $86), then plotted
IDRAW:  clc
        adc IBLO,x
        sta pS
        lda IBHI,x
        adc #0
        sta pS+1
        lda ILEN,x
        sta ilen
        tay
        php
        sei
        lda ROMSEL_SH
        pha
        lda #$86
        sta ROMSEL_SH
        sta ROMSEL
        dey
:       lda (pS),y
        sta S6BUF,y
        dey
        bpl :-
        pla
        sta ROMSEL_SH
        sta ROMSEL
        lda #0
        jmp IPL
.popseg
