; Bard's Tale BBC Master port - spells (first slice): the 4-letter code typed by the player, the class / level / spell point checks, and the effects of
; four families: 1 = damage to one foe (parameter d4 per caster level), 2 = damage to every member of a foe group (parameter d4 each),
; 3 = heal / cure one hero, 4 = heal / cure the party.  The tables are the original's (tools/make_data.py -> bank 6 at SP_NAMES ...).
; Rules read from upstream: process_spell, who_cast_spell, spell_heal_and_cure, resolve_spell_effect, roll_damage_dice, spell_breath_attack.
; NOT ported yet: the saving throw / repelled result, damage-type immunities, the other 50 spells (light, summons, buffs, eyes ...), the item half-cost.
.segment "CODE2"
.include "spell.inc"

.pushseg
.segment "BSSD"                         ; (variables in free RAM, page 9: cleared by INIT)
spi: .res 1 ; the spell: index in the tables
.popseg
.pushseg
.segment "BSSD"                         ; (variables in free RAM, page 9: cleared by INIT)
spcost: .res 1 
.popseg
.pushseg
.segment "BSSD"                         ; (variables in free RAM, page 9: cleared by INIT)
sptype: .res 1 
.popseg
.pushseg
.segment "BSSD"                         ; (variables in free RAM, page 9: cleared by INIT)
spparam: .res 1 
.popseg
.pushseg
.segment "BSSD"                         ; (variables in free RAM, page 9: cleared by INIT)
spcl: .res 1 ; class (0..3, stream order) << 4 | level
.popseg
.pushseg
.segment "BSSD"                         ; (variables in free RAM, page 9: cleared by INIT)
spfam: .res 1 
.popseg
.pushseg
.segment "BSSD"                         ; (variables in free RAM, page 9: cleared by INIT)
incombat: .res 1 ; 1 while a fight is on: spells with type bit 3 ($08) may be cast; outside, type bit 4 ($10)
.popseg
.pushseg
.segment "BSSD"                         ; (variables in free RAM, page 9: cleared by INIT)
spdone: .res 1 
.popseg
.pushseg
.segment "BSSD"                         ; (variables in free RAM, page 9: cleared by INIT)
sppre: .res 1 ; 1 while a queued combat spell is carried out: its target was chosen at command time (fgsel / hb), the handlers do not ask again
.popseg
CLMAP:   .byte $41, $40, $42, $43       ; the hero record's level byte for the stream classes conjurer, sorcerer, magician, wizard
S_DOTS:  .byte "...",0
S_MKLIGHT:.byte " makes a light.",0
S_CANT:  .byte "You can't use that.",0
S_TRY:   .byte "Try again!",0
S_NYET:  .byte "That spell is not in this version yet.",0
S_CASTS: .byte " casts a spell.",0
S_CURED: .byte " is cured.",0

; d4 into a (1..4); RND clobbers tmp4
D4:     jsr RND
        and #3
        clc
        adc #1
        rts
; one line: hero name + the string at x/y
SAYHERO:stx pS
        sty pS+1
        jsr BSTART
        jsr APHERO
        ldx pS
        ldy pS+1
        jsr APS
        jmp BSHOW
; one line: the string at x/y
SAYLINE:stx pS
        sty pS+1
        jsr BSTART
        ldx pS
        ldy pS+1
        jsr APS
        jmp BSHOW

; ---- the whole cast: fh = the caster's slot.  Carry clear = the spell was cast (the turn is used), set = nothing happened ----
SPCAST: jsr CLRP
        ldx #<S_SPELLQ
        ldy #>S_SPELLQ
        jsr PS6                          ; (PS: 13 = a new line; PRINTZ would only return the carriage)
        jsr TEXTIN
        bcc :+
        sec                             ; empty line / ESC
        rts
:
        lda nlen
        cmp #4
        bne @try
        jsr SPFIND
        bcc @found
@try:   ldx #<S_TRY
        ldy #>S_TRY
        jsr SAYLINE
        jmp @bad
@found: ldx fh
        jsr HEROPTR
        lda spcl                        ; the caster's level in that art must reach the spell's level
        lsr
        lsr
        lsr
        lsr
        tax
        ldy CLMAP,x
        lda (pH),y
        sta tmp3
        lda spcl
        and #15
        cmp tmp3
        beq @lvok
        bcc @lvok
        ldx #<S_KNOW
        ldy #>S_KNOW
        jsr SAYLINE6
        jmp @bad
@lvok:  lda incombat                    ; castable now?  type bit 3 = in combat, bit 4 = outside
        beq @field
        lda sptype
        and #8
        bne @avail
        ldx #<S_NOTC
        ldy #>S_NOTC
        jsr SAYLINE6
        jmp @bad
@field: lda sptype
        and #$10
        bne @avail
        ldx #<S_NOTF
        ldy #>S_NOTF
        jsr SAYLINE6
        jmp @bad
@avail: lda spi                         ; TRZP (trap zap, spell 3) has no field effect of its own: it is accepted so a chest can use it
        cmp #3
        beq @have
        lda spfam
        bne @have
        ldx #<S_NYET
        ldy #>S_NYET
        jsr SAYLINE
        jmp @bad
@have:  ldy #CH_SP_HI                   ; spell points: current (16 bit) against the cost
        lda (pH),y
        bne @pay
        iny
        lda (pH),y
        cmp spcost
        bcs @pay
        ldx #<S_NOSP
        ldy #>S_NOSP
        jsr SAYLINE6
        jmp @bad
@pay:   lda incombat                    ; in a fight the spell is only chosen here (option_is_found): it is paid for and cast on the hero's turn (fight.s HCAST)
        beq @fld
        clc
        rts
@fld:   lda chestm                      ; at a chest only TRZP is cast (and paid for)
        beq :+
        lda spi
        cmp #3
        bne @out
:       ldy #CH_SP_LO                   ; (16-bit subtract)
        lda (pH),y
        sec
        sbc spcost
        sta (pH),y
        dey
        lda (pH),y
        sbc #0
        sta (pH),y
        jsr CLRP
        ldx #<S_CASTS
        ldy #>S_CASTS
        jsr SAYHERO
        jmp SPRUN
