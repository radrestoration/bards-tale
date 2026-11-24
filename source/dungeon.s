; Bard's Tale BBC Master port - dungeon walking (demo: The Cellars, level 2).
; Ports of render_dungeon_view / maze_cell_addr / render_wall_face0..3 / draw_view_elements / draw_wall_column (upstream levels/level_NN/code/),
; handle_move_key, step_in_facing, handle_stairs.  Level data is exported by tools/make_dungeon.py (bank 7 = wall pieces, the rest copied to RAM).
.segment "CODE"
.include "dunlist.inc"

; level head loaded by `*LOAD DUNnn 6000` (layout in tools/make_dungeon.py): maze walls | maze features | piece records | parameters | level texts
DUNRAM   = $6000
DUN_MAZE1  = 484
DUN_PIECES = 968
DUN_PARAMS = 1608
DUN_EVENTS = 1672
DUN_TEXT   = DUN_EVENTS + 5 * 64 + 1   ; (tools/make_dungeon.py TEXT: the events block holds 64 records since 2026-11-19)
MZ0      = DUNRAM
MZ1      = DUNRAM + DUN_MAZE1
PIECES   = DUNRAM + DUN_PIECES
DUNEV    = DUNRAM + DUN_EVENTS          ; special cells: 5-byte records [type, y, x, p1, p2], $FF ends
TEXTT    = DUNRAM + DUN_TEXT
P_EXITX  = DUNRAM + DUN_PARAMS
P_EXITY  = P_EXITX + 1
P_EXITF  = P_EXITX + 2
P_STAIRF = P_EXITX + 3
P_LIST   = P_EXITX + 20                 ; teleport list (special_loc_list+0..7, $FF = none): level = list[mode] + 2
P_TOK    = P_EXITX + 28                 ; special_loc_list+8..15: 0 = APAR may teleport to that floor, $FF = not
P_COLOUR = P_EXITX + 8
P_MSG    = P_EXITX + 9                  ; stairs / here / down / up / ask
P_POOL   = P_EXITX + 14
P_NOPHASE = P_EXITX + 16                ; 1 = Phase Door does not work on this level

.pushseg
.segment "BSSC"                         ; (variables in free RAM, cleared by INIT: mid.s CLRBSS)
dx: .res 1 ; party position / facing / light distance
.popseg
.pushseg
.segment "BSSC"                         ; (variables in free RAM, cleared by INIT: mid.s CLRBSS)
dy: .res 1 
.popseg
.pushseg
.segment "BSSC"                         ; (variables in free RAM, cleared by INIT: mid.s CLRBSS)
dface: .res 1 
.popseg
dlight:  .byte 5
.pushseg
.segment "BSSC"                         ; (variables in free RAM, cleared by INIT: mid.s CLRBSS)
dleave: .res 1 ; 1 = out to the city, 2 = on to another level
.popseg
.pushseg
.segment "BSSC"                         ; (variables in free RAM, cleared by INIT: mid.s CLRBSS)
dphase: .res 1 ; 1 = Phase Door cast: the wall ahead (SA) is open until the next turn or step
.popseg
dlevel:  .byte 2
.pushseg
.segment "BSSC"                         ; (variables in free RAM, cleared by INIT: mid.s CLRBSS)
dmode: .res 1 ; VAR_TELEPORT_MODE: index into the level's teleport list
.popseg
.pushseg
.segment "BSSC"                         ; (variables in free RAM, cleared by INIT: mid.s CLRBSS)
dnext: .res 1 
.popseg
curpool: .byte $FF
.pushseg
.segment "BSSC"                         ; (variables in free RAM, cleared by INIT: mid.s CLRBSS)
bd: .res 1 ; depth being scanned / drawn
.popseg
.pushseg
.segment "BSSC"                         ; (variables in free RAM, cleared by INIT: mid.s CLRBSS)
vx: .res 1 
.popseg
.pushseg
.segment "BSSC"                         ; (variables in free RAM, cleared by INIT: mid.s CLRBSS)
vy: .res 1 
.popseg
.pushseg
.segment "BSSM"                         ; (after the MID code: bt.cfg, cleared by INIT)
SL: .res 5 ; $18 left wall code per depth
SR: .res 5 ; $17 right wall code
SA: .res 5 ; $19 wall straight ahead
S1A: .res 5 ; right "middle" piece code
S1B: .res 5 ; left "middle" piece code
S1C: .res 5 ; overlay: up marker ($40 of the feature byte)
S1D: .res 5 ; overlay: down marker ($20)
SCANEND:
.popseg
R22LO:   .repeat 22, i
         .byte <(i * 22)
         .endrepeat
R22HI:   .repeat 22, i
         .byte >(i * 22)
         .endrepeat
LOADCMD: .byte "*LOAD DUN00 6000",13,0
CITYCMD: .byte "*LOAD CITY 6000",13,0
SPRCMD:  .byte "*SRLOAD SPR0 8000 7",13,0

