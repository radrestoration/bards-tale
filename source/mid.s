; Bard's Tale BBC Master port - MID segment (&3000): game logic, input, text.  Runs with ACCCON.X = 0.
.segment "CODE"

START:  jmp INIT

; ---- state ----
.pushseg
.segment "BSSA"                         ; (variables in free RAM, cleared by INIT: mid.s CLRBSS)
posx: .res 1 ; VAR_COORD_WE_EA
.popseg
.pushseg
.segment "BSSA"                         ; (variables in free RAM, cleared by INIT: mid.s CLRBSS)
posy: .res 1 ; VAR_COORD_SO_NO
.popseg
.pushseg
.segment "BSSA"                         ; (variables in free RAM, cleared by INIT: mid.s CLRBSS)
face: .res 1 ; VAR_FACE_DIRECTION 0=N 1=E 2=S 3=W
.popseg
.pushseg
.segment "BSSA"                         ; (variables in free RAM, cleared by INIT: mid.s CLRBSS)
CELL: .res 9 ; VIEW_CELL_0, 1, FAR_CENTRE, 3, 4, MID_CENTRE, 6, 7, NEAR_CENTRE (BT_game.asm order)
.popseg
.pushseg
.segment "BSSA"                         ; (variables in free RAM, cleared by INIT: mid.s CLRBSS)
tslot: .res 1 
.popseg
.pushseg
.segment "BSSA"                         ; (variables in free RAM, cleared by INIT: mid.s CLRBSS)
curcell: .res 1 
.popseg
.pushseg
.segment "BSSA"                         ; (variables in free RAM, cleared by INIT: mid.s CLRBSS)
oldx: .res 1 
.popseg
.pushseg
.segment "BSSA"                         ; (variables in free RAM, cleared by INIT: mid.s CLRBSS)
oldy: .res 1 
.popseg
.pushseg
.segment "BSSA"                         ; (variables in free RAM, cleared by INIT: mid.s CLRBSS)
sbase: .res 1 
.popseg
.pushseg
.segment "BSSA"                         ; (variables in free RAM, cleared by INIT: mid.s CLRBSS)
si: .res 1 
.popseg
.pushseg
.segment "BSSA"                         ; (variables in free RAM, cleared by INIT: mid.s CLRBSS)
scx: .res 1 
.popseg
F9:     .byte 0, 9, 18, 27

.include "bank4.inc"
WIDE_W = 37
.include "bank5.inc"
.include "mon.inc"

; ---- port of render_3d_view: fill CELL[0..8] for the party position ----
SAMPLE: ldx face
        lda F9,x
        sta sbase
        lda #0
        sta si
@loop:  lda sbase
        clc
        adc si
        tax
        lda posx
        clc
        adc B4_DX,x
        cmp #30
        bcs @off
        sta scx
        lda posy
        clc
        adc B4_DY,x
        cmp #30
        bcs @off
        tay
        lda B4_ROW30LO,y        ; row = (29 - y) * 30 (sample_view_cell: VIEW_MAP_BUFFER = -30 + (30 - y) * 30 + x)
        clc
        adc #<B4_MAP
        sta pS
        lda B4_ROW30HI,y
        adc #>B4_MAP
        sta pS+1
        ldy scx
        lda (pS),y
        jmp @st
@off:   lda #0                  ; off the map reads as 0
@st:    ldx si
        sta CELL,x
        inc si
        lda si
        cmp #9
        bne @loop
        rts

; ---- port of display_walls_creatures ----
DRAW_VIEW:
        jsr SAMPLE
        lda CELL+8
        beq @walls
        lsr
        lsr
        lsr
        tay
        lda B4_PICMAP,y         ; CELL_PICTURE_MAP[cell >> 3]
        cmp #$1C
        bcs @walls              ; $FF = none (and the unexplained $86 for now)
        jmp SHOW_PIC
@walls: jsr WALLPAL
        jsr SKY_VIEW            ; the city: blue sky above red ground, the C64 pieces are drawn over them
        lda #1
        sta drawmode            ; (replace where the piece says, not OR)
        lda #0
        sta tslot
@slot:  ldx tslot
        lda CELL,x
        and #7                  ; building style 1..4 (0 = nothing here)
        beq @next
        cpx #2
        bcs @draw
        lda CELL+3,x            ; the far pieces (0, 1) are hidden by the nearer piece on their side (3, 4)
        and #7
        bne @next
@draw:  lda CELL,x
        and #7
        sec
        sbc #1
        cmp #4
        bcc :+
        lda #3
:       asl
        asl
        asl
        asl
        asl
        asl                     ; style * 64
        sta tmp3
        txa
        asl
        asl
        asl                     ; + slot * 8
        clc
        adc tmp3
        tay                     ; piece record: strips | mirror, lines, view column, view line, data ptr, mask ptr
        lda B4_SLOTS,y
        sta spr_e
        lda B4_SLOTS+1,y
        sta spr_h
        lda B4_SLOTS+2,y
        sta spr_x0
        lda B4_SLOTS+3,y
        sta spr_y0
        lda B4_SLOTS+4,y
        sta inkp
        lda B4_SLOTS+5,y
        sta inkp+1
        lda B4_SLOTS+6,y
        sta opqp
        lda B4_SLOTS+7,y
        sta opqp+1
        jsr DRAW_SPRITE
@next:  inc tslot
        lda tslot
        cmp #8
        bne @slot
        rts

; ---- picture: a = picture id -> decode the game's own stream (show_pic_by_A) into PICBUF, draw it ----
SHOW_PIC:
        asl
        tay
        sei
        lda #PICBANK
        sta ROMSEL_SH
        sta ROMSEL
        lda B5_DIR,y
        sta pS
        lda B5_DIR+1,y
        sta pS+1
SHOWP:  lda pS                  ; (also entered by MONPIC with bank 5 paged in and interrupts off)
        ora pS+1
        beq @none
        ldy #0
        lda (pS),y              ; the picture's own colours (BBC physical) for logical 1 and 2
        sta palA
        iny
        lda (pS),y
        sta palB
        lda pS
        clc
        adc #2
        sta pS
        bcc :+
        inc pS+1
