; What the foes do with their turn besides hitting: each member of a group rolls one of the monster's four AI bytes (MONST_MAGIC; the C64 reads them at table + 4 * id + 2, see ally.s):
; 0 = it attacks, $FF = it does nothing, otherwise a spell: a value under $4F indexes AI_SPELL_CODES, a value of $4F and more is a spell number plus 11 (capped at $51 in the C64's
; dispatcher; here at the last spell).  The spells are the player's (SP_FAM / SP_PARAM in bank 6), cast at the party.  Resident (it only runs in a fight, when the overlay is in).
; Done: damage (families 1, 24: `parameter` d4 to one hero), breath (2: every hero), the monster's own attack bonus (17), the party loses its blows this round (10: MAST, HYIM),
; stoning / killing (21: STTO, DEST), poison (POST) and "nuts" (MIWP).  The saving throw is the hero's side of `check_flee_result`: the hero's defence rating (`HRATE`) against the
; monster's (id / 8 + rnd(0..7)): hero < monster = the spell takes full effect, hero < monster + 4 = half, else it is repelled.
; Added 2026-11-18 from the C64 handlers (EA4; the caster flag $D0 bit 7 = a monster): FRFO ($6888: the party's armour class - 1, `pfrfo` = $3F), FEAR / CURS ($6DD1:
; the party's blows harder to land and weaker, `pcurse` = $DF), PHBL / INVI / MIMI ($68D5: the caster's own group harder to hit, `gbon`), WIST ($6672 -> $56FB: the hero's
; four parameters swapped for the drained template, status 2), the summons ($6C55 -> $6D13: a new foe group, an ILLUSION for the wizards' spells, `gill`) and the party
; seeing through illusions after each round (L6ABC, FOEDISB).  The group spells (MAST HYIM FRFO FEAR CURS) take the party's saving throw L6961 (FPSAVE).  The monsters' AI
; bytes reach no healing, ANMA or DISB, so those have no foe side.
.segment "CODE"
AISPELL:.byte 0,1,4,6,8,$0B,$0C,$0E,$10,$11,$12,$0B,$17,$19,$38,$1D,$1E,$21,$23,$24,$25,$11,$28,$29,$2A,$31,$34,$35,$36,$37,$38,$39,$3D,$41,$42,$44,$46,$48,$4E
.pushseg
.segment "BSSA"                         ; (variables in free RAM, cleared by INIT: mid.s CLRBSS)
fmel: .res 1 ; members of this group that attacked (melee)
fally: .res 1 ; 1 = the hostile ally is casting through FOESPELL (impostor.s ALLYHOST2)
.popseg
.pushseg
.segment "BSSA"                         ; (variables in free RAM, cleared by INIT: mid.s CLRBSS)
fsp: .res 1 ; the spell number
.popseg
.pushseg
.segment "BSSA"                         ; (variables in free RAM, cleared by INIT: mid.s CLRBSS)
fsf: .res 1 ; its family
.popseg
.pushseg
.segment "BSSA"                         ; (variables in free RAM, cleared by INIT: mid.s CLRBSS)
fspar: .res 1 ; its parameter
.popseg
.pushseg
.segment "BSSA"                         ; (variables in free RAM, cleared by INIT: mid.s CLRBSS)
fsav: .res 1 ; the saving throw's outcome of the last hero: 0 resisted, 1 half, 2 full
.popseg
.pushseg
.segment "BSSA"                         ; (variables in free RAM, cleared by INIT: mid.s CLRBSS)
fmr: .res 1 ; the monster's rating
.popseg
.pushseg
.segment "BSSA"                         ; (variables in free RAM, cleared by INIT: mid.s CLRBSS)
gatk: .res 4 ; per foe group: its attack bonus (to hit and damage) from its own BASK / WROV / OGST
.popseg
.pushseg
.segment "BSSA"                         ; (variables in free RAM, cleared by INIT: mid.s CLRBSS)
ploss: .res 1 ; 1 = the party loses its blows this round (MAST, HYIM)
.popseg
.pushseg
.segment "BSSA"                         ; (variables in free RAM, cleared by INIT: mid.s CLRBSS)
pfrfo: .res 1 ; a foe's FRFO: the party's armour class lower by this, for the fight (the C64's $3F)
.popseg
.pushseg
.segment "BSSA"                         ; (variables in free RAM, cleared by INIT: mid.s CLRBSS)
pcurse: .res 1 ; a foe's FEAR / CURS: the party's to-hit number higher and its damage lower by this, for the fight ($DF)
.popseg
.pushseg
.segment "BSSA"                         ; (variables in free RAM, cleared by INIT: mid.s CLRBSS)
gbon: .res 4 ; per foe group: its own PHBL / INVI / MIMI - its armour class higher (L832C, see FOESPELL FPHBL)
.popseg
.pushseg
.segment "BSSA"                         ; (variables in free RAM, cleared by INIT: mid.s CLRBSS)
gill: .res 4 ; per foe group: 1 = an illusion (L8338)
.popseg
.pushseg
.segment "BSSA"                         ; (variables in free RAM, cleared by INIT: mid.s CLRBSS)
fdisb: .res 1 ; the party's DISB (1) / DIIL ($FF) this fight ($8A): illusions are dispelled after the round; DISB's lasts that round
.popseg
.pushseg
.segment "BSSA"                         ; (variables in free RAM, cleared by INIT: mid.s CLRBSS)
fsx: .res 1 
.popseg
.pushseg
.segment "BSSA"                         ; (variables in free RAM, cleared by INIT: mid.s CLRBSS)
fsid: .res 1 
.popseg
.pushseg
.segment "BSSA"                         ; (variables in free RAM, cleared by INIT: mid.s CLRBSS)
fsb: .res 1 
.popseg
.pushseg
.segment "BSSA"                         ; (variables in free RAM, cleared by INIT: mid.s CLRBSS)
fsm: .res 1 
.popseg
C970A:  .byte 2,1,1,5,1,1,4,3,1,3,4,10  ; the C64's amount tables L970A..L9715 by parameter: FRFO at +1, PHBL INVI MIMI at +5, FEAR CURS at +8

; a = the monster's AI byte for this member of group ftg (0..$FF): rolled from its four
FOEAI:  ldx ftg
        ldy GMON,x
        tya
        asl
        asl
        sta pS
        lda #0
        rol
        sta pS+1
        jsr RND
        and #3
        clc
        adc pS
        sta pS
        bcc :+
        inc pS+1
:       lda pS
        clc
        adc #<(MMAGIC+2)
        sta pS
        lda pS+1
        adc #>(MMAGIC+2)
        sta pS+1
        jsr PAGE6
        ldy #0
        lda (pS),y
        tax
        jsr PAGE4
        txa
        cmp #$FE                        ; a Doppelganger / Mimic: it joins the party (impostor.s; a = 0 = it attacks after all, $FF = it is gone)
        bne :+
        jmp FJOIN
:       txa                             ; (the caller tests z: 0 = it attacks)
        rts

; the spell of AI byte a, cast by a member of group ftg
FOESPELL:
        cmp #$4F
        bcc @idx
        sec                             ; $4F..$59: a breath weapon ('O'..'Y': announce_spell goes to breath_message): the whole party, BREATHD[code - $4F] d4 each
        sbc #$4F
        cmp #11
        bcc :+
        rts
:       tax
        lda BREATHD,x
        sta fspar
        lda BRV,x                       ; (its verb: EA4 L9606[code] >> 5)
        sta fsvi
        lda #2
        sta fsf
        lda #1
        sta fbr
        jsr FNAMEL
        lda #0
        sta fbr
        jmp @breath
@idx:   cmp #40
        bcc :+
        lda #0
:       tax
        lda AISPELL,x
        sta fsp
        tax
        jsr PAGE6
        lda SP_FAM,x
        sta fsf
        lda SP_PARAM,x
        sta fspar
        lda SP_TYPE,x
        jsr PAGE4
        jsr SVIA
        lda fsf                         ; the families a foe can use (every spell a monster's AI byte reaches is one of these)
        cmp #22
        bne :+
        lda fspar                       ; POST (1), MIWP (3), WIST (4): a status
        cmp #1
        beq @ok
        cmp #3
        beq @ok
        cmp #4
        beq @ok
        jmp FNAMEL
:       cmp #25
        bcs @no
        tax
        lda FOEFAM,x
        bne @ok
@no:    jmp FNAMEL                      ; (anything else: announced, as the original announces every spell)
@ok:    jsr FNAMEL                      ; "<n> <name> cast(s) a spell."
        lda fsf
        cmp #17
        bne :+
        jmp @buff
:       cmp #11
        bne :+
        jmp FFRFO
:       cmp #12
        bne :+
        jmp FCURS
:       cmp #14
        bne :+
        jmp FPHBL
:       cmp #16
        bne :+
        jmp FCONJ
:
        cmp #10
        bne :+
        jmp @lose
:
        cmp #2
        bne :+
        jmp @breath
:
        cmp #21
        bne :+
        jmp FKILL
:
        cmp #22
        bne :+
        jmp FSTAT
:
        ; 1, 24: one hero, parameter d4 once
        jsr FPICK
        bcs @r
        jsr FATHERO                     ; "... casts a spell at <hero>" (EA4 $6598)
        jsr FDICE                       ; fdl/fdh = parameter d4
        jsr FSAVE
        lda fsav
        bne :+
        lda #CT_NOEFF                   ; "... but it had no effect!"
        jsr APC
        jmp BSHOW
:       cmp #1
        bne :+
        lsr fdh
        ror fdl
:       jmp FHURT
@r:     rts
@buff:  ldy fspar                       ; BASK / WROV / OGST: the caster's own side - its group's blows (gatk); a hostile ally: its own (hatk, slot 0).
        lda ATKB,y                      ; (C64 EA4 $6EC3: an ally is a party-side caster, the bonus goes to L82FA[$44] = the party member it aims at - an
        ldx fally                       ; ORIGINAL BUG: the hostile ally strengthens its victim; FRFO / FEAR / CURS land in group arrays indexed by a hero's slot)
        bne @ab
        ldx ftg
        clc
        adc gatk,x
        sta gatk,x
        rts
@ab:    clc
        adc hatk
        sta hatk
        rts
@lose:  jsr FPSAVE                      ; (the party's saving throw, L6961)
        bcs :+
        jmp FNOEFF
:       lda #1
        sta ploss
        ldx #<S_PMISS
        ldy #>S_PMISS
        jmp FSAY6
@breath:jsr FPARTY                      ; "... at the party..." (EA4 L66B3)
        ldx #1
@bh:    stx hb
        jsr CANHIT
        bcs @bn
        jsr FDICE
        jsr FSAVE
        lda fsav
        beq @br
        cmp #1
        bne :+
        lsr fdh
        ror fdl
:       jsr FGLINE                      ; "<hero> is fried for <d> point(s) of damage." (EA4 L6770)
        jmp @bn
@br:    jsr FREPEL
        jsr PACE
@bn:    ldx hb
        inx
        cpx #7
        bne @bh
        rts
FKILL:  jsr FPICK
        bcc :+
        rts
:        jsr FSAVE
        lda fsav
        bne FKILLX
        jmp FREPEL
FKILLX = *                              ; (also SPMEMBER: a party caster's STTO / DEST at a member)
        ldx hb
        jsr HEROPTR
        ldy #CH_COND_HI
        lda #0
        sta (pH),y
        iny
        sta (pH),y
        lda fspar                       ; 6 = turned to stone (status 4), 7 = dead (3)
        cmp #6
        bne :+
        lda #4
        .byte $2C
:       lda #3
        ldy #CH_STATUS
        sta (pH),y
        ldx #<S_KILLED
        ldy #>S_KILLED
        jmp FSAYHERO6
FSTAT:  jsr FPICK
        bcc :+
        rts
:        jsr FSAVE
        lda fsav
        bne FSTATX                      ; a partial save does not stop it (EA4 $65A2: it only halves the damage, and these do none)
        jmp FREPEL
FSTATX = *                              ; (also SPMEMBER: a party caster's POST / MIWP / WIST / ANDE at a member)
        ldx hb
        jsr HEROPTR
        lda fspar
        cmp #4
        bne :+
        jmp FWITHER
:       cmp #5                          ; ANDE (EA4 L572D): 100 hit points, possessed (status 6) - the dead too
        bne :+
        ldy #CH_COND_HI
        lda #0
        sta (pH),y
        iny
        lda #100
        sta (pH),y
        ldy #CH_STATUS
        lda #6
        sta (pH),y
        ldx #<S_POSS
        ldy #>S_POSS
        jmp FSAYHERO6
:       ldy #CH_STATUS
        lda (pH),y
        beq :+
        rts                             ; (an afflicted hero takes no new ailment)
:
        lda fspar
        cmp #1
        bne :+
        lda #1
        sta (pH),y
        ldx #<S_POIS
        ldy #>S_POIS
        jmp FSAYHERO6
:       lda #7
        sta (pH),y
        ldx #<S_NUTS
        ldy #>S_NUTS
        jmp FSAYHERO6

ATKB:   .byte 4,10,7
; which spell families a monster's spell can have an effect in (0..24; 22 is sorted out by its parameter)
FOEFAM: .byte 0,1,1,0,0,0,0,0,0,0, 1,1,1,0,1,0,1,1,0,0, 0,1,0,0,1
.pushseg
.segment "STRK"                         ; (bank 6: printed through COPY6)
S_PMISS:.byte "and the party misses an attack!",0
.popseg
.pushseg
.segment "STRK"                         ; (bank 6: printed through COPY6)
S_KILLED:.byte " is struck down!",0
.popseg
.pushseg
.segment "STRK"                         ; (bank 6: printed through COPY6)
S_POIS: .byte " is poisoned!",0
.popseg
.pushseg
.segment "STRK"                         ; (bank 6: printed through COPY6)
S_NUTS: .byte " goes nuts!",0
S_POSS: .byte " is possessed!",0
.popseg
.pushseg
.segment "STRK"                         ; (bank 6: printed through COPY6)
S_REP:  .byte " repelled the spell!",0
.popseg
.pushseg
.segment "STRK"                         ; (bank 6: printed through COPY6)
S_BREATH:.byte " breathes ",0
.popseg
BREATHD:.byte 24,32,40,48,34,44,64,72,16,18,20     ; dice per breath code $4F..$59 (C64 EA4 L966F[code]: $18 $20 $28 $30 $22 $2C $40 $48 $10 $12 $14)
.pushseg
.segment "BSSA"                         ; (variables in free RAM, cleared by INIT: mid.s CLRBSS)
fbr: .res 1 
.popseg

; fdl/fdh = parameter d4
FDICE:  lda #0
        sta fdl
        sta fdh
        lda fspar
        beq @r
        sta fcnt2
@d:     jsr RND
        and #3
        sec
        adc fdl
        sta fdl
        bcc :+
        inc fdh
:       dec fcnt2
        bne @d
@r:     rts
.pushseg
.segment "BSSA"                         ; (variables in free RAM, cleared by INIT: mid.s CLRBSS)
fcnt2: .res 1 
.popseg

; the hero hb against this monster: fsav = 2 full, 1 half, 0 resisted
FSAVE:  lda fally                       ; (the hostile ally casting: its monster's rating)
        beq :+
        ldx #0
        jsr HEROPTR
        ldy #CH_MID
        lda (pH),y
        jmp FSAVEA
:       ldx ftg
        lda GMON,x
FSAVEA: pha                             ; (a = the "monster" id: a dungeon trap uses daypart * 16, C64 nm1d $BB83)
        ldx hb
        jsr HEROPTR
        txa
        bne @hr
        ldy #CH_MID                     ; the ally (EA4 L69D6 with slot 0): its monster id / 8 + the defence bonus + rnd(0..7) + 1
        lda (pH),y
        lsr
        lsr
        lsr
        sec
        adc defbon
        sta svl
        jsr RND
        and #7
        clc
        adc svl
        sta svl
        bcc @mon
@hr:    jsr HRATE                       ; svl = the hero's rating
@mon:   pla
        lsr
        lsr
        lsr
        sta fmr
        jsr RND
        and #7
        clc
        adc fmr
        sta fmr                         ; the monster's rating
FSCMP = *                               ; (svl = the target's rating, fmr = the caster's: SPMEMBER comes in here too)
        lda svl
        cmp fmr
        bcc @full                       ; hero < monster: full effect
        sec
        sbc #4
        bcs :+
        lda #0
:       cmp fmr
        bcs @none                       ; hero - 4 >= monster: repelled
        lda #1
        sta fsav
        rts
@none:  lda #0
        sta fsav
        rts
@full:  lda #2
        sta fsav
        rts

; "<hero> repelled the spell!"
FREPEL: ldx hb
        jsr HEROPTR
        jsr BSTART
        jsr APHERO
        ldx #<S_REP
        ldy #>S_REP
        jsr APS6
        jmp BSHOW
FSAYHERO:
        stx pS
        sty pS+1
        ldx hb
        jsr HEROPTR
        jsr BSTART
        jsr APHERO
        jsr APSTR
        jmp BSHOW
.pushseg
.segment "FOV"                          ; (the foes' spells' sentences: only in a fight)
BRV:    .byte 1,0,0,0,2,3,3,0,4,5,6     ; the breaths' verbs (EA4 L9606[$4F..$59] >> 5: froze, fries x3, shocks, drains x2, fries, burns, chokes, steams)
SVIA:   lsr                             ; a = the spell's type: fsvi = its verb
        lsr
        lsr
        lsr
        lsr
        sta fsvi
        rts
FATHERO:lda #0                          ; "at <hero hb>" after the open " casts a spell ", him / it
        sta cpend
        lda #CT_AT
        jsr APC
        ldx hb
        jsr HEROPTR
        jsr APHERO
        lda #8
        sta fgen
        lda hb
        bne :+
        ldy #CH_MID
        lda (pH),y
        jsr MGEN
:       rts
FPARTY: lda #0                          ; "at the party..." after the open " casts a spell " / " breathes " (the heroes' lines: "him")
        sta cpend
        lda #8
        sta fgen
        lda #CT_ATPARTY
        jsr APC
        jmp BSHOW
FHURT:  jsr HURTHERO                    ; the damage to hero hb, then the line's end: " and fries him for <d> point(s) of damage" + "." / ", killing him!"
        lda #1
        sta fspm
        jsr FKILLQ
        jmp DMGTAIL
FGLINE: ldx hb                          ; a line of its own: "<hero> is fried for <d> point(s) of damage" + "." / ", killing him!", then the pause
        jsr HEROPTR
        jsr BSTART
        jsr APHERO
        jsr HURTHERO
        lda #' '
        jsr APCH
        lda fsvi
        clc
        adc #CT_GV0
        jsr APC
        jsr APN16
        jsr APPTS
        jsr FKILLQ
        jsr OUTTAIL
        jsr BSHOW
        jmp PACE
FKILLQ: lda #0                          ; carry set = hero hb (pH) is dead now
        sta fc8
        ldy #CH_STATUS
        lda (pH),y
        cmp #3
        beq :+
        clc
:       rts
.popseg
FSAY:   stx pS
        sty pS+1
        jsr BSTART
        jsr APSTR
        jmp BSHOW
; "<name> casts a spell."
FNAMEL: jsr BSTART
        lda fally                       ; (the hostile ally casting: its own name)
        beq :+
        ldx #0
        jsr HEROPTR
        jsr APHERO
        jmp @v
:       lda #CT_CAP_A
        jsr APC
        ldx ftg
        lda GMON,x
        sta iid
        lda #0
        sta tmp4
        jsr APNAME
@v:     lda #CT_CASTS                   ; " casts a spell " / " breathes ": left open, the spell's report goes on (or BSTART ends it with ".")
        ldx fbr
        beq :+
        ldx #<S_BREATH
        ldy #>S_BREATH
        jsr APS6
        jmp :++
:       jsr APC
:       lda #1
        sta cpend
        rts

; ---- the rest of the monsters' spells (2026-11-18, C64 EA4 as the spec) ----
FFRFO:  jsr FPSAVE                      ; FRFO ($6888): the party's armour class - 1 for the fight
        bcs :+
        jmp FNOEFF
:       ldx fspar
        lda C970A+1,x
        clc
        adc pfrfo
        sta pfrfo
        jmp FDOTS
FCURS:  jsr FPSAVE                      ; FEAR / CURS ($6DD1): the party's blows - 1 / 3 to land and to damage, for the fight
        bcs :+
        jmp FNOEFF
:       ldx fspar
        lda C970A+8,x
        clc
        adc pcurse
        sta pcurse
        jmp FDOTS
; PHBL / INVI / MIMI ($68D5): the caster's own group harder to hit by 1 / 4 / 3, no saving throw.  ORIGINAL BUG FIXED: the C64 subtracts the amount from L832C
; (FRFO's "easier to hit" byte), which wraps below 0, and the hero's target number (AC - L832C, floored at 0, EA4 $58DA) then becomes 0 - the spell made
; the group trivially easy to hit.  Here it adds to the group's armour class, as the Z80's header says it means to.
FPHBL:  ldx fspar
        lda C970A+5,x
        ldx fally                       ; (a hostile ally: its own armour, hac slot 0 - what the party's blows at it read, HEROAC)
        bne @a
        ldx ftg
        clc
        adc gbon,x
        sta gbon,x
        jmp FDOTS
@a:     clc
        adc hac
        sta hac
FDOTS:  ldx #<S_DOTS
        ldy #>S_DOTS
        jmp FSAY
FNOEFF: ldx #<S_NOEFF
        ldy #>S_NOEFF
        jmp FSAY6

; the party's saving throw against a monster's group spell (EA4 L6961 with the caster a monster): hero 1, then hero 2 if there is one; carry set = it takes
; effect (a full effect on either)
FPSAVE: lda #1
        sta hb
        jsr FSAVE
        lda fsav
        cmp #2
        beq @y
        ldx #2
        jsr HEROPTR
        ldy #0
        lda (pH),y
        beq @n
        lda #2
        sta hb
        jsr FSAVE
        lda fsav
        cmp #2
        beq @y
@n:     clc
        rts
@y:     sec
        rts

; WIST ($56FB): the hero's four parameters (+$10..$13) go to the backup (+$60..$63) and the drained template takes their place; status 2 if he had none
; (the Temple's cure copies the backup back).  Not on the ally.  ORIGINAL BUG FIXED: the C64 only refuses a hero whose status is already 2, so a hero withered
; while he has another status (poisoned ...) and withered again lost his real parameters for good (the backup overwritten by the template); here a hero whose
; parameters already are the template is left alone.
.pushseg
.segment "STRK"                         ; (bank 6: printed through COPY6)
S_WITH: .byte " withers!",0
.popseg
FWITHER:jsr FWQ
        bcc @r
        ldx #<S_WITH
        ldy #>S_WITH
        jmp FSAYHERO6
@r:     rts
FWQ:    clc                             ; (silent: a foe's blow, fight.s FOEFX - carry set = withered)
        lda hb
        beq @r
        ldx #3
@c:     txa
        clc
        adc #CH_PARAMS
        tay
        lda (pH),y
        cmp B4_SWAPTPL,x
        bne @do
        dex
        bpl @c
        clc                             ; (already withered)
@r:     rts
@do:    ldx #3
@cp:    txa
        clc
        adc #CH_PARAMS
        tay
        lda (pH),y
        pha
        lda B4_SWAPTPL,x
        sta (pH),y
        tya
        clc
        adc #$50
        tay
        pla
        sta (pH),y
        dex
        bpl @cp
        ldy #CH_STATUS
        lda (pH),y
        bne :+
        lda #2
        sta (pH),y
:       sec
        rts

; the summon spells cast by a monster ($6C55 -> $6D13): parameter bit 6 = + rnd(0..1), low 6 bits -> SUMMON_CREAT; one creature in the first free group, an
; ILLUSION when bit 7 is set (the wizards' spells).  "and a <name> appears".  No free group: "...".  The new group first acts next round (gorig $FF).
; The free group is the first empty one whose kill tally is empty or of the same monster (the experience is counted per group slot here; on the C64 per monster).
.pushseg
.segment "STRK"                         ; (bank 6: printed through COPY6)
S_ANDA: .byte "and a ",0
.popseg
.pushseg
.segment "STRK"                         ; (bank 6: printed through COPY6)
S_APP:  .byte " appears",0
.popseg
FCONJ:  lda fspar
        and #$40
        beq @fx
        lda fspar
        and #$3F
        sta fsb
        jsr RND
        and #1
        clc
        adc fsb
        jmp @cx
@fx:    lda fspar
        and #$3F
@cx:    tax
        jsr PAGE6
        lda SUMMON_CREAT,x
        tax
        jsr PAGE4
        stx fsid
        txa
        beq @full
        ldx #0
@sl:    lda GCNT,x
        bne @sn
        lda fkill,x
        beq @got
        lda fkid,x
        cmp fsid
        beq @got
@sn:    inx
        cpx #4
        bne @sl
@full:  jmp FDOTS
@got:   stx fsx
        lda fsid
        sta GMON,x
        lda #1
        sta GCNT,x
        lda #$FF
        sta gorig,x
        lda #0
        sta gskip,x
        sta gpend,x
        sta gdmg,x
        sta gacm,x
        sta gatk,x
        sta gbon,x
        lda fspar                       ; bit 7: an illusion
        asl
        lda #0
        rol
        sta gill,x
        ldy fsid                        ; hit points (EA4 L6D96): MONST_HP_AC's high nibble + rnd & the range mask of the monster's band
        lda B4_MHPAC,y
        lsr
        lsr
        lsr
        lsr
        sta fsb
        lda B4_MENC,y
        lsr
        lsr
        lsr
        lsr
        tax
        lda B4_RNGMASK,x
        sta fsm
        lda ftg
        pha
        lda fsx
        sta ftg
        jsr GROUPHP
        pla
        sta ftg
        jsr RND
        and fsm
        clc
        adc fsb
        bcc :+
        lda #$FF
:       ldy #0
        sta (pQ),y
        jsr BSTART
        ldx #<S_ANDA
        ldy #>S_ANDA
        jsr APS6
        lda fsid
        sta iid
        lda #0
        sta tmp4
        jsr APNAME
        ldx #<S_APP
        ldy #>S_APP
        jsr APS6
        jmp BSHOW

; after each round (EA4 L6ABC, before the ally's check): every illusion group goes if the party cast DISB / DIIL; otherwise hero 1 makes the saving throw
; against group 0 and the illusion goes only when he repels it.  It counts as one kill ("The party disbelieves...").  DISB's flag ends with the round.
.pushseg
.segment "STRK"                         ; (bank 6: printed through COPY6)
S_DISB: .byte "The party disbelieves...",0
.popseg
FOEDISB:lda #0
        sta fsb
        ldx #3
@g:     stx fsx
        lda GCNT,x
        beq @n
        lda gill,x
        beq @n
        lda fdisb
        bne @gone
        lda #1
        sta hb
        lda ftg
        pha
        lda #0
        sta ftg
        jsr FSAVE
        pla
        sta ftg
        lda fsav
        bne @n                          ; full or partial: it holds
@gone:  ldx fsx
        lda GMON,x
        sta fkid,x
        inc fkill,x
        lda #0
        sta GCNT,x
        sta gill,x
        inc fsb
        ldx #<S_DISB
        ldy #>S_DISB
        jsr FSAY6
@n:     ldx fsx
        dex
        bpl @g
        jsr COMPACT                     ; (also squeezes out a group that jumped into the party)
        lda fdisb
        bmi :+
        lda #0
        sta fdisb
:       rts

; a foe's FEAR / CURS: fdl/fdh - pcurse, not below 0 (EA4 $5A37)
CURSDMG:lda fdl
        sec
        sbc pcurse
        sta fdl
        bcs @r
        lda fdh
        sbc #0
        sta fdh
        bcs @r
        lda #0
        sta fdl
        sta fdh
@r:     rts

; MOVEGROUP (fight.s) moves group tmp3+1 down to tmp3: the per-group state kept here moves with it
FMOVEX: ldx tmp3
        lda gill+1,x
        sta gill,x
        lda gbon+1,x
        sta gbon,x
        lda gatk+1,x
        sta gatk,x
        lda #0
        sta gill+1,x
        sta gbon+1,x
        sta gatk+1,x
        rts

; a fight starts (FIGHT_O): the travel song stops (song.s), the foes' spell state from the last fight is cleared (gatk was never cleared before 2026-11-18)
FIGHTPREP:
        jsr TSFIGHT
        lda #0
        sta pfrfo
        sta pcurse
        sta fdisb
        ldx #3
:       sta gill,x
        sta gbon,x
        sta gatk,x
        dex
        bpl :-
        rts