; ---------------- maze access ----------------
; x = plane (0 walls, 1 features), gx/gy = cell -> a = byte (maze_cell_addr)
CELLBYTE:
        ldy gy
        lda R22LO,y
        clc
        adc gx
        sta pS
        lda R22HI,y
        adc #0
        sta pS+1
        cpx #0
        bne @f
        lda pS
        clc
        adc #<MZ0
        sta pS
        lda pS+1
        adc #>MZ0
        jmp @rd
@f:     lda pS
        clc
        adc #<MZ1
        sta pS
        lda pS+1
        adc #>MZ1
@rd:    sta pS+1
        ldy #0
        lda (pS),y
        rts
; unpack_cell_walls: the four 2-bit codes of cell (gx, gy): north bits 0-1, south 2-3, east 4-5, west 6-7
CELLWALLS:
        ldx #0
        jsr CELLBYTE
        pha
        and #3
        sta wn
        pla
        lsr
        lsr
        pha
        and #3
        sta ws
        pla
        lsr
        lsr
        pha
        and #3
        sta we
        pla
        lsr
        lsr
        and #3
        sta ww
        rts
WRAP22: bmi @neg                        ; wrap_maze_coord: negative -> 21, >= 22 -> 0
        cmp #22
        bcc @ok
        lda #0
@ok:    rts
@neg:   lda #21
        rts
; walls of a neighbour of the view cell (vx, vy): a = 0 west (x-1), 1 east (x+1), 2 y-1, 3 y+1   (wall_scan_b / a / c / d)
NEIGH:  tax
        lda vx
        sta gx
        lda vy
        sta gy
        cpx #0
        bne @n1
        dec gx
        jmp @w
@n1:    cpx #1
        bne @n2
        inc gx
        jmp @w
@n2:    cpx #2
        bne @n3
        dec gy
        jmp @w
@n3:    inc gy
@w:     lda gx
        jsr WRAP22
        sta gx
        lda gy
        jsr WRAP22
        sta gy
        jmp CELLWALLS

; ---------------- the five-step scan (render_wall_face0..3) ----------------
DSCAN:  ldx #SCANEND-SL-1
        lda #0
@c:     sta SL,x
        dex
        bpl @c
        lda dx
        sta vx
        lda dy
        sta vy
        lda #0
        sta bd
@d:     lda vx
        sta gx
        lda vy
        sta gy
        jsr CELLWALLS
        ldx bd
        lda dface
        beq @f0
        cmp #1
        beq @f1
        cmp #2
        beq @f2
        jmp @f3
@f0:    lda wn                          ; north: ahead = N, right = E, left = W
        sta SA,x
        lda we
        sta SR,x
        lda ww
        sta SL,x
        lda SR,x
        bne @f0b
        lda #0
        jsr NEIGH                       ; west cell -> its north wall into the left-middle slot
        ldx bd
        lda wn
        sta S1B,x
@f0b:   lda SL,x
        beq :+
        jmp @feat
:
        lda #1
        jsr NEIGH                       ; east cell -> right-middle slot
        ldx bd
        lda wn
        sta S1A,x
        jmp @feat
@f2:    lda ws                          ; south: ahead = S, left = E, right = W
        sta SA,x
        lda we
        sta SL,x
        lda ww
        sta SR,x
        lda SL,x
        bne @f2b
        lda #0
        jsr NEIGH
        ldx bd
        lda ws
        sta S1A,x
@f2b:   lda SR,x
        beq :+
        jmp @feat
:
        lda #1
        jsr NEIGH
        ldx bd
        lda ws
        sta S1B,x
        jmp @feat
@f1:    lda wn                          ; east: left = N, right = S, ahead = E
        sta SL,x
        lda ws
        sta SR,x
        lda we
        sta SA,x
        lda SL,x
        bne @f1b
        lda #3
        jsr NEIGH
        ldx bd
        lda we
        sta S1B,x
@f1b:   lda SR,x
        beq :+
        jmp @feat
:
        lda #2
        jsr NEIGH
        ldx bd
        lda we
        sta S1A,x
        jmp @feat
@f3:    lda wn                          ; west: right = N, left = S, ahead = W
        sta SR,x
        lda ws
        sta SL,x
        lda ww
        sta SA,x
        lda SR,x
        bne @f3b
        lda #3
        jsr NEIGH
        ldx bd
        lda ww
        sta S1A,x
@f3b:   lda SL,x
        beq :+
        jmp @feat
:
        lda #2
        jsr NEIGH
        ldx bd
        lda ww
        sta S1B,x
@feat:  lda vx                          ; overlay markers from the feature plane
        sta gx
        lda vy
        sta gy
        ldx #1
        jsr CELLBYTE
        pha
        and #$20
        ldx bd
        sta S1D,x
        pla
        and #$40
        sta S1C,x
        lda dface                       ; step one cell on
        bne @s1
        lda vy
        clc
        adc #1
        jsr WRAP22
        sta vy
        jmp @next
@s1:    cmp #1
        bne @s2
        lda vx
        clc
        adc #1
        jsr WRAP22
        sta vx
        jmp @next
@s2:    cmp #2
        bne @s3
        lda vy
        sec
        sbc #1
        jsr WRAP22
        sta vy
        jmp @next