:       jsr DECODE_PIC
@none:  lda #DATABANK
        sta ROMSEL_SH
        sta ROMSEL
        cli
        lda #1
        sta palset
        ldx #1
        lda palA
        jsr SETPAL
        ldx #2
        lda palB
        jsr SETPAL
        jsr CLEAR_VIEW
        jmp PIC_BLIT

; VDU 19,x,a,0,0,0: logical colour x = physical colour a
SETPAL: pha
        eor #7                  ; (snd.s: the top's colours for the palette split)
        cpx #1
        bne :+
        sta ptop1
:       cpx #2
        bne :+
        sta ptop2
:       pla
        pha
        lda #19
        jsr OSWRCH
        txa
        jsr OSWRCH
        pla
        jsr OSWRCH
        lda #0
        jsr OSWRCH
        jsr OSWRCH
        jmp OSWRCH

; back to the game's palette (logical 1 = red, 2 = blue, 3 = white: the C64 art's colours) if a picture or a dungeon changed it
WALLPAL:lda palset
        beq @r
        lda #0
        sta palset
        ldx #1
        lda #1
        jsr SETPAL
        ldx #2
        lda #4
        jsr SETPAL
@r:     rts
.pushseg
.segment "BSSA"                         ; (variables in free RAM, cleared by INIT: mid.s CLRBSS)
palset: .res 1 
.popseg
.pushseg
.segment "BSSA"                         ; (variables in free RAM, cleared by INIT: mid.s CLRBSS)
palA: .res 1 
.popseg
.pushseg
.segment "BSSA"                         ; (variables in free RAM, cleared by INIT: mid.s CLRBSS)
palB: .res 1 
.popseg

; stream at pS (first byte = run marker, then literals / marker,len,value; every byte complemented) -> 860 bytes at PICBUF
DECODE_PIC:
        ldy #0
        lda (pS),y
        sta marker
        jsr INCS
        lda #<PICBUF
        sta pQ
        lda #>PICBUF
        sta pQ+1
        lda #<860
        sta cnt
        lda #>860
        sta cnt+1
@next:  lda cnt
        ora cnt+1
        beq @done
        ldy #0
        lda (pS),y
        jsr INCS
        cmp marker
        beq @run
        eor #$FF
        sta (pQ),y
        jsr OUT1
        jmp @next
@run:   lda (pS),y              ; run length - 3
        jsr INCS
        clc
        adc #3
        tax
        lda (pS),y
        jsr INCS
        eor #$FF
        sta val
@rl:    lda cnt
        ora cnt+1
        beq @done
        lda val
        sta (pQ),y
        jsr OUT1
        dex
        bne @rl
        jmp @next
@done:  rts
INCS:   inc pS                  ; (preserves A, Y)
        bne :+
        inc pS+1
:       rts
OUT1:   inc pQ
        bne :+
        inc pQ+1
:       lda cnt
        bne :+
        dec cnt+1
:       dec cnt
        rts

; ---- text ----
; message panel: OS text window (text cells 2..37 x rows 24..30).  Strings are CR-newline, zero terminated, pre-decoded by make_data.py.
.pushseg
.segment "BSSA"                         ; (variables in free RAM, cleared by INIT: mid.s CLRBSS)
WBUF: .res 48 
.popseg
NEWLINE:lda #0
        sta pcol
        jmp OSNEWL
; flush the word in WBUF (x chars, the space/CR that ended it included) - print_from_buffer: a word that would pass the right edge
; starts a new line, except one beginning with '.' or ','
FLUSHW: sty ysave
        lda WBUF
        cmp #'.'
        beq @same
        cmp #','
        beq @same
.ifdef LEGACY
@col:   txa                     ; (the test build: the old column rule; no proportional text)
        clc
        adc pcol
        cmp pwid1
        bcc @same
        txa
        pha
        jsr NEWLINE
        pla
        tax
@same:
.else
        stx t2b                 ; proportional: the word's pixel width (without its trailing space / CR) from the cursor against the window's right edge
        lda WBUF-1,x
        cmp #' '
        beq @dl
        cmp #13
        bne @nd
@dl:    dex
@nd:    txa
        jsr WORDW
        clc
        adc cxl
        sta t0
        lda cxh
        adc #0
        sta t1
        lda wl                  ; limit = (wl + pwid) * 8 - inset
        clc
        adc pwid
        sta rlimlo
        lda #0
        sta rlimhi
        asl rlimlo
        rol rlimhi
        asl rlimlo
        rol rlimhi
        asl rlimlo
        rol rlimhi
        lda rlimlo
        sec
        sbc wpad
        sta rlimlo
        bcs :+
        dec rlimhi
:       lda rlimlo
        cmp t0
        lda rlimhi
        sbc t1
        bcs @nonl
        jsr NEWLINE
@nonl:  ldx t2b
        jmp @same
@same:  lda #1
        sta propf
.endif
        ldy #0
@p:     lda WBUF,y
        cmp #13
        bne @n
        txa
        pha
        jsr NEWLINE
        pla
        tax
        jmp @nx
@n:     jsr OSWRCH
        inc pcol
@nx:    iny
        dex
        bne @p
        lda #0
.ifndef LEGACY
        sta propf
.endif
        ldy ysave
        rts
PSTR:   ldy #0                  ; pS -> zero-terminated string, printed word by word
@w:     ldx #0
@c:     lda (pS),y
        beq @end
        iny
        sta WBUF,x
        inx
        cmp #' '
        beq @fl
        cmp #13
        beq @fl
        cpx pwid
        bcc @c
@fl:    jsr FLUSHW
        jmp @w
@end:   cpx #0
        beq @done
        jsr FLUSHW