@bad:   jsr ANYKEY
@out:   sec
        rts

; ---- look the typed code (TEXTBUF) up in bank 6: carry clear = found, spi and the spell's table values loaded ----
SPFIND: jsr PAGE6
        lda #<SP_NAMES
        sta pS
        lda #>SP_NAMES
        sta pS+1
        ldx #0
@s:     ldy #0
@c:     lda (pS),y
        cmp TEXTBUF,y
        bne @n
        iny
        cpy #4
        bne @c
        jsr SPLOADX
        jsr PAGE4
        clc
        rts
@n:     lda pS
        clc
        adc #4
        sta pS
        bcc :+
        inc pS+1
:       inx
        cpx #SP_N
        bne @s
        jsr PAGE4
        sec
        rts

; spell x: its table values (bank 6 paged in)
SPLOADX:stx spi
        lda SP_COST,x
        sta spcost
        lda SP_TYPE,x
        sta sptype
        lda SP_PARAM,x
        sta spparam
        lda SP_CL,x
        sta spcl
        lda SP_FAM,x
        sta spfam
        rts

; the effect of the spell loaded (carry clear on return = it worked)
SPRUN:  lda antimag                     ; an anti-magic square: "but it fizzled!" (C64 EA4 L640E: $F3)
        beq :+
        ldx #<S_FIZZ
        ldy #>S_FIZZ
        jsr SAYLINE6
        clc
        rts
:       lda spi
        cmp #3
        bne :+
        clc                             ; TRZP: the chest looks at it afterwards
        rts
:       lda spfam
        cmp #26                         ; PHDO (C64 EA4 $6DC0, Z80 spell_reveal_secret): underground, unless the level forbids it, the wall ahead opens until the next turn / step
        bne @n26
        lda dunder
        beq @ph
        lda P_NOPHASE
        bne @ph
        lda #0
        sta SA
        lda #1
        sta dphase
@ph:    ldx #<S_DOTS
        ldy #>S_DOTS
        jsr SAYLINE
        clc
        rts
@n26:   cmp #28
        bne :+
        jmp SPAPAR
:       cmp #27
        bne :+
        jmp SPSCSI
:       cmp #1
        bne :+
        jmp SPDMG1
:       cmp #2
        bne :+
        jmp SPDMGG
:       cmp #5
        bne :+
        jmp SPLIGHT
:       cmp #6
        bcc @heal
        cmp #10
        bcs @grp
        jmp SPTIME
@grp:   lda incombat                    ; 10..24: effects on the fight's data (the overlay): only in a fight
        bne @fight
        ldx #<S_DOTS
        ldy #>S_DOTS
        jsr SAYLINE
        clc
        rts
@fight: jmp SPGMOD
@heal:  jmp SPHEAL