@s3:    lda vx
        sec
        sbc #1
        jsr WRAP22
        sta vx
@next:  inc bd
        lda bd
        cmp #5
        beq @done
        jmp @d
@done:  rts

; ---------------- drawing (draw_view_elements / draw_wall_column / draw_wall_element) ----------------
; a = element 0..15 at depth bd: look the record up and blit it
DRAWP:  sta tmp3
        asl
        asl
        clc
        adc tmp3                        ; element * 5
        clc
        adc bd                          ; + depth
        sta pQ
        lda #0
        sta pQ+1
        asl pQ
        rol pQ+1
        asl pQ
        rol pQ+1
        asl pQ
        rol pQ+1                        ; * 8 bytes per record
        lda pQ
        clc
        adc #<PIECES
        sta pQ
        lda pQ+1
        adc #>PIECES
        sta pQ+1
        ldy #0
        lda (pQ),y
        sta spr_e
        iny
        lda (pQ),y
        sta spr_h
        iny
        lda (pQ),y
        sta spr_x0
        iny
        lda (pQ),y
        sta spr_y0
        iny
        lda (pQ),y
        sta inkp
        iny
        lda (pQ),y
        sta inkp+1
        iny
        lda (pQ),y
        sta opqp
        iny
        lda (pQ),y
        sta opqp+1
        jmp DRAW_SPRITE
; draw one piece: x = piece number from `sel`: a = wall code 1..3 -> y = plain, +1 if the code is 2
PLAINSPEC:                              ; in: a = code, tmp4 = plain element -> a = element (code 2 = the special piece; 1 and 3 plain while nothing is revealed)
        cmp #2
        beq @sp
        lda tmp4
        rts
@sp:    lda tmp4
        clc
        adc #1
        rts
DVIEW:  jsr WALLPAL
        lda #1                          ; the dungeon type's wall colour: logical 1 (pixel value 01 of the pieces)
        sta palset
        ldx #1
        lda P_COLOUR
        jsr SETPAL
        jsr CLEAR_VIEW
        lda #0
        sta drawmode            ; the dungeon pieces are OR-ed
        lda dphase              ; Phase Door: the scan stays as the spell left it (the wall ahead open) until a turn or a step (Z80 VAR_REVEAL_FLAG)
        bne :+
        jsr DSCAN
:
        lda #7
        sta sprbank
        lda #0
        sta bd
@b:     lda bd
        cmp dlight
        bcc @go
        jmp @done
@go:    ldx bd
        lda SL,x                        ; left side, near piece 0/1
        beq @lmid
        ldy #0
        sty tmp4
        jsr PLAINSPEC
        jsr DRAWP
        jmp @right
@lmid:  ldx bd
        lda S1B,x                       ; left middle piece 4/5, far piece 8/9 when both previous slots were open
        beq @right
        lda #4
        sta tmp4
        lda S1B,x
        jsr PLAINSPEC
        jsr DRAWP
        lda bd
        beq @right
        tax
        dex
        lda SL,x
        ora S1B,x
        bne @right
        ldx bd
        lda S1B,x
        cmp #1
        beq @e8
        lda #9                          ; only code 1 reaches piece 8 (the Z80's always-taken jump)
        jmp @fa
@e8:    lda #8
@fa:    jsr DRAWP
@right: ldx bd
        lda SR,x                        ; right side, near piece 2/3
        beq @rmid
        lda #2
        sta tmp4
        lda SR,x
        jsr PLAINSPEC
        jsr DRAWP
        jmp @ahead
@rmid:  ldx bd
        lda S1A,x                       ; right middle piece 6/7, far piece 10/11
        beq @ahead
        lda #6
        sta tmp4
        lda S1A,x
        jsr PLAINSPEC
        jsr DRAWP
        lda bd
        beq @ahead
        tax
        dex
        lda SR,x
        ora S1A,x
        bne @ahead
        ldx bd
        lda #10
        sta tmp4
        lda S1A,x
        jsr PLAINSPEC
        jsr DRAWP
@ahead: ldx bd
        lda SA,x                        ; wall straight ahead: piece 12/13, and nothing further back is visible
        beq @over
        lda #12
        sta tmp4
        lda SA,x
        jsr PLAINSPEC
        jsr DRAWP
        jmp @done
@over:  lda bd
        beq @next
        ldx bd
        lda S1D,x
        beq @o2
        lda #14
        jsr DRAWP
        ldx bd
@o2:    lda S1C,x
        beq @next
        lda #15
        jsr DRAWP
@next:  inc bd
        jmp @b
@done:  lda #DATABANK
        sta sprbank
        rts

; ---------------- text of the level ----------------
DMSG:   jsr DMSGP
        jmp PSTR
DMSGP:  asl                             ; level text pool id in a -> pS
        tax
        lda #0
        sta pQ+1
        lda TEXTT,x
        clc
        adc #<DUNRAM
        sta pS
        lda TEXTT+1,x
        adc #>DUNRAM
        sta pS+1
        rts