@done:  rts
; x/y = pool table (16-bit string addresses), a = message id -> pS = the string
GETSTR: stx pT
        sty pT+1
        sta tmp
        lda #0
        sta pQ+1
        lda tmp
        asl
        rol pQ+1
        clc
        adc pT
        sta pT
        lda pQ+1
        adc pT+1
        sta pT+1
        ldy #0
        lda (pT),y
        sta pS
        iny
        lda (pT),y
        sta pS+1
        rts
PMSG:   jsr GETSTR
        jmp PSTR
PCITY:  ldx #<B4_T_CITY
        ldy #>B4_T_CITY
        jmp PMSG
PMAIN:  ldx #<B4_T_MAIN
        ldy #>B4_T_MAIN
        jmp PMSG

; clear the message panel and home its cursor (CLEAR_INFO_PANEL)
CLRP:   lda #12
        jsr OSWRCH
        lda #0
        sta pcol
        rts
; select the panel or the wide window (per widemode); sets the word-wrap width
RESTOREWIN:
        lda widemode
        bne @w
        lda #PANEL_W
        sta pwid
        lda #PANEL_W+1
        sta pwid1
        ldx #<WIN_PANEL
        ldy #>WIN_PANEL
        jmp PRINTZ6
@w:     lda #WIDE_W
        sta pwid
        lda #WIDE_W+1
        sta pwid1
        ldx #<WIN_WIDE
        ldy #>WIN_WIDE
        jmp PRINTZ6
WIN_FULL:   .byte 26,0
; location name header (print_loc_name): city pool id in a, centred over the 22-cell view on text row 1, at most 13 characters
SHOWNAME:
        pha
        jsr NAMECLR
        pla
        ldx #<B4_T_CITY
        ldy #>B4_T_CITY
        jsr GETSTR
NAMETXT:                        ; the string at pS, centred in the header (also the monster name in combat)
        jsr HEADER
        jmp RESTOREWIN
.ifdef LEGACY
HEADERO:                        ; the old header (character row 1, column centred; used with the OS-style text model of the simulator tests)
        ldy #0
@l:     lda (pS),y
        beq @m
        cmp #13
        beq @m
        iny
        cpy #13
        bne @l
@m:     tya
        lsr
        sta tmp
        lda #12                 ; centre of the view: text column 12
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
        cmp #13
        beq @d
        jsr OSWRCH
        iny
        cpy #13
        bne @o
@d:     jmp RESTOREWIN
.endif

NAMECLR:
.ifdef LEGACY
        ldx #<WIN_FULL
        ldy #>WIN_FULL
        jsr PRINTZ
        lda #31
        jsr OSWRCH
        lda #2
        jsr OSWRCH
        lda #1
        jsr OSWRCH
        ldx #22
@sp:    lda #' '
        jsr OSWRCH
        dex
        bne @sp
.endif
        rts

; find_inn: a = default city-pool id; the party's square in the inn table overrides it.  Returns the id in a.
FINDINN:sta tmp
        ldy #0
@r:     lda B4_INNS,y
        cmp #$FF
        beq @none
        cmp posy
        bne @nx
        lda B4_INNS+1,y
        cmp posx
        bne @nx
        lda B4_INNS+2,y
        rts
@nx:    iny
        iny
        iny
        jmp @r
@none:  lda tmp
        rts

; x/y = a zero-terminated string in bank 6 (segment STR6) or in ANDY (STRA: bt.cfg) -> copied to S6BUF, x/y = S6BUF (a, flags kept; the bank in force is restored).  The wrappers below
; take such a string for the routine named
S6BUF   = ENCBUF + 160              ; (&04A0-&04FF after the encounter line, 96 bytes: tools/join_bank6.py checks the longest string)
COPY6:  stx @src+1
        sty @src+2
        php
        pha
        sei
        lda ROMSEL_SH
        pha
        lda #$86                        ; bank 6 at &9000-&BFFF and ANDY at &8000-&8FFF (ROMSEL bit 7: segments STR6 and STRA)
        sta ROMSEL_SH
        sta ROMSEL
        ldy #$FF
@c:     iny
@src:   lda $FFFF,y
        sta S6BUF,y
        bne @c
        pla
        sta ROMSEL_SH
        sta ROMSEL
        pla
        plp
        ldx #<S6BUF
        ldy #>S6BUF
        rts
; ---- the C64's combat sentences (EA4 L4B88 / L4DEF / L65C6 / L669B; text build/data/c64text.inc in ANDY, made by tools/make_data.py from the disc) ----
; A blow: <attacker><verb><target> then ", but misses!" or ", and hits [n times ]for <d> point(s) of damage" and "." / ", killing him!" / an effect ("... and poisons him!").
; A spell: "<caster> casts a spell " (CASTOPEN, left open: any other message closes it with "." - fight.s BSTART) "at <target>" then " but it had no effect!" or
; " and fries it for <d> point(s) of damage" and the same endings; at a group: "at some <monsters>..." then a line per member: "One is fried for <d> ...".
.pushseg
.segment "STRA"
.include "c64text.inc"
.popseg
.pushseg
.segment "MUS7"                         ; (bank 7, after the music: the loader copies the segment there at boot)
.include "mvg.inc"
.popseg
.pushseg
.segment "STRK"                         ; (ANDY &8900: the torch and levitation icons, clock.s ICONTICK)
.include "icona.inc"
.popseg
.pushseg
.segment "BSSM"                         ; (after the MID code: bt.cfg, cleared by INIT)
cpend:  .res 1                          ; 1 = "<caster> casts a spell " is in the line being built, not shown yet
fspm:   .res 1                          ; 1 = the damage being reported is a spell's (the next DMGTAIL)
fgen:   .res 1                          ; the target is a "him" (else "it")
fc8:    .res 1                          ; the blow's effect (EA4 $C8: 0 none, 1 poison .. 7 critical hit)
fsvi:   .res 1                          ; the spell's verb (its type >> 5: fries, froze, shocks, drains, burns, chokes, steams)
ftimes: .res 1                          ; > 0: the hero's blows per attack - 1 ("hits <n> times")
apcn:   .res 1
.popseg
; a = string number (CT_*): appended to the line being built (bank 6 / ANDY paged in meanwhile; x and y kept)
APC:    sta apcn
        txa
        pha
        tya
        pha
        php
        sei
        lda ROMSEL_SH
        pha
        lda #$86
        sta ROMSEL_SH
        sta ROMSEL
        lda #<CTEXT
        sta pS
        lda #>CTEXT
        sta pS+1
        ldy #0