; ---- family 27: SCSI (C64 EA4 $6E10, Z80 show_location_info), the C64's wording ($931E..$93BA): underground "You face north, and are:" / "0 levels below," / "5 squares north" /
; "2 squares east of the entry stairs." - the floor is the teleport-list index (dmode, 0 = the first floor), above / below from the level's stairs flag, the coordinates as they are
; (north / east words are fixed: Z80 words $BA / $BB); in the city "You face north, and are in Skara Brae."  The plural "s" when the count is not 1 (the C64's "/\s\"). ----
S_DIRW: .byte "north, ",0,"east, ",0,"south, ",0,"west, ",0
S_DIRO: .byte 0,8,15,23                 ; offsets of the four words (each with its zero)
S_ARE:  .byte "and are:",13,13,0
S_LEV:  .byte " level",0
S_BEL:  .byte " below,",13,0
S_ABV:  .byte " above,",13,0
S_SQ:   .byte " square",0
SPSCSI: jsr CLRP                        ; the text is built in ENCBUF and printed word-wrapped (BSHOW)
        jsr BSTART
        ldx #<S_YF
        ldy #>S_YF
        jsr APS6
        lda face
        ldx dunder
        beq :+
        lda dface
:       and #3
        tax
        lda S_DIRO,x
        clc
        adc #<S_DIRW
        tax
        lda #>S_DIRW
        adc #0
        tay
        jsr APS
        lda dunder
        bne @dun
        ldx #<S_INSB
        ldy #>S_INSB
        jsr APS6
        jmp @show
@dun:   ldx #<S_ARE
        ldy #>S_ARE
        jsr APS
        lda dmode
        jsr SNUM
        ldx #<S_LEV
        ldy #>S_LEV
        lda dmode
        jsr SPLURAL
        ldx #<S_BEL
        ldy #>S_BEL
        lda P_STAIRF
        beq :+
        ldx #<S_ABV
        ldy #>S_ABV
:       jsr APS
        lda dy
        jsr SNUM
        ldx #<S_SQ
        ldy #>S_SQ
        lda dy
        jsr SPLURAL
        ldx #<S_NOR
        ldy #>S_NOR
        jsr APS6
        lda dx
        jsr SNUM
        ldx #<S_SQ
        ldy #>S_SQ
        lda dx
        jsr SPLURAL
        ldx #<S_EAST
        ldy #>S_EAST
        jsr APS6
@show:  jsr BSHOW
        clc
        rts
; append the word at x/y, then "s" unless a = 1
SPLURAL:pha
        jsr APS
        pla
        cmp #1
        beq :+
        lda #'s'
        jmp APCH
:       rts
; append a (0..99) in decimal, no padding
SNUM:   ldx #0
@t:     cmp #10
        bcc @u
        sbc #10
        inx
        bne @t
@u:     pha
        txa
        beq :+
        ora #'0'
        jsr APCH
:       pla
        ora #'0'
        jmp APCH

; ---- family 28: APAR (C64 EA4 $6F97, Z80 proc_teleport): underground and outside a fight only ("..." otherwise).  Three signed offsets, each -21..+21 (I = +1, J = -1: the
; walking keys "forward" / "left", which is what the C64's $95 / $88 are; SPACE accepts): north (to the N-S coordinate), east (W-E), down / up (the floor index, the label from the
; level's stairs flag); each result wraps into 0..21.  "Abort? (Y-N)": N goes.  The floor must exist in the level's list and be open to teleporting (P_LIST / P_TOK $FF = no;
; ORIGINAL BUG FIXED: the C64 / Z80 test list[d] and list[d+8] for any d up to 21, reading past the 8-entry list - "down 8" from the Sewers landed in the Cellars; only 0..7 here).
; Same floor: new square, the view is redrawn (the level's hook_street_step = refresh_dungeon_view); another floor: loaded, square and facing kept. ----
S_TNE:  .byte "North: ",0,"East : ",0,"Down : ",0,"Up   : ",0
.pushseg
.segment "BSSD"                         ; (variables in free RAM, page 9: cleared by INIT)
abase: .res 1 
.popseg
.pushseg
.segment "BSSD"                         ; (variables in free RAM, page 9: cleared by INIT)
adel: .res 1 
.popseg
.pushseg
.segment "BSSD"                         ; (variables in free RAM, page 9: cleared by INIT)
alen: .res 1 
.popseg
.pushseg
.segment "BSSD"                         ; (variables in free RAM, page 9: cleared by INIT)
ares: .res 3 
.popseg
SPAPAR: lda dunder
        beq @dots
        lda incombat
        beq :+
@dots:  ldx #<S_DOTS
        ldy #>S_DOTS
        jsr SAYLINE
        clc
        rts
:       jsr CLRP
        ldx #<S_TELE
        ldy #>S_TELE
        jsr SAYLINE6                     ; (ends with a blank line)
        ldx #<S_TNE
        ldy #>S_TNE
        jsr PS
        lda dy
        jsr APVAL
        sta ares
        ldx #<(S_TNE+8)
        ldy #>(S_TNE+8)
        jsr PS
        lda dx
        jsr APVAL
        sta ares+1
        ldx #<(S_TNE+16)
        ldy #>(S_TNE+16)
        lda P_STAIRF
        beq :+
        ldx #<(S_TNE+24)
        ldy #>(S_TNE+24)
:       jsr PS
        lda dmode
        jsr APVAL
        sta ares+2
        ldx #<S_ABRT
        ldy #>S_ABRT
        jsr PS6
@yn:    jsr GETKEY
        and #$DF
        cmp #'Y'
        beq @no
        cmp #'N'
        bne @yn
        ldx ares+2                      ; the floor: in the list (0..7) and open to teleporting
        cpx #8
        bcs @no
        lda P_LIST,x
        bmi @no
        lda P_TOK,x
        bmi @no
        lda ares
        sta dy
        lda ares+1
        sta dx
        lda #0                          ; (APAR frees the party from a "stuck" square, C64 L7021)
        sta dstuck
        cpx dmode
        beq @no
        stx dmode
        lda P_LIST,x
        clc
        adc #2
        sta dnext
        lda #2
        sta dleave
@no:    clc
        rts
; one offset: a = the base value; the offset is shown after the label (fixed cells, changed in place with delete); a = base + offset wrapped into 0..21 (adjust_value_updown)
APVAL:  sta abase
        lda #0
        sta adel
@show:  jsr BSTART
        lda adel
        bmi @neg
        pha
        lda #'+'
        bne @sg
@neg:   eor #$FF
        clc
        adc #1
        pha
        lda #'-'
@sg:    jsr APCH
        pla
        jsr SNUM
        ldx #0
@out:   lda ENCBUF,x
        jsr OSWRCH
        inx
        cpx ep
        bcc @out
        stx alen
@key:   jsr GETKEY
        cmp #' '
        beq @acc
        and #$DF
        cmp #'I'
        beq @inc
        cmp #'J'
        bne @key
        lda adel
        cmp #$EB                        ; -21
        beq @key
        dec adel
        jmp @redo
@inc:   lda adel
        cmp #21
        beq @key
        inc adel
@redo:  ldx alen
@del:   lda #127
        jsr OSWRCH
        dex
        bne @del
        jmp @show
@acc:   jsr NEWLINE
        lda adel
        bmi @wn
        clc
        adc abase
        cmp #22
        bcc @r
        sbc #22
        rts
@wn:    clc
        adc abase
        bcs @r
        adc #22
@r:     rts

; ---- family 5: light (light_the_light): the visible distance, the duration (+ 0..15 unless $FF = permanent), the secret-door sight.  Index spparam: the six spells, then the torch and the lamp,
; then The Seeker's Ballad by strength 1-4 (C64 EA4 L96D8 / L96E4 / L96F0 entries 8-11; song.s SONGLIGHT) ----
LRANGE: .byte 3, 4, 5, 5, 3, 5, 2, 2, 2, 3, 4, 5
LDUR:   .byte 40, 60, 80, 255, 30, 60, 28, 36, 32, 40, 48, 56
LREV:   .byte 0, 60, 80, 0, 0, 60, 0, 0, 0, 16, 24, 32
SPLIGHT:jsr SPLIGHTQ
        ldx #<S_DOTS
        ldy #>S_DOTS
        jsr SAYLINE
        clc
        rts
SPLIGHTQ:ldx spparam
        lda LRANGE,x
        sta dlight
        lda LDUR,x
        cmp #$FF
        beq @d
        sta spdone
        jsr RND
        and #15
        clc
        adc spdone
@d:     sta eff1f
        ldx spparam
        lda LREV,x
        beq @r
        cmp #$FF
        beq @s
        sta spdone
        jsr RND
        and #15
        sec                             ; (+1)
        adc spdone
@s:     sta eff28
@r:     rts

; ---- families 6..9: timed states.  The duration is the base (spparam; carpet: 20) + 1..16 unless $FF = permanent:
; 6 compass (eff21: the facing shows), 7 levitation (eff20), 8 shield (eff23), 9 eye (eff22 + the eye type, the top two bits of the spell type, for ANNOUNCE).
; The original's levitation and shield have no reader in the recovered code (they only count down); the compass shows the facing, the eye senses squares ahead.
SPTIME: lda spparam
        ldx spfam
        cpx #7
        bne :+
        lda #20
:       cmp #$FF
        beq @st
        sta spdone
        jsr RND
        and #15
        sec
        adc spdone
@st:    ldx spfam
        cpx #7
        bne :+
        sta eff20
        jmp @r
:       cpx #8
        bne :+
        sta eff23
        jmp @r
:       cpx #9
        bne :+
        sta eff22
        lda sptype
        lsr
        lsr
        lsr
        lsr
        lsr
        lsr
        sta eyetype
        jmp @r
:       sta eff21
@r:     ldx #<S_DOTS
        ldy #>S_DOTS
        jsr SAYLINE
        clc
        rts

.segment "FOV"                          ; (the damage spells run only in a fight: they work on the fight overlay's data)
; ---- the saving throw (check_flee_result / calc_defense_rating / calc_flee_speed): hero fh (pH) against foe group ftg.  The hero's rating L = min(level / 2, 18) + defence bonus + class
; term (the paladin's table by level, else CLASS_AC_BONUS) + (speed & 7) + 2 unless he wears an item of effect 6, + rnd(0..7) + 1; the group's rating A = monster id / 8 (4 when there is none)
; + rnd(0..7).  A < L: carry set = the spell takes full effect; L <= A < L + 4: a = 1 (partial: half the damage); A >= L + 4: a = 0 (resisted).  The defence bonus (spell ANMA) is not ported yet: 0. ----
.segment "CODE"                         ; (resident since 2026-11-19: the dungeon traps take the saving throw outside a fight too)
.pushseg
.segment "BSSM"                         ; (after the MID code: bt.cfg, cleared by INIT)
defbon: .res 1
svl:    .res 1
.popseg
HRATE:  ldy #CH_LVL-1                   ; (the hero's rating, pH = the hero -> svl; SAVE below compares it with the group's) the hero's level: min(level / 2, 18)
        lda (pH),y
        bne @cap
        iny
        lda (pH),y
        lsr
        cmp #$12
        bcc @lv
@cap:   lda #$12
@lv:    clc
        adc defbon
        sta svl
        lda #6                          ; gear: 2 points unless he wears an item with effect 6
        jsr EQUIPPED
        cmp #0
        bne @g0
        lda svl
        clc
        adc #2
        sta svl
@g0:    ldy #CH_CLASS
        lda (pH),y
        cmp #7                          ; a paladin: PALADIN_AC_BY_LEVEL[min(level / 2, 15)]
        bne @cl
        ldy #CH_LVL
        lda (pH),y
        lsr
        cmp #$10
        bcc :+
        lda #$0F
:       tax
        lda B4_PALAC,x
        jmp @add
@cl:    cmp #11
        bcc :+
        lda #0
:       tax
        lda B4_CLASSAC,x
@add:   clc
        adc svl
        sta svl
        ldy #CH_PARAMS+2                ; CHAR_SPEED ($12): its low 3 bits
        lda (pH),y
        and #7
        clc
        adc svl
        sta svl
        jsr RND
        and #7
        sec                             ; + rnd(0..7) + 1
        adc svl
        sta svl                         ; L
        rts
.segment "FOV"
SAVE:   jsr HRATE
        ldx ftg                         ; the group's rating A
        lda GMON,x
        bne :+
        lda #$20
:       lsr
        lsr
        lsr
        sta tmp3
        jsr RND
        and #7
        clc
        adc tmp3                        ; A
        cmp svl
        bcc @full                       ; A < L: full effect (carry set)
        sec
        sbc #4
        bcs :+
        lda #0
:       cmp svl
        bcs @none                       ; A - 4 >= L: resisted
        lda #1                          ; partial
        clc
        rts
@none:  lda #0
        clc
        rts
@full:  sec
        rts
.pushseg
.segment "STRA"                         ; (ANDY &8400: printed through COPY6)
S_NOEFF:.byte "but it had no effect!",0
.popseg
.pushseg
.segment "BSSF"                         ; (after the fight overlay: the fight overlay's variables, cleared when it comes in - ovl.s OVLIN)
fres:   .res 1
.popseg
; ---- families 10 / 11 / 12: effects on a foe group.  10 (MAST, HYIM) and 12 (FEAR, CURS) work only if the saving throw gives full effect (partial and resisted: "but it had no effect!");
; 10: the group loses its next turn; 12: its armour class modifier rises by SPELL_AC_DELTA[param] (1, 3); 11 (FRFO): no saving throw, the group's armour class is 1 lower for our blows ----
ACDELTA:.byte 1,3
SPGMOD: lda spfam
        cmp #21
        bcc :+
        jmp SPMISC
:       lda spfam
        cmp #19
        bcc :+
        jmp SPANTI
:       lda spfam
        cmp #17
        bcc :+
        jmp SPHERO
:       lda spfam
        cmp #16
        bne :+
        jmp SPCONJ
:       cmp #14
        bcc :+
        jmp SPPARTY
:       ldx fh
        jsr HEROPTR
        jsr SPGROUP
        lda fgsel
        sta ftg
        lda spfam
        cmp #13
        bne :+
        jmp SPSUMMON
:       jsr SAVE                        ; (FRFO too: the C64's handler $6888 starts with the saving throw, L6961, like MAST's)
        bcc @none
        ldx ftg
        lda spfam
        cmp #11
        beq @frfo
        cmp #10
        bne @fear
        inc gpend,x
        jmp @done
@fear:  ldy spparam
        lda ACDELTA,y
        clc
        adc gacm,x
        sta gacm,x
        jmp @done
@frfo:  ldx ftg
        inc gdmg,x
@done:  jsr BSTART
        ldx #<S_DOTS
        ldy #>S_DOTS
        jsr APS
        jsr BSHOW
        clc
        rts
@none:  jsr BSTART
        ldx #<S_NOEFF
        ldy #>S_NOEFF
        jsr APS6
        jsr BSHOW
        clc
        rts

; ---- families 14 / 15: armour class for the rest of the fight (Z80 mod_stat_5D / mod_stat_21): 14 (PHBL +1, INVI +4, MIMI +3) the whole party's, 15 (SOSH +1, VANI +5, AIAR +1) the
; caster's own.  They stack; both are cleared when the next fight starts; a foe's roll must reach the AC, so a bonus makes the hero harder to hit. ----
AMT5D:  .byte 1,4,3
AMT21:  .byte 1,5,1
SPPARTY:ldy spparam
        lda spfam
        cmp #14
        bne @self
        lda AMT5D,y
        clc
        adc spac
        bcc :+
        lda #$FF
:       sta spac
        jmp @done
@self:  lda AMT21,y
        ldx fh
        clc
        adc hac,x
        bcc :+
        lda #$FF
:       sta hac,x
@done:  jsr BSTART
        ldx #<S_DOTS
        ldy #>S_DOTS
        jsr APS
        jsr BSHOW
        clc
        rts

; ---- families 21..24 (C64 EA4 $6672 / $70AB / $6527): 21 STTO, DEST - an effect of type 6 / 7 removes one member of the chosen group outright unless it resists the saving throw completely
; (a partial save does not help: the type test `cp 6 : jr nc,.remove_member` comes before any damage is looked at); 22 POST MIWP WIST ANDE - types 1..5 do nothing to a foe (they are what
; monsters cast at the heroes); 23 ANMA - the defence bonus +2 (at most 6), used by the saving throw; 24 SPTO - `parameter` d4 to one foe, once ----
S_DOPP: .byte "Doppleganger   "             ; (C64 EA4 $921C, its spelling; padded with spaces like a hero's name)
SPMISC: lda spfam
        cmp #25
        bne @n25
        lda spparam                     ; family 25: DISB (1) / DIIL ($FF), C64 EA4 $61BC: the anti-illusion flag ($8A; foespell.s FOEDISB dispels the illusion groups after the round); DIIL also unmasks impostors
        sta fdisb
        bmi :+
        jmp @dots
:       ldx #1
@imp:   stx hb
        jsr HEROPTR
        ldy #0
        lda (pH),y
        beq @inx
        ldy #CH_NEG
        lda (pH),y
        beq @inx
        ldy #14
@cp:    lda S_DOPP,y
        sta (pH),y
        dey
        bpl @cp
@inx:   ldx hb
        inx
        cpx #7
        bcc @imp
        jmp @dots
@n25:   cmp #23
        bne :+
        lda defbon
        clc
        adc #2
        cmp #6
        bcc @s
        lda #6
@s:     sta defbon
        jmp @dots
:       cmp #24
        bne :+
        ldx fh
        jsr HEROPTR
        jsr SPGROUP
        lda fgsel
        sta ftg
        lda #1
        sta spdone
        jmp SPDMG1R
:       ldx fh
        jsr HEROPTR
        jsr SPGROUP
        lda fgsel
        sta ftg
        lda spfam
        cmp #21
        bne @dots
        lda #0
        sta fpv
        jsr SPAT                        ; "<caster> casts a spell at a <foe>"
        ldx fh
        jsr HEROPTR
        jsr SAVE
        bcs @kill
        cmp #0
        beq @none                       ; resisted
@kill:  jsr GROUPHP                     ; one member gone: " and stones it!" / " and critically hits it!" (the parameter is the C64's effect, 6 / 7)
        lda #0
        tay
        sta (pQ),y
        jsr KILLONE
        lda spparam
        sta fc8
        sec
        jsr OUTTAIL
        jsr BSHOW
        jsr COMPACT
        clc
        rts
@none:  lda #CT_NOEFF                   ; (the line is SPAT's)
        bne @say
@dots:  jsr SPCONT
        lda #CT_DOTS
@say:   jsr APC
        jsr BSHOW
        clc
        rts

; ---- families 19 / 20 (C64 EA4 $6492): HOWA, DEBA (one foe) and REDE, DMST (every member of the group) work only on listed monsters: the 11 of list A for the spells before number $45
; (HOWA, REDE), the 4 of list B for the others (DEBA, DMST); the damage is `parameter` d4 (once, not per level), and the saving throw is as for any damage spell ----
ANTIA:  .byte $0A,$14,$1E,$33,$3C,$41,$58,$5E,$6B,$6E,$7C
ANTIB:  .byte $4E,$5F,$6F,$7E
; a = a monster id: carry clear if the spell loaded (spi) works on it (list A before spell $45, list B from it)
ANTIOK: sta tmp3
        lda spi
        cmp #$45
        bcs @b
        ldx #10
@a:     lda ANTIA,x
        cmp tmp3
        beq @ok
        dex
        bpl @a
        sec
        rts
@b:     ldx #3
@c:     lda ANTIB,x
        cmp tmp3
        beq @ok
        dex
        bpl @c
        sec
        rts
@ok:    clc
        rts
SPANTI: ldx fh
        jsr HEROPTR
        jsr SPGROUP
        lda fgsel
        sta ftg
        ldx ftg
        lda GMON,x
        jsr ANTIOK
        bcc @ok
        ldx #<S_FIZZ                    ; not on the list: "but it fizzled!" (EA4 L6498: $92EB)
        ldy #>S_FIZZ
        jsr SAYLINE6
        clc
        rts
@ok:    lda spfam
        cmp #20
        beq @grp
        lda #1                          ; one blow of `parameter` d4: one "level"
        sta spdone
        jmp SPDMG1R
@grp:   jmp SPDMGGR

; ---- families 17 / 18 (C64 EA4 $6EBE / $6F0D): a chosen hero's attack bonus (BASK +4, WROV +10, OGST +7: added to his to-hit roll and to his damage) or extra damage dice (VOPL +1, MAGA +2:
; d8 per die on each attack), both for the rest of the fight (the arrays are cleared when the next fight starts).  No saving throw.  (A monster casting them is not ported.) ----
ATKBON: .byte 4,10,7
SPHERO: lda sppre                       ; (a queued cast: hb was chosen at command time)
        bne @pre
        jsr CLRP
        ldx #<S_WHO
        ldy #>S_WHO
        jsr PRINTZ6
        jsr ENTERHERO
        bcc @pre
        clc
        rts
@pre:   ldx hb
        ldy spparam
        lda spfam
        cmp #17
        bne @dice
        lda ATKBON,y
        clc
        adc hatk,x
        bcc :+
        lda #$FF
:       sta hatk,x
        jmp @done
@dice:  tya
        clc
        adc hdice,x
        sta hdice,x
@done:  jsr BSTART
        ldx #<S_DOTS
        ldy #>S_DOTS
        jsr APS
        jsr BSHOW
        clc
        rts

; ---- family 16: the summon-monster spells (Z80 spell_summon_monster, C64 EA4 $6C55).  The spell parameter: bit 6 = one extra at random, low 6 bits = the base count, bit 7 = an illusion
; (the wizards' spells).  count -> SUMMON_CREAT[count]: under 5 a canned ally (0 Dummy, 2 Joe the Sword, 4 Thor), else a monster id.  The ally is replaced.  (A monster casting it is not ported.) ----
SPCONJ: lda spparam
        and #$40
        beq @fixed
        lda spparam
        and #$3F
        sta tmp3
        jsr RND
        and #1
        clc
        adc tmp3
        bne @cnt
@fixed: lda spparam
        and #$3F
@cnt:   tax
        jsr PAGE6
        lda SUMMON_CREAT,x
        tax
        jsr PAGE4
        txa
        cmp #5
        bcc @canned
        jsr ALLYMAKE
        jmp @fl
@canned:lsr
        jsr ALLYCANNED
@fl:    ldx #0
        jsr HEROPTR
        lda spparam
        bpl @ann
        lda #1                          ; an illusion
        ldy #CH_ILLUS
        sta (pH),y
        ldy #CH_CLASS
        lda #$0B
        sta (pH),y
@ann:   jsr BSTART
        jsr APHERO
        ldx #<S_JOINS
        ldy #>S_JOINS
        jsr APS6
        jsr BSHOW
        clc
        rts

; ---- family 13: SPBI (summon_creature, Z80): not a conjuring but a recruiting - at full effect of the saving throw one creature of the chosen foe group leaves it and becomes the ally (replacing
; the old one), with the hit points of the group's first member (1 if none).  Not from an illusion group (gill, foespell.s). ----
.pushseg
.segment "BSSF"                         ; (after the fight overlay: the fight overlay's variables, cleared when it comes in - ovl.s OVLIN)
sumhp:  .res 1
.popseg
SPSUMMON:
        ldx ftg                         ; not from an illusion (C64 EA4 L60FA)
        lda gill,x
        bne @none
        jsr SAVE
        bcc @none
        ldx ftg
        lda GCNT,x
        beq @none
        jsr GROUPHP
        ldy #0
        lda (pQ),y
        bne :+
        lda #1
:       sta sumhp
        ldx ftg
        lda GMON,x
        jsr ALLYMAKE
        ldx #0
        jsr HEROPTR
        lda sumhp
        ldy #CH_COND_LO
        sta (pH),y
        ldy #CH_HITS_LO
        sta (pH),y
        jsr GROUPHP                     ; the member leaves the group: the last one takes his place (as KILLONE, but no kill)
        ldx ftg
        lda GCNT,x
        sec
        sbc #1
        sta GCNT,x
        tay
        lda (pQ),y
        pha
        lda #0
        sta (pQ),y
        pla
        ldy #0
        sta (pQ),y
        jsr COMPACT
        jsr BSTART
        jsr APHERO                      ; (pH = the ally)
        ldx #<S_JOINS
        ldy #>S_JOINS
        jsr APS6
        jsr BSHOW
        clc
        rts
@none:  jsr BSTART
        ldx #<S_NOEFF
        ldy #>S_NOEFF
        jsr APS6
        jsr BSHOW
        clc
        rts

; ---- family 1: spparam d4 for every level of the caster, on one member of a foe group ----
SPDMG1: ldx fh
        jsr HEROPTR
        jsr SPGROUP                     ; fgsel = the group
        lda fgsel
        sta ftg
        ldy #CH_LVL
        lda (pH),y
        bne :+
        lda #1
:       sta spdone                      ; levels
SPDMG1R:jsr SPROLL
        ldx fh
        jsr HEROPTR
        lda #0
        sta fpv
        jsr SPAT                        ; "<caster> casts a spell at a <foe>" (EA4 $6598)
        ldx fh
        jsr HEROPTR
        jsr SAVE                        ; the foe's saving throw: full, half or nothing
        bcs @apply
        cmp #0
        bne @half
        lda #CT_NOEFF                   ; resisted: "... but it had no effect!"
        jsr APC
        jsr BSHOW
        clc
        rts
@half:  lsr fdh
        ror fdl
@apply: lda #1
        sta fspm
        jsr APPLYDMG
        clc
        rts

; fdl/fdh = spparam d4 for each of spdone "levels"
SPROLL: lda #0
        sta fdl
        sta fdh
@lv:    lda spparam
        sta cnt
@d:     jsr D4
        clc
        adc fdl
        sta fdl
        bcc :+
        inc fdh
:       dec cnt
        bne @d
        dec spdone
        bne @lv
        rts

; ---- family 2: spparam d4 for every member of the chosen group ----
SPDMGG: ldx fh
        jsr HEROPTR
        jsr SPGROUP
        lda fgsel
        sta ftg
SPDMGGR:jsr SPGHEAD                     ; "<caster> casts a spell at some <foes>..." (EA4 L66D5), the verb, him / it
        jsr GROUPHP                     ; pQ -> the group's hit points
        ldx ftg
        lda GCNT,x
        sta spdone                      ; members
        lda #0
        sta fres
        sta fa                          ; slain
        sta fcnt                        ; members visited
@m:     lda spparam
        sta cnt
        lda #0
        sta fdl
@d:     jsr D4
        clc
        adc fdl
        sta fdl
        dec cnt
        bne @d
        jsr SAVE                        ; each member saves on its own: half the damage, or none
        php
        pha
        jsr BSTART                      ; a line for each (EA4 L6770): "One repelled the spell!" / "One is fried for <d> point(s) of damage" ...
        lda #CT_ONE
        jsr APC
        pla
        plp
        bcs @sv
        cmp #0
        bne @hf
        inc fres
        lda #CT_REPEL
        jsr APC
        jmp @say
@hf:    lsr fdl
@sv:    lda fsvi
        clc
        adc #CT_GV0
        jsr APC
        lda #0
        sta fdh
        sta fc8
        jsr APN16
        jsr APPTS
        ldy fcnt
        lda (pQ),y
        cmp fdl
        bcc @dead
        beq @dead
        sec
        sbc fdl
        sta (pQ),y
        clc
        bcc @end
@dead:  lda #0
        sta (pQ),y
        inc fa
        sec                             ; ", killing it!"
@end:   jsr OUTTAIL
@say:   jsr BSHOW
        jsr PACE
        jsr GROUPHP                     ; (pQ again: the roster's redraw used it)
@nx:    inc fcnt
        lda fcnt
        cmp spdone
        beq :+
        jmp @m
:       ; squeeze the dead members (hit points 0) out of the list: y reads, x writes
        ldy #0
        ldx #0
@sq:    lda (pQ),y
        beq @sk
        sta tmp3
        sty cnt
        txa
        tay
        lda tmp3
        sta (pQ),y
        ldy cnt
        inx
@sk:    iny
        cpy spdone
        bne @sq
        txa                             ; clear the vacated tail
        tay
        lda #0
@z:     cpy spdone
        bcs @zd
        sta (pQ),y
        iny
        bne @z
@zd:    ldx ftg                         ; counts: members left; the kill tally
        lda GCNT,x
        sec
        sbc fa
        sta GCNT,x
        lda fa
        beq @rep
        clc
        adc fkill,x
        sta fkill,x
        lda GMON,x
        sta fkid,x
@rep:   jsr COMPACT
        clc
        rts

; which foe group: asked only when there are several (the same prompt as (A)ttack); fgsel = the index
SPGROUP:lda sppre                       ; (a queued cast: fgsel was set from the target chosen at command time)
        bne @r
        lda #0
        sta fgsel
        jsr NGROUPS
        cmp #2
        bcc @r
        jsr GROUPASK
@r:     rts

.segment "CODE2"
; ---- family 3 / 4: heal and cure.  Dice = parameter & $7F d4 ($0F = a full heal); the type's top three bits are the cure ladder ($80 poison /
; paralysis / nuts, $C0 + possession, $E0 + the dead come back with 1 hit point).  Dead / stoned heroes only receive the cure that raises them. ----
SPHEAL: lda spfam
        cmp #4
        beq @party
        lda sppre                       ; (a queued combat cast: hb was chosen at command time)
        bne @pre
        jsr CLRP
        ldx #<S_WHO
        ldy #>S_WHO
        jsr PRINTZ6
        jsr ENTERHERO                   ; hb = the target (carry set: not a hero)
        bcs @no
@pre:   lda hb
        sta fh2
        jsr HEALONE
        clc
        rts
@no:    clc
        rts
@party: ldx #1
@h:     stx fh2
        txa
        pha
        jsr HEALONE
        pla
        tax
        inx
        cpx #7
        bne @h
        clc
        rts
.pushseg
.segment "BSSD"                         ; (variables in free RAM, page 9: cleared by INIT)
fh2: .res 1 
.popseg
.pushseg
.segment "BSSD"                         ; (variables in free RAM, page 9: cleared by INIT)
hstat: .res 1 
.popseg
; heal / cure the hero in slot fh2
HEALONE:ldx fh2
        jsr HEROPTR
        jmp @top
@r0:    rts
@top:   ldy #0
        lda (pH),y
        beq @r0                         ; empty slot
        ldy #CH_STATUS
        lda (pH),y
        sta hstat                       ; the status
        cmp #3
        bne :+
        jmp @raise
:       cmp #4
        beq @r0
        lda spparam                     ; heal
        and #$7F
        beq @cure
        cmp #$0F
        beq @full
        sta cnt
        lda #0
        sta fdl
@d:     jsr D4
        clc
        adc fdl
        sta fdl
        dec cnt
        bne @d
        ldy #CH_COND_LO                 ; current + heal (16 bit), capped at the maximum
        lda (pH),y
        clc
        adc fdl
        sta fa
        ldy #CH_COND_HI
        lda (pH),y
        adc #0
        sta fcnt
        ldy #CH_HITS_HI
        lda fcnt
        cmp (pH),y
        bcc @store
        bne @full
        iny
        lda fa
        cmp (pH),y
        bcc @store
@full:  ldy #CH_HITS_LO
        lda (pH),y
        sta fa
        ldy #CH_HITS_HI
        lda (pH),y
        sta fcnt
@store: ldy #CH_COND_LO
        lda fa
        sta (pH),y
        ldy #CH_COND_HI
        lda fcnt
        sta (pH),y
        ldx #<S_HEALED
        ldy #>S_HEALED
        jsr SAYHERO6
@cure:  lda sptype
        and #$E0
        beq @r
        sta fa                          ; the cure level
        lda hstat                       ; ailments: poisoned (1), paralysed (5), nuts (7)
        cmp #1
        beq @ok
        cmp #5
        beq @ok
        cmp #7
        beq @ok
        cmp #6                          ; possessed: from $C0 up
        bne @r
        lda fa
        cmp #$C0
        bcc @r
@ok:    ldy #CH_STATUS
        lda #0
        sta (pH),y
        lda hstat
        cmp #6
        bne :+
        lda #0
        ldy #CH_NEG+1                   ; possession lifted: no longer hostile (EA4 $6C43), 1 hit point ($6C38)
        sta (pH),y
        ldy #CH_COND_HI
        sta (pH),y
        iny
        lda #1
        sta (pH),y
:       ldx #<S_CURED
        ldy #>S_CURED
        jsr SAYHERO
@r:     rts
@raise: lda sptype
        and #$E0
        cmp #$E0
        bne @r
        ldy #CH_COND_LO
        lda #1
        sta (pH),y
        ldy #CH_COND_HI
        lda #0
        sta (pH),y
        ldy #CH_STATUS
        sta (pH),y
        ldx #<S_RAISED
        ldy #>S_RAISED
        jmp SAYHERO6

; ---- casting outside a fight (the street / the dungeon key C): choose the caster, cast ----
FIELDCAST:
        jsr CLRP
        ldx #<S_WHOC
        ldy #>S_WHOC
        jsr PRINTZ
        jsr ENTERHERO
        bcs @r
        lda hb
        sta fh
        lda #0
        sta incombat
        jsr SPCAST
        bcs @r
        jsr ANYKEY
@r:     jmp ROSTER
S_WHOC: .byte "Who will cast a spell? (1-6)",0

; ---- (U)se an item (use_item): fh = the hero.  The item's effect byte (B4_EFFECT): 0 = nothing, bit 7 = usable in the field, effect & $7F < $10 = no spell;
; ITEM_SPELL_CODES gives the spell; effect & $7F >= $30 = the item is used up, otherwise 1 chance in 64 that it breaks.  Carry clear = used ----
.pushseg
.segment "BSSD"                         ; (variables in free RAM, page 9: cleared by INIT)
uef: .res 1 
.popseg
.pushseg
.segment "BSSD"                         ; (variables in free RAM, page 9: cleared by INIT)
ucode: .res 1 
.popseg
USEITEM:ldx fh
        jsr HEROPTR
        jsr CLRP
        lda #0
        sta spdone
@l:     ldx fh
        jsr HEROPTR
        lda spdone
        asl
        clc
        adc #CH_INV
        tay
        iny
        lda (pH),y
        beq @nx
        pha
        lda spdone
        clc
        adc #'1'
        jsr OSWRCH
        lda #'.'
        jsr OSWRCH
        pla
        sec
        sbc #1
        ldx #<B4_T_ITEM
        ldy #>B4_T_ITEM
        jsr GETSTR
        jsr PSTR
        jsr NEWLINE
@nx:    inc spdone
        lda spdone
        cmp #8
        bne @l
        ldx #<S_USEQ
        ldy #>S_USEQ
        jsr PS6                          ; (PS: 13 = a new line; PRINTZ would only return the carriage)
        jsr GETKEY
        sec
        sbc #'1'
        bcc @cancel
        cmp #8
        bcs @cancel
        sta spdone                      ; the slot
        ldx fh
        jsr HEROPTR
        lda spdone
        asl
        clc
        adc #CH_INV
        tay
        iny
        lda (pH),y
        beq @cancel
        tax
        lda B4_EFFECT,x
        sta uef
        beq @cant
        and #$7F
        cmp #$10
        bcc @cant
        lda uef
        bmi @ok
        lda incombat
        bne @ok
        ldx #<S_COMBAT
        ldy #>S_COMBAT
        jsr SAYLINE6
        jmp @bad
@cant:  ldx #<S_CANT
        ldy #>S_CANT
        jsr SAYLINE
@bad:   jsr ANYKEY
@cancel:sec
        rts
@ok:    lda incombat                    ; in a fight the item is only chosen here (spdone = its slot): it is used on the hero's turn (fight.s HUSE)
        beq @go
        clc
        rts
@go:    lda uef                         ; used up, or maybe broken
        and #$7F
        cmp #$30
        bcs @del
        jsr RND
        and #63
        bne @use
@del:   lda spdone
        asl
        clc
        adc #CH_INV
        tay
        lda #0
        sta (pH),y
        iny
        sta (pH),y
@use:   lda uef
        and #$7F
        tax
        jsr PAGE6
        lda SP_ISC,x
        sta ucode
        jsr PAGE4
        lda ucode
        cmp #SP_N
        bcc @spell
        cmp #90                         ; the torch (90) and the lamp (91)
        beq @t
        cmp #91
        bne @nyet
@t:     sec
        sbc #90
        clc
        adc #6
        sta spparam
        lda #5
        sta spfam
        ldx #<S_MKLIGHT
        ldy #>S_MKLIGHT
        jmp @say
@spell: tax
        jsr PAGE6
        jsr SPLOADX
        jsr PAGE4
        lda spfam
        beq @nyet
        ldx #<S_CASTS
        ldy #>S_CASTS
@say:   jsr CLRP
        jsr SAYHERO
        jmp SPRUN
@nyet:  ldx #<S_NYET
        ldy #>S_NYET
        jsr SAYLINE
        jmp @bad

FIELDUSE:
        jsr CLRP
        ldx #<S_WHOU
        ldy #>S_WHOU
        jsr PRINTZ6
        jsr ENTERHERO
        bcs @r
        lda hb
        sta fh
        lda #0
        sta incombat
        jsr USEITEM
        bcs @r
        jsr ANYKEY
@r:     jmp ROSTER

.pushseg
.segment "STRK"                         ; (ANDY &8900: printed through COPY6 - moved here 2026-11-21 for room)
S_COMBAT:.byte "That's for combat only.",0
S_USEQ:  .byte "Use item (1-8)",13,0
S_WHOU:  .byte "Who will use an item? (1-6)",0
S_SPELLQ:.byte "Spell to cast:",13,0
S_KNOW:  .byte "Thou knowest not that spell!",0
S_NOTC:  .byte "Not a combat spell!",0
S_NOTF:  .byte "Not a field spell!",0
S_NOSP:  .byte "Not enough spell points!",0
S_HEALED:.byte " is healed.",0
S_RAISED:.byte " rises!",0
S_WHO:   .byte "Cast on which hero? (1-6)",0
S_YF:   .byte "You face ",0
S_INSB: .byte "and are in Skara Brae.",0
S_NOR:  .byte " north",13,0
S_EAST: .byte " east of the entry stairs.",0
S_TELE: .byte "Teleport",13,"[Use I, J and SPACE to select]",13,0
S_ABRT: .byte "Abort? (Y-N)",0
.popseg