; ---------------- keys ----------------
DSTATUS:
        ldx #<STXT
        ldy #>STXT
        jsr PRINTZ
        lda dface
        asl
        sta tmp
        asl
        clc
        adc tmp
        tay
        lda eff21                       ; the facing shows only while the compass spell lasts
        bne :+
        ldy #24                         ; (the blank entry after the four names)
:       ldx #0
@n:     lda FACES,y
        jsr OSWRCH
        iny
        inx
        cpx #5
        bne @n
        ldx #<SXY
        ldy #>SXY
        jsr PRINTZ6
        lda dx
        jsr PDEC
        ldx #<SXY2
        ldy #>SXY2
        jsr PRINTZ6
        lda dy
        jsr PDEC
        jmp RESTOREWIN
DSTEP:  lda dface                       ; step_in_facing: one cell, wrapped (the maze is a torus)
        bne @e
        lda dy
        clc
        adc #1
        jsr WRAP22
        sta dy
        rts
@e:     cmp #1
        bne @s
        lda dx
        clc
        adc #1
        jsr WRAP22
        sta dx
        rts
@s:     cmp #2
        bne @w
        lda dy
        sec
        sbc #1
        jsr WRAP22
        sta dy
        rts
@w:     lda dx
        sec
        sbc #1
        jsr WRAP22
        sta dx
        rts
; process_cell_features: stairs ($01 / $02), ambush square ($80: a fight, once), trap ($10: once), darkness ($08), special cell ($04: DSPECIAL)
DFEATURES:
        lda #0                          ; (C64 LB015: the anti-magic and regeneration flags last while the party stands on such a square)
        sta antimag
        sta c_night
        lda dx
        sta gx
        lda dy
        sta gy
        ldx #1
        jsr CELLBYTE
        sta dfeat
        and #1
        beq @s2
        ldx #0
        jsr DSTAIRS
@s2:    lda dfeat
        and #2
        beq @s3
        ldx #1
        jsr DSTAIRS
@s3:    lda dleave                      ; the stairs took the party away
        bne @r
        lda dfeat
        bpl @s4
        lda #$7F                        ; ambush square: clear the bit, fight
        jsr DCLEAR
        jsr DFIGHTA
@s4:    lda dfeat
        and #$10
        beq @s5
        lda eff20                       ; levitating: the trap springs only 1 time in 4 (and stays armed otherwise)
        beq @spring
        jsr RND
        and #3
        bne @s5
@spring:lda #$EF
        jsr DCLEAR
        jsr DTRAP
@s5:    lda dfeat
        and #8
        beq @s6
        lda eff1f                       ; darkness (C64 nm02 $B06C): the light dies (its timer to 1) and reaches no square
        beq :+
        lda #1
        sta eff1f
:       lda #0
        sta dlight
        jsr DREFRESH
        lda #2
        jsr DMSG
@s6:    lda dfeat
        and #4
        beq @r
        jmp DSPECIAL
@r:     rts
; clear feature bits at the party's cell: a = the mask to AND (CELLBYTE left pS at the byte)
DCLEAR: pha
        lda dx
        sta gx
        lda dy
        sta gy
        ldx #1
        jsr CELLBYTE
        pla
        and (pS),y
        sta (pS),y
        rts
; a trap (C64 nm1d $BB06, the spec; Z80 spring_trap): "TRAP! You've hit a <name>", the trap beep, then (daypart + 1) * TRAPN[t] dice of 1-4; the gas
; cloud and the darts poison, the Basilisk snare turns to stone (TRAPE); the darts, the stone block and the snare strike one hero (PICKHERO), the others
; everyone (TRAPALL; the ally too).  Each struck hero makes the saving throw against a "monster" of id daypart * 16 (FSAVEA): full = all, partial = half
; the damage (and the effect), repelled = nothing.  (Until 2026-11-19 the dice rolled 0-3, everyone was hit, there was no saving throw and no effect.)
DTRAP:  jsr CLRP
        lda #17
        jsr DMSG
        jsr RND
        and #7
        sta dtrap
        clc
        adc #40
        jsr DMSG
        ldx #4                          ; (snd.s: the C64's trap beep, nm1d: pitch $28, 3)
        jsr BEEP
        ldx dtrap
        lda TRAPN,x
        sta tmp3
        ldx c_copy
        inx
        lda #0
@m:     clc
        adc tmp3
        dex
        bne @m
        sta dice                        ; dice to roll
        lda #0
        sta dtl
        sta dth
@d:     lda dice
        beq @dd
        jsr RND
        and #3
        sec                             ; 1-4
        adc dtl
        sta dtl
        bcc :+
        inc dth
:       dec dice
        jmp @d
@dd:    ldx dtrap
        lda TRAPALL,x
        bne @all
        jsr PICKHERO                    ; one hero
        bcs @r
        jsr @one
        jmp ROSTER
@all:   ldx #0
@h:     stx hb
        jsr CANHIT
        bcs :+
        jsr @one
:       ldx hb
        inx
        cpx #7
        bne @h
@r:     jmp ROSTER
@one:   lda c_copy                      ; the saving throw against daypart * 16
        asl
        asl
        asl
        asl
        jsr FSAVEA
        lda fsav
        beq @x                          ; repelled: nothing
        lda dtl
        sta fdl
        lda dth
        sta fdh
        lda fsav
        cmp #2
        beq :+
        lsr fdh                         ; partial: half
        ror fdl