@s:     dec apcn
        bmi @f
@z:     lda (pS),y
        inc pS
        bne :+
        inc pS+1
:       tax
        bne @z
        beq @s
@f:     lda (pS),y
        beq @d
        jsr APCH
        iny
        bne @f
@d:     pla
        sta ROMSEL_SH
        sta ROMSEL
        plp
        pla
        tay
        pla
        tax
        rts
; a "<caster> casts a spell " line still open (CASTOPEN): it ends here, "." for its trailing space.  pS is kept (SAYHERO, FSAYHERO, SAYLINE hold their text there)
BFLUSH: lda cpend
        beq @r
        lda pS
        pha
        lda pS+1
        pha
        dec ep
        lda #'.'
        jsr APCH
        jsr BSHOW
        pla
        sta pS+1
        pla
        sta pS
@r:     rts
; HURTHERO's death notice "<name> is slain!" - not while a line is being built (a blow's or a spell's: it ends ", killing him!", EA4 L4C2F)
HDIES:  lda ep
        bne @r
        jsr BSTART
        jsr APHERO
        ldx #<S_DIES
        ldy #>S_DIES
        jsr APS6
        jmp BSHOW
@r:     rts
; a = monster id -> a = its nibble (MVG in bank 7: bits 0-2 the verb pair, bit 3 "him")
MNIB:   php
        sei
        tax
        lda ROMSEL_SH
        pha
        lda #7
        sta ROMSEL_SH
        sta ROMSEL
        txa
        lsr
        tax
        lda MVG,x
        bcc :+
        lsr
        lsr
        lsr
        lsr
:       and #$0F
        tax
        pla
        sta ROMSEL_SH
        sta ROMSEL
        txa
        plp
        rts
; a = monster id: fgen = 1 if a "him"
MGEN:   jsr MNIB
        and #8
        sta fgen
        rts
; a = monster id: append one of its two blow verbs (a random bit picks)
APVERBM:jsr MNIB
        and #7
        asl
        sta apcn
        jsr RND
        and #1
        ora apcn
        jmp APC
; " a <monster>" for group ftg (its first member), fgen set
APGTGT: lda #CT_A
        jsr APC
        ldx ftg
        lda GMON,x
        sta iid
        jsr MGEN
        lda #0
        sta tmp4
        jmp APNAME
; the target: party member pt if fpv (its name; the ally: by its monster) else group ftg.  pH is kept.
APTGT:  lda fpv
        beq APGTGT
        lda pH
        pha
        lda pH+1
        pha
        ldx pt
        jsr HEROPTR
        jsr APHERO
        lda #8
        sta fgen
        lda pt
        bne :+
        ldy #CH_MID                     ; (the ally: "him" or "it" by its monster)
        lda (pH),y
        jsr MGEN
:       pla
        sta pH+1
        pla
        sta pH
        rts
; "<pH's name><verb a><target>": the start of a blow's line
BLOWHEAD:
        pha
        jsr BSTART
        jsr APHERO
        pla
        jsr APC
        jmp APTGT
.pushseg
.segment "FOV"                          ; (the spells' part: only ever used in a fight, it lives in the fight overlay)
; "<caster> casts a spell at <target>": CASTOPEN's line goes on (or starts: an item's spell)
SPAT:   jsr SPCONT
        jsr SETSVI
        lda #CT_AT
        jsr APC
        jmp APTGT
SETSVI: lda sptype                      ; the spell's verb: its type's top three bits (EA4 $65CC: L9606 >> 4 & $0E)
        lsr
        lsr
        lsr
        lsr
        lsr
        sta fsvi
        rts
; a spell at group ftg: the verb, him / it, and - when a cast line is open - "at a <foe>..." / "at some <foes>..." shown (EA4 L66D5)
SPGHEAD:jsr SETSVI
        ldx ftg
        lda GMON,x
        sta iid
        jsr MGEN
        lda cpend
        beq @r
        lda #0
        sta cpend
        lda #CT_AT
        jsr APC
        ldx ftg
        lda GCNT,x
        cmp #2
        bcs @some
        lda #CT_A
        jsr APC
        lda #0
        beq @nm
@some:  lda #CT_SOME
        jsr APC
        lda #1
@nm:    sta tmp4
        jsr APNAME
        lda #CT_DOTS
        jsr APC
        jmp BSHOW
@r:     rts
SPCONT: lda cpend
        bne :+
        jsr CASTOPEN
:       lda #0
        sta cpend
        rts
CASTOPEN:
        jsr BSTART
        jsr APHERO
        lda #CT_CASTS
        jsr APC
        lda #1
        sta cpend
        rts
.popseg
; a foe's blow hit hero hb (pH) without killing him: its monster's effect fc8 (EA4 L5639) -> carry set = it is told (" and poisons him!" ...), clear = "."
FOEFX:  lda fc8
        bne :+
        clc
        rts
:       ldy #CH_STATUS
        cmp #1
        beq @pois
        cmp #3
        beq @nuts
        cmp #2
        beq @drain
        cmp #4
        beq @with
        cmp #5
        beq @poss
        ldy #CH_COND_HI                 ; 6: stoned (status 4), 7: a critical hit - dead (3, L5680): no hit points left
        lda #0
        sta (pH),y
        iny
        sta (pH),y
        lda #4
        ldx fc8
        cpx #6
        beq @st
        lda #3
@st:    ldy #CH_STATUS
        sta (pH),y
@yes:   sec
        rts
@nuts:  lda #7                          ; insanity (L565E: status 7), poison (L5699: status 1) - only a hero without an ailment takes it, the words come anyway
        .byte $2C
@pois:  lda #1
        tax
        lda (pH),y
        bne @yes
        txa
        sta (pH),y
        sec
        rts
@poss:  ldy #CH_COND_HI                 ; possessed (L572D): 100 hit points, status 6
        lda #0
        sta (pH),y
        iny
        lda #100
        sta (pH),y
        lda #6
        bne @st
@with:  lda hb                          ; withered (L56FB): not the ally
        beq @no2
        jsr FWQ
        sec
        rts
@drain: lda hb                          ; a level drained (L56B4): not the ally, not below level 1; the experience becomes what the new level takes (L451A)
        beq @no2
        ldy #CH_LVL
        lda (pH),y
        sec
        sbc #1
        sta tn
        dey
        lda (pH),y
        sbc #0
        sta t2
        ora tn
        beq @no
        lda t2
        sta (pH),y
        iny
        lda tn
        sta (pH),y
        bne :+
        dec t2
:       dec tn
        jsr XPREQ
        ldx #0
        ldy #CH_EXP
:       lda BCDBUF,x
        sta (pH),y
        iny
        inx
        cpx #12
        bne :-
        sec
        rts
@no:
@no2:   clc
        rts
; carry clear: "."  carry set: the effect fc8 (0 = ", killing ") + him / it + "!"
OUTTAIL:bcs :+
        lda #'.'
        jmp APCH
:       lda fc8
        clc
        adc #CT_EFF0
        jsr APC
        jsr APPRON
        lda #'!'
        jmp APCH
APPRON: lda #CT_IT
        ldx fgen
        beq :+
        lda #CT_HIM
:       jmp APC
; the rest of a damage line (fdl/fdh): carry set = the target died (or the effect fc8 took hold); shown.  fspm, ftimes are reset.
DMGTAIL:php
        lda fspm
        beq @blow
        lda fsvi
        clc
        adc #CT_SV0
        jsr APC
        jsr APPRON
        lda #CT_SFOR
        bne @n
@blow:  lda #CT_ANDHITS
        jsr APC
        lda ftimes
        beq :+
        clc
        adc #'1'
        jsr APCH
        lda #CT_TIMES
        jsr APC
:       lda #CT_FOR
@n:     jsr APC
        jsr APN16
        jsr APPTS
        plp
        jsr OUTTAIL
        lda #0
        sta fspm
        sta ftimes
        jmp BSHOW
APS6:   jsr COPY6
        jmp APS
FSAYHERO6:
        jsr COPY6
        jmp FSAYHERO
SAYHERO6:
        jsr COPY6
        jmp SAYHERO
FSAY6:  jsr COPY6
        jmp FSAY
SAYLINE6:
        jsr COPY6
        jmp SAYLINE
PS6:    jsr COPY6
        jmp PS

PRINTZ: stx pS                  ; x/y = zero-terminated string sent to OSWRCH (VDU codes allowed)
        sty pS+1
        ldy #0
@l:     lda (pS),y
        beq @d
        jsr OSWRCH
        iny
        bne @l
@d:     rts
PDEC:   ldx #0                  ; print a (0..99) as two characters, leading space
@t:     cmp #10
        bcc @u
        sbc #10
        inx
        bne @t
@u:     pha
        txa
        beq @sp
        ora #'0'
        jmp @w
@sp:    lda #' '
@w:     jsr OSWRCH
        pla
        ora #'0'
        jmp OSWRCH