:       jsr HURTHERO
        ldx dtrap
        lda TRAPE,x
        beq @x
        ldx hb
        jsr HEROPTR
        ldy #CH_STATUS
        lda (pH),y
        cmp #3
        beq @x                          ; (dead already)
        ldx dtrap
        lda TRAPE,x
        cmp #4
        beq @stone
        lda (pH),y                      ; poison: only a hero with no status
        bne @x
        lda #1
        sta (pH),y
@x:     rts
@stone: lda #4                          ; turned to stone (L566C: no hit points left)
        sta (pH),y
        lda #0
        ldy #CH_COND_HI
        sta (pH),y
        iny
        sta (pH),y
        rts
TRAPN:  .byte 1,2,2,1,2,4,3,1           ; dice per daypart step (C64 nm1d LBBCC)
TRAPALL:.byte 1,1,1,1,0,0,1,0           ; 1 = everyone (LBBC4)
TRAPE:  .byte 0,0,0,1,1,0,0,4           ; the status it leaves: 1 poisoned, 4 stone (LBBBC: effects 1 / 6)
.pushseg
.segment "BSSC"
dtl:    .res 2
dth = dtl + 1
.popseg
.pushseg
.segment "BSSC"                         ; (variables in free RAM, cleared by INIT: mid.s CLRBSS)
dfeat: .res 1 
.popseg
.pushseg
.segment "BSSC"                         ; (variables in free RAM, cleared by INIT: mid.s CLRBSS)
dtrap: .res 1 
.popseg
.pushseg
.segment "BSSC"                         ; (variables in free RAM, cleared by INIT: mid.s CLRBSS)
dice: .res 1 
.popseg
.pushseg
.segment "BSSC"                         ; (variables in free RAM, cleared by INIT: mid.s CLRBSS)
antimag: .res 1 ; an anti-magic square: spells fizzle here (C64 $F3)
.popseg
.pushseg
.segment "BSSC"
dstuck: .res 1 ; a "stuck" square was met: no step forward until a teleport / a new level (C64 $EF)
dstair: .res 1 ; the stairs have been asked about since the last step / turn (C64 $F9)
dbump:  .res 1 ; "OUCH!" shown since the last step / turn (C64 $D2)
.popseg
; special_cell events (dispatch_special_location): the level's list at DUNEV, the first record naming this cell wins
DSPECIAL:
        ldx #0
DS_L:     lda DUNEV,x
        cmp #$FF
        beq DS_END
        lda DUNEV+1,x
        cmp dy
        bne DS_N
        lda DUNEV+2,x
        cmp dx
        bne DS_N
        ldy DUNEV,x                     ; the type 1-10 -> its handler (x = the record)
        lda DSPHI-1,y
        pha
        lda DSPLO-1,y
        pha
        rts
DS_N:     inx
        inx
        inx
        inx
        inx
        jmp DS_L
DS_END:   rts
DSPLO:  .lobytes DS_SCRIPT-1, DS_ANTI-1, DS_TELE-1, DS_SPIN-1, DS_MSG-1, DS_DMG-1, DS_REGEN-1, DS_STUCK-1, DS_NAME-1, DS_GUARD-1
DSPHI:  .hibytes DS_SCRIPT-1, DS_ANTI-1, DS_TELE-1, DS_SPIN-1, DS_MSG-1, DS_DMG-1, DS_REGEN-1, DS_STUCK-1, DS_NAME-1, DS_GUARD-1
DS_GUARD:lda DUNEV+3,x                  ; 10: a guardian: one group of this kind and number (C64 LB175: $03B0, $03B8), once
        sta fforce
        lda DUNEV+4,x
        sta fcount
        lda #$FB
        jsr DCLEAR
        jmp DFIGHTA
DS_SCRIPT:lda DUNEV+3,x                   ; a scripted event (events.s)
        jmp EVRUN
DS_TELE:  lda DUNEV+3,x
        sta dy
        lda DUNEV+4,x
        sta dx
        jmp DREFRESH
DS_SPIN:  jsr RND
        and #3
        sta dface
        jmp DREFRESH
DS_MSG:   lda #1                          ; smoke: the light reaches one square (C64 nm02 $B0DD: $D8 = 1)
        sta dlight
        jsr DREFRESH
        lda #3
        jmp DMSG
DS_ANTI:  lda #1                          ; anti-magic (C64 $B0BE / $F3, Z80 ev_set_flags): no spell can be cast here, the timed spells end at the next tick
        sta antimag
        ldx #3
:       lda eff20,x
        beq :+
        lda #1
        sta eff20,x
:       dex
        bpl :--
        rts
DS_DMG:   ldx #0                          ; every hero (and the ally) hurt by daypart + 1, no saving throw (C64 LB1B4, Z80 ev_damage_all)
DS_DH:    stx hb
        jsr CANHIT
        bcs :+
        lda c_copy
        clc
        adc #1
        sta fdl
        lda #0
        sta fdh
        jsr HURTHERO
:       ldx hb
        inx
        cpx #7
        bne DS_DH
        lda #1
        sta rdraw
        rts
DS_REGEN: lda #1                          ; the clock's regeneration works here underground (C64 $EE, EA3 $1CA4; Z80 VAR_NIGHT_TIMER)
        sta c_night
        rts
DS_STUCK: lda #1                          ; no step forward from now on until a teleport or a new level (C64 $EF, LAEBC; Z80 VAR_SAVE_STATE_HI)
        sta dstuck
        rts
DS_NAME:  lda DUNEV+3,x
        pha
        jsr CLRP
        pla
        jmp DMSG
; handle_stairs: x = 0 / 1.  "There are stairs here, going up/down. Do you wish to take them? [Y-N]" (the texts are the level's own: P_MSG)
DSTAIRS:lda dstair                      ; asked once per step / turn / new level (C64 LAF9E: $F9)
        beq :+
        rts
:       inc dstair
        stx ik
        jsr CLRP
        lda P_MSG
        jsr DMSG                        ; "There are stairs "
        lda P_MSG+1
        jsr DMSG                        ; "here, going "
        lda P_STAIRF
        eor ik
        and #1
        beq @up
        lda P_MSG+2                     ; "down"
        jmp @dir
@up:    lda P_MSG+3                     ; "up"
@dir:   jsr DMSG
        lda P_MSG+4
        jsr DMSG                        ; " Do you wish to take them? [Y-N]"
@k:     jsr GETKEY                      ; only Y or N (C64 LAFC3)
        and #$DF
        cmp #'Y'
        beq @yes
        cmp #'N'
        bne @k
        beq @no
@yes:   jmp DTAKE
@no:    jsr CLRP
        rts
; take the stairs / shaft: ik = 0 one floor towards the surface (below the first floor = out of the dungeon), 1 the next floor of the group's teleport list
DTAKE:  lda ik
        bne @upstairs
        dec dmode                       ; stairs_down: one floor towards the surface; below the first floor = out of the dungeon
        bmi @leave
        ldx dmode
        lda P_LIST,x
        bmi @bad
        clc
        adc #2
        sta dnext
        lda #2
        sta dleave
        rts
@leave: lda #1
        sta dleave
        rts
@upstairs:
        inc dmode                       ; stairs_up: the next floor of the group's teleport list
        lda dmode
        cmp #8
        bcs @bad
        tax
        lda P_LIST,x
        bmi @bad
        clc
        adc #2
        sta dnext
        lda #2
        sta dleave
        rts
@bad:   lda ik                          ; no such floor: stay where we are
        beq @un
        dec dmode
        jmp @be
@un:    inc dmode
@be:    lda #7
        jsr OSWRCH
        jsr CLRP
        rts
; keys E and D on a shaft square (feature $40 / $20, levitation): E works only while the levitation spell lasts, D without it hurts every hero (damage_all_groups: the
; daypart + 1 points).  The direction follows the level's stairs flag: E: flag set = on to the next floor, clear = back; D: the other way round.
DCELLF: lda dx
        sta gx
        lda dy
        sta gy
        ldx #1
        jmp CELLBYTE
DKEYE:  jsr DCELLF
        and #$40
        beq DKR
        lda eff20
        beq DKR
        ldx #0
        lda P_STAIRF
        beq @t
        inx
@t:     stx ik
        jmp DTAKE
DKEYD:  jsr DCELLF
        and #$20
        beq DKR
        lda eff20
        bne @ok
        jsr DFALL
@ok:    ldx #1
        lda P_STAIRF
        beq @t
        dex
@t:     stx ik
        jmp DTAKE
DKR:    rts
DFALL:  ldx #1
@h:     stx hb
        jsr CANHIT
        bcs @n
        lda c_copy
        clc
        adc #1
        sta fdl
        lda #0
        sta fdh
        jsr HURTHERO
@n:     ldx hb
        inx
        cpx #7
        bne @h
        jmp ROSTER
; one chance in 16 per step.  After a wipe-out the revived party goes on where it stands.
DENC:   lda encon                       ; a forward step: 1 chance in 64 of an ambush (the C64's NM02 rule; a turn does not roll)
        beq @n
        jsr ENCROLL
        bcs DFIGHT
        jsr RND                         ; else 1 in 128 a wandering creature (nm02 LAEE2: $5B and $7F = 0 -> module $0B, LBB00)
        and #$7F
        bne @n
        jmp DWANDER
@n:     rts
DFIGHTA:lda #1                          ; an area fight (ambush square, guardian): a chest follows a victory
        sta farea
        jsr DFIGHT
        lda #0
        sta farea
        rts
DWANDER:lda encon                       ; (the tests switch fights off)
        beq DFRET
        jsr WANDER
        jmp DAFTER
DFIGHT: lda encon                       ; (the tests switch fights off)
        beq DFRET
        jsr FIGHT
DAFTER: jsr CITYSCREEN                  ; the whole screen again after a fight / a sheet (walk.s)
        jsr CLRP
        jsr DHDR
        jmp DREFRESH
DFRET:  rts
; eye spells (announce_nearby / scan_cells_ahead): the three squares ahead are searched for stairs (bit 0), a special square (bit 1) and a trap (bit 2); the eye's type
; (0 = LOTR, 1 = AREN, 2 = SESI / SOSI) decides what is said: stairs unless 0, 'something special' only for 2, a trap unless 1
.pushseg
.segment "BSSC"                         ; (variables in free RAM, cleared by INIT: mid.s CLRBSS)
eyetype: .res 1 
.popseg
.pushseg
.segment "BSSC"                         ; (variables in free RAM, cleared by INIT: mid.s CLRBSS)
annbits: .res 1 
.popseg
.pushseg
.segment "BSSC"                         ; (variables in free RAM, cleared by INIT: mid.s CLRBSS)
anncnt: .res 1 
.popseg
ANNOUNCE:
        lda eff22
        bne :+
        rts
:       lda dx
        pha
        lda dy
        pha
        lda #0
        sta annbits
        ldy #3
@c:     sty anncnt
        jsr DSTEP
        lda dx
        sta gx
        lda dy
        sta gy
        ldx #1
        jsr CELLBYTE
        sta dfeat
        and #3
        beq @s
        lda annbits
        ora #1
        sta annbits
@s:     lda dfeat
        and #4
        beq @t
        lda annbits
        ora #2
        sta annbits
@t:     lda dfeat
        and #$10
        beq @n
        lda annbits
        ora #4
        sta annbits
@n:     ldy anncnt
        dey
        bne @c
        pla
        sta dy
        pla
        sta dx
        lda annbits
        bne :+
        rts
:       jsr CLRP
        lda annbits
        and #1
        beq @sp
        lda eyetype
        beq @sp
        lda #0
        jsr DMSG
        lda #39
        jsr DMSG
@sp:    lda annbits
        and #2
        beq @tr
        lda eyetype
        cmp #2
        bne @tr
        lda #4
        jsr DMSG
@tr:    lda annbits
        and #4
        beq @x
        lda eyetype
        cmp #1
        beq @x
        lda #5
        jsr DMSG
@x:     rts
DREFRESH:
        jsr CLRP                        ; the Z80's render_dungeon_view starts with CLEAR_INFO_PANEL: every view redraw clears the messages
        jsr DVIEW
        jsr DSTATUS
        rts
DHDR:   ldx #<WIN_FULL                  ; level name header, centred over the view
        ldy #>WIN_FULL
        jsr PRINTZ
.ifdef LEGACY
        lda #31
        jsr OSWRCH
        lda #2
        jsr OSWRCH
        lda #1
        jsr OSWRCH
        ldx #22
        jsr SPACES
.endif
        lda #<LVLNAME
        sta pS
        lda #>LVLNAME
        sta pS+1
        ldx dlevel                      ; the dlevel-th name in the table (two empty entries first)
@skip:  dex
        bmi @got
        ldy #0
@z:     lda (pS),y
        iny
        cmp #0
        bne @z
        tya
        clc
        adc pS
        sta pS
        bcc @skip
        inc pS+1
        jmp @skip
@got:
.ifndef LEGACY
        jsr HEADER
        jmp RESTOREWIN
.else
@old:   ldy #0                          ; length, for centring
@l:     lda (pS),y
        beq @m
        iny
        bne @l
@m:     tya
        lsr
        sta tmp
        lda #12
        sec
        sbc tmp
        sta tmp
        lda #31
        jsr OSWRCH
        lda tmp
        jsr OSWRCH
        lda #1
        jsr OSWRCH
        ldy #0
@o:     lda (pS),y
        beq @d
        jsr OSWRCH
        iny
        bne @o
@d:     jmp RESTOREWIN
.endif

; ---------------- loading a level ----------------
; a = level (2..17): *LOAD its head to $6000, then its sprite pool into bank 7 unless that pool is already there; sets the view colour
LOADLEVEL:
        sta dlevel
        ldx #0                          ; two digits, patched into "*LOAD DUN00 6000"
@t:     cmp #10
        bcc @u
        sbc #10
        inx
        bne @t
@u:     ora #'0'
        sta LOADCMD+10
        txa
        ora #'0'
        sta LOADCMD+9
        ldx #<LOADCMD
        ldy #>LOADCMD
        jsr OSCLI
        jsr LOADSCR                     ; this level's event scripts (bank 6)
        lda P_POOL
        cmp curpool
        beq @sp
        sta curpool
        ora #'0'
        sta SPRCMD+11
        ldx #<SPRCMD
        ldy #>SPRCMD
        jsr OSCLI
@sp:    rts

; the city overlay (shop, Temple, Guild, ...) shares $6000 with the level heads: back from a dungeon (and at start-up) it is loaded again
LOADCITY:
        ldx #<CITYCMD
        ldy #>CITYCMD
        jmp OSCLI

; ---------------- entering, walking, leaving ----------------
; a = level, x = teleport mode (index in the level's list), y = 0: arrive at (0, 0) facing north, 1: keep dx/dy/dface (set by the caller).
; Returns in the city (posx / posy / face = where the dungeon's exit leads) when the party takes the stairs out.
ENTERLEVEL:
        stx dmode
        sty tmp3
        pha
        lda #0                          ; (a new level frees the party from a "stuck" square, C64 L700E)
        sta dstuck
        lda #1
        sta dunder              ; underground: the visible daypart stays as it was
        lda tmp3
        bne @keep
        lda #0
        sta dx
        sta dy
        sta dface
@keep:  pla
@load:  jsr LOADLEVEL
        lda #0
        sta dleave
        sta dphase
        sta dstair                      ; (C64 LAE12: $F9, $D2 = 0 on a new level)
        sta dbump
        jsr CLEAR_VIEW
        jsr CLRP
        jsr DHDR
        jsr DREFRESH
; the C64's loop (nm02 LAE39): after EVERY action - arrival, step, turn, bump, a spell, an item, a song, a pause, a fight - the party's square is
; processed again (LB015: stairs - asked once per step / turn, $F9 -, ambush, trap, darkness, the special squares) and the eye spells look ahead (LB224)
@loop:  jsr DFEATURES
        lda dleave
        beq :+
        jmp @chk
:       jsr ANNOUNCE
@key:   jsr GETWALK
        bne :+
        jsr DFIGHT                      ; the wait timed out: an ambush (the C64's idle rule)
        jmp @loop
:       cmp #1
        bne :+
        jsr DWANDER                     ; ... or a wandering creature (the level's hook_gamecycle)
        jmp @loop
:       cmp #27                         ; ESCAPE: "[Pausing]" (clock.s), then the view again
        bne :+
        jsr WPAUSE
        jmp @again
:       jsr WALKKEY                     ; 1-6 a hero's sheet, N new order, P party attack (walk.s); else a = the key in upper case
        bcs @loop
        cmp #'V'                        ; V: sound on / off (the C64's travel key, EA4 $45AA - city and dungeon)
        bne :+
        jsr MVKEY
        jmp @again
:       cmp #'J'
        beq @tl
        cmp #'L'
        beq @tr
        cmp #'I'
        beq @fw
        cmp #'K'
        bne :+
        jmp @act
:       cmp #'U'
        beq @use
        cmp #'B'
        beq @song
        cmp #'D'
        beq @dk
        cmp #'E'
        beq @ek
        cmp #'C'
        bne @key
        jsr FIELDCAST                   ; cast a spell (healing outside a fight)
        lda dleave                      ; (APAR to another floor)
        beq @again
        jmp @chk
@again: jsr DREFRESH
        jmp @loop
@dk:    jsr DKEYD
        jmp @chk
@ek:    jsr DKEYE
        jmp @chk
@use:   jsr FIELDUSE                    ; use an item (a torch ...)
        jmp @again
@song:  jsr FIELDSONG                   ; a Bard's travel song (song.s)
        jmp @again
@tl:    lda dface
        sec
        sbc #1
        and #3
        sta dface
        jmp @turned
@tr:    lda dface
        clc
        adc #1
        and #3
        sta dface
@turned:lda #0                          ; (C64 LAE8F: $D2 = 0; the stairs are asked again)
        sta dphase
        sta dstair
        sta dbump
        jmp @again
@fw:    lda SA                          ; blocked by any wall code ahead
        bne @blocked
@step:  lda #0
        sta dphase
        sta dstair                      ; (C64 LAEC3: $D2, $F9 = 0)
        sta dbump
        lda dstuck                      ; a "stuck" square: the step goes nowhere, the rest happens (C64 LAEBC: $EF skips LAF27)
        bne :+
        jsr DSTEP
:       jsr DREFRESH
        jsr DENC                        ; a random encounter (1 in 64 per step), else a wandering creature (1 in 128)
        jmp @loop
@chk:   lda dleave
        cmp #1
        beq @out
        cmp #2
        bne @more
        lda dnext                       ; on to another level: the party keeps its square and facing
        jmp @load
@more:  jmp @again
@act:   lda SA                          ; K: nothing ahead = step; a door (2) or secret door (3) = beep and pass; a plain wall = refused
        beq @step
        cmp #2
        beq @door
        cmp #3
        bne @blocked
@door:  ldx #3                          ; (snd.s: the C64's beep, pitch $28 - nm02 $AE9E: states 2 and 3 alike)
        jsr BEEP
        jmp @step
@blocked:
        lda dbump                       ; the first bump since the last step / turn: "OUCH!" (C64 nm02 $AF05: $D2, LB744)
        bne :+
        inc dbump
        jsr OUCH
:       ldx #2                          ; (the C64's beep for a wall underground, nm02 $AF05)
        jsr BEEP
        jmp @loop
@out:   lda P_EXITX                     ; stairs_down out of the dungeon: back in the city where we came from
        sta posx
        lda P_EXITY
        sta posy
        lda P_EXITF
        sta face
        jsr WALLPAL                     ; the game palette again (the dungeon changed logical 1)
        lda #DATABANK
        sta sprbank
        lda #0
        sta dunder
        jsr LOADCITY                    ; the caller (shop / tavern / sewers) is in the overlay
        jsr CITYSCREEN
        rts