; ---- the step hook: proc_sinister_street.asm ----
; the cell the party stands on -> a (sample_view_cell at the party's own coordinates)
CELLHERE:
        ldy posy
        lda B4_ROW30LO,y
        clc
        adc #<B4_MAP
        sta pS
        lda B4_ROW30HI,y
        adc #>B4_MAP
        sta pS+1
        ldy posx
        lda (pS),y
        rts
; proc_sinistr_strt: after every step / turn.  A feature square runs its location handler (check_barrier_tile -> LOCATION_HANDLERS);
; anything else is the street: name, "You face <dir>", 3D view.
DISPATCH:
        jsr CELLHERE
        sta curcell
        beq @street
        lsr
        lsr
        lsr                     ; feature index
        cmp #12
        bne :+
        jmp GUARDIAN            ; (city.s: the statues, C64 NM11)
:       cmp #13
        bne @n13
        lda #$0F                ; $0D: the iron gate: a Master Key lets the party walk on, otherwise the gate screen
        jsr HASEFFECT
        bne @street
        jmp IRONGATE
@n13:   cmp #15
        bne @n15
        jmp SEWERS              ; the sewer entrance
@n15:   cmp #16
        bne :+
        jmp CREDITS             ; (the C64's building type 16: nm09 $AEB0 -> LAEEE[0] = $22 -> NM16, the credits)
:       cmp #20
        bne @n20
        pha
        lda #$0E                ; Mangar's Tower: with an Onyx Key the tower screen (22), without it the warding voice (20)
        jsr HASEFFECT
        beq @nokey
        pla
        lda #22
        pha
@nokey: pla
@n20:   cmp #23
        bcs @street
        asl
        tay
        lda B4_LOCDESC,y
        sta pdesc
        lda B4_LOCDESC+1,y
        sta pdesc+1
        ora pdesc
        beq @street             ; no screen for this handler yet (guardian, sewers, ...)
        ldy #0                  ; flags 0 = an empty building: an ambush on the way in, 1 in 4 (C64 NM0F: rnd and 3 = 0 -> $E1 = 0, the fight; the Z80's 1 in 3 differs)
        lda (pdesc),y
        bne @run
        lda encon               ; (0: the tests' "no random fights")
        beq @run
        jsr RND
        and #3
        bne @run
        lda pdesc+1
        pha
        lda pdesc
        pha
        jsr FIGHT               ; (a lost fight does not come back: ovl.s FIGHTEND -> walk.s WIPEOUT)
        pla
        sta pdesc
        pla
        sta pdesc+1
        jsr CITYSCREEN
@run:   jmp RUNLOC
@street:lda #$38                ; FIND_INN 4 -> default id $34 + 4 = "Skara Brae"
        jsr FINDINN
        jsr SHOWNAME
        jsr CLRP
        lda #35                 ; show_you_are: main pool "You face " + the compass word ($BA + facing)
        jsr PMAIN
        ldx #<B4_T_COMPS                ; ("north." ...: the Z80's words end ", " for SCSI's sentence)
        ldy #>B4_T_COMPS
        lda face
        jsr PMSG
        jsr DRAW_VIEW
        lda posy                ; teleport: (x = $19, y = 2) throws the party to y = 7 (after the view was drawn, as in the Z80)
        cmp #2
        bne @nt
        lda posx
        cmp #$19
        bne @nt
        lda #7
        sta posy
@nt:    jmp STATUS

.pushseg
.segment "OVL"                          ; (city only: DISPATCH reaches the location screens while the city overlay is in)
; a location screen: descriptor = flags (1 = any key leaves), name object, picture ($FF none), message ids..., $FF
RUNLOC: ldy #0                  ; at night the shop (flags 3) and the Review Board (flags 7) show their closed screens
        lda c_part
        beq @day
        lda (pdesc),y
        ldx #23
        cmp #3
        beq @swap
        ldx #24
        cmp #7
        bne @day
@swap:  txa
        asl
        tay
        lda B4_LOCDESC,y
        sta pdesc
        lda B4_LOCDESC+1,y
        sta pdesc+1
@day:   ldy #1
        lda (pdesc),y
        clc
        adc #$34                ; SHOW_NAME_AND_PICTURE: find_inn's default id = object + $34
        jsr FINDINN
        jsr SHOWNAME
        ldy #2
        lda (pdesc),y
        cmp #$FF
        beq @nopic
        jsr SHOW_PIC
@nopic: jsr CLRP
        ldy #3
@m:     lda (pdesc),y
        cmp #$FF
        beq @key
        sty tslot
        jsr PCITY
        ldy tslot
        iny
        jmp @m
@key:   jsr GETKEY
        sta tmp
        ldy #0
        lda (pdesc),y           ; flags select the key handler: a = key -> a = 0 keep waiting, 1 leave, 2 redraw the screen
        asl
        tax
        lda KEYH,x
        sta pS
        lda KEYH+1,x
        sta pS+1
        lda tmp
        jsr @call
        cmp #1
        beq @out
        cmp #2
        bne @key
        jmp RUNLOC
@call:  jmp (pS)
@out:   jmp LOCOUT
.popseg
LOCOUT: jsr CLRP                ; process_exit: clear the panel, turn round, step out, run the step hook again
        lda face
        eor #2
        sta face
        jsr DOWALK
        jmp DISPATCH

; ---- the credits (C64 NM16, building type 16: the square east of the Guild's neighbour, x 26 y 15): Michael Cranford's picture (42), "Bard's Tale" in the
; header, the five paragraphs with the C64's waits (30, 20, 15, then 8 after each name: units of 0.2 s, EA3 $1A7A), "(Press a key to exit)", out as from any building ----
.pushseg
.segment "OVL"                          ; (city only: DISPATCH reaches it while the city overlay is in)
CREDITS:lda #42
        jsr MONPIC2
        jsr NAMECLR
        ldx #<S_CRN
        ldy #>S_CRN
        jsr COPY6
        stx pS
        sty pS+1
        jsr NAMETXT
        jsr CLRP
        ldx #0
@l:     stx crx
        lda CRLO,x
        ldy CRHI,x
        tax
        jsr PS6
        ldx crx
        lda CRW,x
        beq @k
        jsr DELAYU
        ldx crx
        inx
        bne @l
@k:     jsr GETKEY
        jmp LOCOUT
.pushseg
.segment "BSSM"                         ; (after the MID code: bt.cfg, cleared by INIT)
crx:    .res 1
.popseg
.pushseg
.segment "STRA"
S_CRN:  .byte "Bard's Tale",0
.popseg
CRW:    .byte 30, 20, 15, 8, 8, 8, 8, 8, 0
CRLO:   .byte <CR1, <CR2, <CR3, <CR4, <CR5, <CR6, <CR7, <CR8, <CR9
CRHI:   .byte >CR1, >CR2, >CR3, >CR4, >CR5, >CR6, >CR7, >CR8, >CR9
.popseg
.pushseg
.segment "STRA"                         ; (ANDY &8400: printed through COPY6; the C64's text, nm16 $B6C4.., its line breaks)
CR1:    .byte "THE BARD'S TALE was designed and programmed by Michael Cranford, pictured at left.",0
CR2:    .byte 13,13,"It was created at Interplay Productions, in Irvine, California.",0
CR3:    .byte 13,13,"Mike wishes to express his gratitude to a number of people who assisted on THE BARD'S TALE:",0
CR4:    .byte 13,13,"Dave Lowery",13,"(Artwork)",0
CR5:    .byte 13,13,"Larry Holland",13,"(Music)",0
CR6:    .byte 13,13,"Brian Fargo",13,"(Dungeons)",0
CR7:    .byte 13,13,"Bill Heineman",13,"(Anim. Packer)",0
CR8:    .byte 13,13,"Jay Patel",13,"(For not letting me forget my sunglasses when we go out to eat)",0
.popseg
.pushseg
.segment "STRK"                         ; (bank 6: ANDY is full)
CR9:    .byte 13,13,"(Press a key to exit)",0
.popseg

; do_walk: one square along the facing, no bounds check (as in the original)
DOWALK: ldx face
        bne @1
        inc posy
        rts
@1:     dex
        bne @2
        inc posx
        rts
@2:     dex
        bne @3
        dec posy
        rts
@3:     dec posx
        rts
; the demo refuses to walk off the 30 x 30 map; a = 0 if it moved, else the party stays and a != 0
GWALK:  lda posx
        sta oldx
        lda posy
        sta oldy
        jsr DOWALK
        lda posx
        cmp #30
        bcs @bad
        lda posy
        cmp #30
        bcs @bad
        lda #0
        rts
@bad:   lda oldx
        sta posx
        lda oldy
        sta posy
        lda #1
        rts

; ---- status column ----
STATUS: ldx #<STXT
        ldy #>STXT
        jsr PRINTZ
        lda face
        asl
        sta tmp
        asl
        clc
        adc tmp
        tay
        ldx #0
@n:     lda FACES,y
        jsr OSWRCH
        iny
        inx
        cpx #5
        bne @n
        ldx #<SXY
        ldy #>SXY
        jsr PRINTZ6
        lda posx
        jsr PDEC
        ldx #<SXY2
        ldy #>SXY2
        jsr PRINTZ6
        lda posy
        jsr PDEC
        jmp RESTOREWIN

.ifndef LEGACY
.pushseg
.segment "STRA"
LEGENDTXT: .byte "I forward  J left  L right  K kick door",0
.popseg
.endif
.ifdef LEGACY
PANELTXT:.byte 26,31,1,25,"I forward  J left  L right  K kick door",0
.endif
STXT:   .byte 28,24,2,38,2,12,0           ; the status line: the top row inside the panel
FACES:  .byte "North",0,"East ",0,"South",0,"West ",0,"     ",0

; INIT's one-shot part runs in page 4 (segment INIT: !BOOT carries it, the loader copies it there and has already unpacked the initial party into HEROES); it then goes on
; here, and page 4 becomes ENCBUF.  (The loader has put the title picture up, set the mode and palette and loaded everything, the city overlay included.)
.pushseg
.segment "INIT"
INIT:   sei
        lda #DATABANK           ; bank 4 in for good (the loader is *RUN by the DFS and leaves its ROM - 9 - in &F4: b-em 2026-11-20)
        sta ROMSEL_SH
        sta ROMSEL
        ldx #0                 ; CLRBSS: the variables kept in free RAM (segments BSSA, BSSC, BSSD: bt.cfg) start at zero, as they did inside the code
        txa
@z:     cpx #<__BSSA_SIZE__
        bcs :+
        sta __BSSA_RUN__,x
:       cpx #<__BSSC_SIZE__
        bcs :+
        sta __BSSC_RUN__,x
:       cpx #<__BSSD_SIZE__
        bcs :+
        sta __BSSD_RUN__,x
:       cpx #<__BSSM_SIZE__
        bcs :+
        sta __BSSM_RUN__,x
:       cpx #$3E                ; (zero page &00-&3D: segment ZPV)
        bcs :+
        sta $00,x
:
        inx
        bne @z
        cli
        jsr SNDINIT             ; (the music's interrupt, the SN quiet)
        ldx #1
        lda #1                  ; logical 1 = red, 2 = blue (3 = white already)
        jsr SETPAL
        ldx #2
        lda #4
        jsr SETPAL
        lda #1
        sta palset              ; (WALLPAL puts the game's palette back)
        lda #229                ; OSBYTE 229,1: ESCAPE returns code 27 instead of raising the escape condition
        ldx #1
        ldy #0
        jsr OSBYTE
        lda $FE44               ; seed the random number generator from the system VIA timer
        sta rnd0
        lda #$A5
        sta rnd1
        lda B4_START            ; initial position from the image's game-variable block
        sta posx
        lda B4_START+1
        sta posy
        lda B4_START+2
        sta face
        lda #DATABANK
        sta sprbank             ; city sprites live in bank 4
        jmp INIT2

; once, from INIT: the SN quiet, the converter reset, IRQ1V hooked, the timer at 60 Hz (snd.s)
SNDINIT:sei
        jsr SN_BEGIN
        jsr SN_SILENCE
        jsr SN_END
        lda #<MUS_RESET
        ldy #>MUS_RESET
        jsr CALL7
        sei
        lda IRQ1V
        sta oldirq
        lda IRQ1V+1
        sta oldirq+1
        lda #<SNDIRQ
        sta IRQ1V
        lda #>SNDIRQ
        sta IRQ1V+1
        lda UVIA+$0B            ; ACR: timer 1 free-running
        and #$3F
        ora #$40
        sta UVIA+$0B
        lda #<16665             ; 1 MHz / 60 - 2
        sta UVIA+$04
        lda #>16665
        sta UVIA+$05
        lda #$E0                ; timer 1 (the music) and timer 2 (the palette split) interrupts
        sta UVIA+$0E
        lda #0
        sta mbusy
        cli
        rts
.popseg
INIT2:  jsr CLRSCR              ; the title picture and its text are gone before the first game screen
        jsr WALLPAL
        jsr CITYSCREEN
        jsr ROSTER
        jsr DISPATCH
MAIN:   ldx #1                  ; the C64's click after every redraw of the street (nm09 $AE3C -> $AF8C)
        jsr BEEP
MAINK:  jsr GETWALK
        bne :+
        jsr ENCGO               ; the wait timed out: an ambush (the C64's idle rule)
        jsr DISPATCH
        jmp MAIN
:       cmp #'?'                ; (C64 nm09: '?' runs module NM10 - city.s CITYQ; the view is redrawn and clicks after it)
        bne :+
        jsr CITYQ
        jmp MAIN
:       cmp #27                 ; ESCAPE: "[Pausing]" (clock.s)
        bne :+
        jsr WPAUSE
        jsr DISPATCH
        jmp MAIN
:       jsr WALKKEY             ; 1-6 a hero's sheet, N new order, P party attack (walk.s; C64 EA4 L45AA); else a = the key in upper case
        bcs MAIN
        cmp #'J'
        beq TURNL
        cmp #'L'
        beq TURNR
        cmp #'I'
        beq FWD
        cmp #'K'
        beq KICK
        cmp #'C'
        beq @cast
        cmp #'B'
        beq @song
        cmp #'V'
        beq @vkey
        cmp #'U'
        bne MAIN
        jsr FIELDUSE                    ; use an item (a torch ...)
        jsr DISPATCH
        jmp MAIN
@cast:  jsr FIELDCAST                   ; cast a spell (healing outside a fight)
        jsr DISPATCH
        jmp MAIN
@song:  jsr FIELDSONG                   ; a Bard's travel song (song.s)
        jsr DISPATCH
        jmp MAIN
@vkey:  jsr MVKEY                       ; V: sound on / off (the C64's travel key)
        jmp MAINK
TURNL:  lda face
        sec
        sbc #1
        jmp TURN
TURNR:  lda face
        clc
        adc #1
TURN:   and #3
        sta face
        jsr ENCCHK              ; (in the city a turn rolls for an encounter too)
        jsr DISPATCH
        jmp MAIN
; move_forward: a wall type in the cell ahead blocks (beep); otherwise walk
FWD:    jsr SAMPLE
        lda CELL+8
        and #7
        bne BLOCK
        jmp WALK
; kick_door: nothing ahead -> just walk; otherwise step onto the obstacle's square and run its handler
KICK:   jsr SAMPLE
        lda CELL+8
        beq WALK
        jsr GWALK
        bne BLOCK
        jsr DISPATCH
        jmp MAIN
WALK:   jsr GWALK
        bne BLOCK
        jsr ENCCHK              ; a random encounter on the street
        jsr DISPATCH
        jmp MAIN
BLOCK:  ldx #0                   ; (snd.s: the C64's beep for a wall in the city, nm09)
        jsr BEEP
        jmp MAINK
; the random encounter roll of the C64 version (city module NM09 after a step or a turn, dungeon module NM02 after a forward step: jsr $082A, lda $5A, and #$3F, bne):
; carry set = an ambush, 1 chance in 64.  (The C64 also times out its key wait at random, see GETKEY / idleamb; the Z80 only has that idle roll.)
ENCROLL:jsr RND
        and #63
        beq @y
        clc
        rts
@y:     sec
        rts
; city: a step or a turn may start a fight (a lost one ends at the Guild's square: walk.s WIPEOUT)
ENCCHK: lda encon
        beq ENCRET
        jsr ENCROLL
        bcc ENCRET
ENCGO:  jsr FIGHT
        jsr CITYSCREEN
ENCRET: rts

; ---- key handlers for the location screens (flags in the descriptor) ----
KEYH:   .word KEY0, KEY1, KEYGUILD, KEYHERO, KEYHERO, KEYHERO, KEYTAV, KEYREV, KEYTOWER, KEYMAD
HEROH:  .word SHOPMENU, TEMPLEHERO, ROSCOEHERO     ; flags 3, 4, 5
KEY0:   and #$DF                ; only E leaves
        cmp #'E'
        bne :+
        jmp LEAVE
:
        lda #0
        rts
KEY1:   lda #1                  ; any key leaves
        rts
LEAVE:  lda #1
        rts
KEYGUILD:
        jsr GUILDK              ; 1-6 view a member, N new order (the C64's Guild, nm1b; walk.s); else a = the key in upper case
        bcs @rd
        cmp #'C'
        bne @r
        jsr CREATE
@rd:    lda #2
        rts
@r:     cmp #'R'
        bne @s
        jsr REMOVE
        lda #2
        rts
@s:     cmp #'S'
        bne @l
        jsr GSAVE
        lda #2
        rts
@l:     cmp #'L'
        bne @q
        jsr GLOAD
        lda #2
        rts
@q:     cmp #'Q'
        bne @e
        jsr GQUIT
        lda #2
        rts
@e:     cmp #'E'
        bne @no
        jsr COUNTHEROES         ; exit_guild: refused while nobody is in the party
        beq @no
        lda #31                 ; leaving the Guild sets the clock to early morning
        sta c_outer
        lda #0
        sta c_part
        sta c_copy
        lda #1
        rts
@no:    lda #0
        rts
KEYHERO:                        ; shop / temple / Roscoe's: a hero number opens that hero's menu, E leaves
        sta tmp
        and #$DF
        cmp #'E'
        bne :+
        jmp LEAVE
:
        lda tmp
        sec
        sbc #'1'
        cmp #6
        bcs @no
        clc
        adc #1
        sta hb
        tax
        jsr HEROPTR
        ldy #0
        lda (pH),y
        beq @no                 ; no hero in that slot
        ldy #0
        lda (pdesc),y
        sec
        sbc #3
        asl
        tax
        lda HEROH,x
        sta pS
        lda HEROH+1,x
        sta pS+1
        jsr @call
        lda #2
        rts
@no:    lda #0
        rts
@call:  jmp (pS)
KEYTAV: and #$DF
        cmp #'E'
        bne :+
        jmp LEAVE
:
        jsr TAVERNKEY
        bcc @no
        lda #2
        rts
@no:    lda #0
        rts
KEYREV: and #$DF
        cmp #'E'
        bne :+
        jmp LEAVE
:
        jsr REVIEWKEY
        bcc @no
        lda #2
        rts
@no:    lda #0
        rts

; the city screen furniture: clear, key legend, roster, panel window (also used when coming back from a dungeon)
CITYSCREEN:
        ldx #<WIN_FULL
        ldy #>WIN_FULL
        jsr PRINTZ
        lda #12
        jsr OSWRCH              ; CLS
.ifdef LEGACY
        ldx #<PANELTXT
        ldy #>PANELTXT
        jsr PRINTZ
.else
        lda #0
        jsr DRAWCHROME          ; the frame (panel layout); the key legend on row 25 is drawn by ROSTER (slot 0 empty)
.endif
        lda #0
        sta widemode
        jsr RESTOREWIN
.ifndef LEGACY
        jsr RINVAL              ; (the screen was cleared: draw every roster row)
.endif
        jmp ROSTER

.pushseg
.segment "STRK"                         ; (ANDY &8900: printed through COPY6 - moved here 2026-11-21 for room)
WIN_PANEL:  .byte 28,24,20,38,3,0   ; (left, bottom, right, top): one column wider than PANEL_W so the OS never wraps by itself
WIN_WIDE:   .byte 28,1,23,38,3,0    ; shop lists: the view area and the panel as one window (text columns 1..38 are used)
S_DIES:  .byte " is slain!",0
SXY:    .byte " X",0
SXY2:   .byte " Y",0
.popseg