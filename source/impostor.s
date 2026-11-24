; Bard's Tale BBC Master port - the party turned against itself (C64 EA4 as the spec, 2026-11-18): (P)arty attack, the forced action of possessed / insane heroes and
; impostors, the Doppelganger / Mimic joining the party, a hostile ally, and the fight going on while a hostile party member stands.  Resident (MID), run only in a fight.
;   CH_NEG ($4D)  an impostor: a Doppelganger / Mimic's copy (or the hero it copied - a coin decides, EA4 $5FA1); its commands are replaced by the forced action (L53C5);
;                 it does not count as a living party member (L60DB); DIIL renames it "Doppleganger" (spells.s)
;   CH_HOST ($4E) hostile: the forced action strikes a random PARTY member (L4B2F); set with CH_NEG, and by a monster's possession (L572D); cleared by the cure (L6C43)
;   the ally's CH_AHOST ($10, the C64's $CB10) set when the party attacks its own ally (L4B52): it turns on the party (L4A71 / L4A82)
; Commands (fight.s cmd): 5 = (P)arty attack (C64 7), cgrp = the target slot; 6 = the forced action (C64 8: L5124 status >= 6, L53C5 an impostor).
.segment "CODE"

CH_HOST  = $4E
CH_AHOST = $10
.pushseg
.segment "BSSC"                         ; (variables in free RAM, cleared by INIT: mid.s CLRBSS)
fpv: .res 1 ; 1 = the blow being struck is at party member pt (HEROATK / ALLYATK: TGTAC, DMGOUT)
.popseg
.pushseg
.segment "BSSC"                         ; (variables in free RAM, cleared by INIT: mid.s CLRBSS)
pt: .res 1 
.popseg
.pushseg
.segment "BSSC"                         ; (variables in free RAM, cleared by INIT: mid.s CLRBSS)
pnum: .res 1 
.popseg

.segment "FOV"                          ; (used only by ROUND: the fight overlay)
; hero slot x for the round (C64 EA4 $5115): carry set = he does nothing (no hero; dead, stoned, paralysed); else a = 0 the menu (status 0-2), a = 1 the forced action (6-7).  pH set
ACTOK:  jsr HEROPTR
        ldy #0
        lda (pH),y
        beq @no
        ldy #CH_STATUS
        lda (pH),y
        cmp #3
        bcc @menu
        cmp #6
        bcc @no
        lda #1
        clc
        rts
@menu:  lda #0
        clc
        rts
@no:    sec
        rts

; after the menu (L53C5): an impostor's command is replaced by the forced action, whatever was chosen
NEGCMD: ldx fh
        jsr HEROPTR
        ldy #CH_NEG
        lda (pH),y
        beq @r
        lda #6
        ldx fh
        sta cmd,x
@r:     rts

.segment "CODE"
; a hostile party member still standing (EA4 L5FD1): the ally with CH_AHOST, or a hero with CH_HOST who is not dead / stoned / paralysed.  a = 1 (z clear) = yes
HOSTILE:ldx #0
@h:     stx pnum
        jsr HEROPTR
        ldy #0
        lda (pH),y
        beq @n
        ldy #CH_STATUS
        lda (pH),y
        cmp #3
        bcc :+
        cmp #6
        bcc @n
:       ldy #CH_HOST
        ldx pnum
        bne :+
        ldy #CH_AHOST
:       lda (pH),y
        bne @y
@n:     ldx pnum
        inx
        cpx #7
        bne @h
        lda #0
        rts
@y:     lda #1
        rts

; is the party still alive (L60BD)?  a hero (1-6) who is not dead / stoned / paralysed and no impostor.  a = 1 (z clear) = yes
PARTYALIVE:
        ldx #1
@h:     stx pnum
        jsr HEROPTR
        ldy #0
        lda (pH),y
        beq @n
        ldy #CH_STATUS
        lda (pH),y
        cmp #3
        bcc :+
        cmp #6
        bcc @n
:       ldy #CH_NEG
        lda (pH),y
        beq @y
@n:     ldx pnum
        inx
        cpx #7
        bne @h
        lda #0
        rts
@y:     lda #1
        rts

; the armour class a blow must reach on party member x: his armour class (negative = 0), The Traveller's Tune (on the road and in this fight), the party's and his own
; spell bonus, less a foe's FRFO (not below 0).  The C64 keeps all of it in the record's $3F (EA4 $42C6); FOEATK adds the foe group's FEAR / CURS and caps it at 21.  pH = him
HEROAC: stx pnum
        jsr HEROPTR
        ldy #CH_AC
        lda (pH),y
        bpl :+
        lda #0
:       clc
        adc tsac
        clc
        adc songac
        clc
        adc spac
        ldx pnum
        clc
        adc hac,x
        sec
        sbc pfrfo
        bcs :+
        lda #0
:       rts

; HEROATK / ALLYATK: the armour class of the target - group ftg's monster (+ its own PHBL ..., - FRFO, floor 0), or party member pt (fpv; EA4 $58C6: the record's AC)
TGTAC:  lda fpv
        beq @g
        ldx pt
        jsr HEROAC
        pha
        ldx fh                          ; (pH back to the attacker: HEROATK goes on with him)
        lda fpv
        cmp #2
        bne :+
        ldx #0                          ; (the ally is the attacker)
:       jsr HEROPTR
        pla
        rts
@g:     ldx ftg
        ldy GMON,x
        lda B4_MHPAC,y
        and #$0F
        clc
        adc gbon,x
        sec
        sbc gdmg,x
        bcs :+
        lda #0
:       rts

; the damage fdl/fdh of a blow (or a spell) that hit: a foe group (APPLYDMG), or party member pt - the line's end (mid.s DMGTAIL)
DMGOUT: lda fpv
        bne :+
        jmp APPLYDMG
:       lda #0                          ; (the line so far: "<attacker><verb> <member>" or "<caster> casts a spell at <member>")
        sta fpv
        sta fc8
        lda pt
        sta hb
        jsr HURTHERO
        ldy #CH_STATUS                  ; ", killing him!" if that was the end of him
        lda (pH),y
        cmp #3
        beq :+
        clc
:       jmp DMGTAIL

;- the C64's target prompt (EA4 L62CA): "Attack member #(1-n,S)" for the (P)arty attack (PASK: EA4 $534B, mode 1), "Cast at member #(1-n[,S])[ or (F)oe group (A-x)]" for
; a spell (MEMASK, a = the spell's type & 7: 0 = members, 1 = members or S, 3 = members, S or a foe group).  n = the last occupied slot, S = the ally (when there is one),
; a foe group by its letter.  -> carry clear, a = $80 + a party slot (0 = the ally) or a foe group's slot (0..3); carry set = abandoned (the menu again)
.pushseg
.segment "STRK"                         ; (bank 6: printed through COPY6)
S_PASK: .byte "Attack ",0
S_CAST: .byte "Cast at ",0
S_MEMB: .byte "member #(1-",0
S_PS:   .byte ",S",0
S_FOEG: .byte ") or (F)oe group (A",0
S_PEND: .byte ")",0
.popseg
.pushseg
.segment "BSSM"                         ; (after the MID code: bt.cfg, cleared by INIT)
pmode:  .res 1
pcast:  .res 1
.popseg
PASK:   lda #1
        ldx #0
        beq MEMQ
MEMASK: ldx #1
MEMQ:   sta pmode
        stx pcast
        jsr CLRP
        ldx #6
@l:     stx pnum
        jsr HEROPTR
        ldy #0
        lda (pH),y
        bne @n
        ldx pnum
        dex
        bne @l
@n:     jsr BSTART
        ldx #<S_PASK
        ldy #>S_PASK
        lda pcast
        beq :+
        ldx #<S_CAST
        ldy #>S_CAST
:       jsr APS6
        ldx #<S_MEMB
        ldy #>S_MEMB
        jsr APS6
        lda pnum
        clc
        adc #'0'
        jsr APCH
        jsr ALLYIN
        beq :+
        ldx #<S_PS
        ldy #>S_PS
        jsr APS6
:       ldx #<S_PEND
        ldy #>S_PEND
        lda pmode
        cmp #3
        bne @e
        ldx #<S_FOEG
        ldy #>S_FOEG
        jsr APS6
        jsr NGROUPS
        cmp #2
        bcc @one
        adc #'A'-2                      ; (carry set: 'A' + groups - 1)
        pha
        lda #'-'
        jsr APCH
        pla
        jsr APCH
@one:   ldx #<S_PEND
        ldy #>S_PEND
@e:     jsr APS6
        jsr BSHOW
        jsr GETKEY
        and #$DF
        cmp #'S'
        bne @d
        jsr ALLYIN
        beq @no
        lda #$80
        clc
        rts
@d:     cmp #'A'
        bcc @dig
        ldx pmode
        cpx #3
        bne @no
        sbc #'A'                        ; (carry set)
        sta tmp
        jsr NGROUPS
        cmp tmp
        beq @no
        bcc @no
        lda tmp
        clc
        rts
@dig:   ora #$20                        ; (back from the upper case: a digit)
        sec
        sbc #'1'
        cmp pnum
        bcs @no
        adc #$81                        ; (carry clear) $80 + the slot
        rts
@no:    sec
        rts
; z clear if S may be typed: the prompt's mode allows it (not 0) and there is an ally
ALLYIN: lda pmode
        beq @r
        ldx #0
        jsr HEROPTR
        ldy #0
        lda (pH),y
@r:     rts

.pushseg
.segment "FOV"                          ; (only in a fight)
; ---- a party member's spell aimed at a party member (the C64's L62CA type 3, and ANDE: EA4 L6492 / L64D9 / L6527 / L6672 -> L654A ... L5540), hb = the target, fh = the caster.
; HOWA / DEBA: a hero - "but it fizzled!", the ally only if its monster is on the spell's list.  Striking the ally turns it hostile (L654A).  A stoned / paralysed target, a dead
; one (but for ANDE), a living one for ANDE: "...".  The saving throw: the caster's rating against the target's (L697F; the C64 rates a member by foe group #member's monster -
; its slip: here the hero's own rating, the ally's monster's), none for ANDE; resisted: "but it had no effect!" (L65BC), partial: half the damage.  Then the damage (ARFI MIJA
; MIFI: spparam d4 per caster level; SPTO HOWA DEBA: spparam d4 once) or the effect (STTO DEST, POST MIWP WIST ANDE: foespell.s FKILLX / FSTATX) ----
SPMEMBER:
        lda antimag
        beq :+
        jmp SPRUN                       ; ("but it fizzled!")
:       lda spfam
        cmp #19
        bne @n19
        lda hb
        bne @fiz
        ldx #0
        jsr HEROPTR
        ldy #CH_MID
        lda (pH),y
        jsr ANTIOK
        bcc @n19
@fiz:   jsr SPCONT                      ; "... casts a spell but it fizzled!"
        ldx #<S_FIZZ
        ldy #>S_FIZZ
        jsr APS6
        jmp BSHOW
@n19:   lda hb
        bne @st
        ldx #0
        jsr HEROPTR
        lda #1
        ldy #CH_AHOST
        sta (pH),y
@st:    ldx hb
        jsr HEROPTR
        ldy #0
        lda (pH),y
        beq @dots
        lda spfam                       ; ANDE?  (family 22, parameter 5)
        cmp #22
        bne :+
        lda spparam
        cmp #5
:       php                             ; z set = ANDE
        ldy #CH_STATUS
        lda (pH),y
        cmp #3
        bcc @live
        cmp #6
        bcs @live
        plp
        bne @dots                       ; stoned, paralysed; dead (not ANDE)
        jsr SPATM
        jmp @go                         ; ANDE on the dead: no saving throw for a party caster
@live:  plp
        beq @dots
        jsr SPATM                       ; "... casts a spell at <member>" (EA4 $6598, before the saving throw)
        ldx fh                          ; the saving throw: svl = the target's rating, fmr = the caster's
        jsr HEROPTR
        jsr HRATE
        lda svl
        sta fmr
        ldx hb
        bne @h
        jsr HEROPTR
        ldy #CH_MID
        lda (pH),y
        bne :+
        lda #$20
:       lsr
        lsr
        lsr
        sta svl
        jsr RND
        and #7
        clc
        adc svl
        sta svl
        jmp @cmp
@h:     jsr HEROPTR
        jsr HRATE
@cmp:   jsr FSCMP
        lda fsav
        bne @go
        lda #CT_NOEFF                   ; "... but it had no effect!"
        jsr APC
        jmp BSHOW
@dots:  jsr SPCONT                      ; "... casts a spell ..." (EA4 L6488)
        lda #CT_DOTS
        jsr APC
        jmp BSHOW
@go:    lda spparam
        sta fspar
        lda spfam
        cmp #21
        bne :+
        jmp FKILLX
:       cmp #22
        bne :+
        jmp FSTATX
:       lda #1                          ; the damage
        sta spdone
        lda spfam
        cmp #1
        bne @roll
        ldx fh
        jsr HEROPTR
        ldy #CH_LVL
        lda (pH),y
        beq @roll
        sta spdone
@roll:  jsr SPROLL
        lda fsav
        cmp #1
        bne :+
        lsr fdh
        ror fdl
:       lda #1
        sta fspm
        ldx fh
        jsr HEROPTR
        jmp DMGOUT
SPATM:  lda hb
        sta pt
        lda #1
        sta fpv
        ldx fh
        jsr HEROPTR
        jmp SPAT

.popseg
; (P)arty attack on the hero's turn: the blow at party member a.  Striking the ally (not an illusion) turns it against the party (EA4 L4B52, $CB10)
PATK:   and #$7F                        ; (PASK: $80 + the slot)
        sta pt
        bne @h
        ldx #0
        jsr HEROPTR
        ldy #0
        lda (pH),y
        beq @r
        ldy #CH_ILLUS
        lda (pH),y
        bne @h
        lda #1
        ldy #CH_AHOST
        sta (pH),y
@h:     ldx pt
        jsr CANHIT
        bcs @r
        lda ploss                       ; (a foe's MAST / HYIM: the party's blows are lost this round)
        bne @r
        lda #1
        sta fpv
        jsr HEROATK
        lda #0
        sta fpv
@r:     rts

; the forced action (C64 8, EA4 L4B1D): insane (status 7) - a coin: a random party member or the foes; hostile (CH_HOST) - a random party member; otherwise the front group
FORCED: ldx fh
        jsr HEROPTR
        ldy #CH_STATUS
        lda (pH),y
        cmp #7
        bne @h
        jsr RND
        and #1
        bne @party
        beq @foe
@h:     ldy #CH_HOST
        lda (pH),y
        bne @party
@foe:   lda GCNT
        beq @r
        lda #0
        sta fgsel
        lda ploss
        bne @r
        jmp HEROATK
@party: jsr PICKANY                     ; (L5C5E: the monsters' random pick, any slot)
        bcs @r
        lda hb
        jmp PATK
@r:     rts

; the ally's turn (ALLYATK): hostile (CH_AHOST) - its blow goes at a random party member (EA4 L4A82).  Carry set = it does: fpv = 2, pt = the target.  pH = the ally after
ALLYHOST:
        lda #0
        sta fpv
        ldx #0
        jsr HEROPTR
        ldy #CH_AHOST
        lda (pH),y
        beq @no
        ldy #4
@p:     sty pnum
        jsr PICKANY                     ; (L5C5E)
        bcs @no
        lda hb
        bne @t                          ; (not itself)
        ldy pnum
        dey
        bne @p
        beq @no
@t:     sta pt
        lda #2
        sta fpv
        ldx #0
        jsr HEROPTR
        sec
        rts
@no:    ldx #0
        jsr HEROPTR
        clc
        rts

; a Doppelganger / Mimic's AI byte $FE (EA4 $4DD5 -> $5F77): with an empty party slot (1-6) a random party member (not the ally) is copied into it, a coin makes the copy or
; the original the impostor (CH_NEG, CH_HOST), the whole group leaves the fight: "<name> jumps into your party!".  No empty slot: it attacks (a = 0).  Joined: a = $FF.
.pushseg
.segment "STRK"                         ; (bank 6: printed through COPY6)
S_JUMPS:.byte " jumps into your party!",0
.popseg
.pushseg
.segment "BSSC"                         ; (variables in free RAM, cleared by INIT: mid.s CLRBSS)
fjs: .res 1 
.popseg
FJOIN:  ldx #1
@s:     stx fjs
        jsr HEROPTR
        ldy #0
        lda (pH),y
        beq @room
        ldx fjs
        inx
        cpx #7
        bne @s
        lda #0
        rts
@room:  ldy #8
@p:     sty pnum
        jsr PICKANY                     ; (L5C5E)
        bcs @none
        lda hb
        bne @got
        ldy pnum
        dey
        bne @p
@none:  lda #0
        rts
@got:   ldx hb                          ; copy the whole record ($65 bytes) to the empty slot
        jsr HEROPTR
        lda pH
        sta pS
        lda pH+1
        sta pS+1
        ldx fjs
        jsr HEROPTR
        ldy #$64
@c:     lda (pS),y
        sta (pH),y
        dey
        bpl @c
        jsr RND                         ; the coin: the copy, or the original
        and #1
        beq :+
        ldx hb
        jsr HEROPTR
:       lda #1
        ldy #CH_NEG
        sta (pH),y
        ldy #CH_HOST
        sta (pH),y
        ldx ftg                         ; the whole group leaves (no kill)
        lda #0
        sta GCNT,x
        lda #1
        sta fcnt                        ; (FOEATK: no more members of it this round)
        jsr BSTART
        ldx ftg
        lda GMON,x
        sta iid
        lda #0
        sta tmp4
        jsr APNAME
        ldx #<S_JUMPS
        ldy #>S_JUMPS
        jsr APS6
        jsr BSHOW
        lda #1
        sta rdraw
        lda #$FF
        rts

; the ally casts (EA4 $4A5D -> L63EF): AI byte a (< $4F) = an index of the monsters' spell table (the C64's L826E = AISPELL); it casts as a party member ($D0 = 0)
; at foe group 0 - or at itself for a spell that takes a hero - through the heroes' own handlers (QRUN), and pays nothing.  A hostile ally only strikes.
; the ally breathes (EA4 $4A5D: AI byte >= $4F is the code itself; L4AC5 -> L5F6D -> L669B with caster $D0 = 0 and target $44 = $80, foe group 0):
; BREATHD[code - $4F] d4 for every member of the front group, each saving on its own - the party's group-damage handler (spells.s SPDMGGR)
ALLYBREATH:
        sec
        sbc #$4F
        cmp #11
        bcs @r
        tax
        lda BREATHD,x
        sta spparam
        ldx #0
        jsr HEROPTR
        ldy #CH_AHOST                   ; (a hostile ally's breath: at the whole party, ALLYHOST2)
        lda (pH),y
        beq :+
        txa
        clc
        adc #$4F
        jmp ALLYHOST2
:       stx fh
        stx ftg
        ldx #<S_BREATH
        ldy #>S_BREATH
        jsr SAYHERO6
        ldx #0
        jsr HEROPTR
        jmp SPDMGGR
@r:     rts
; ---- a hostile ally's spell or breath (EA4 L4A71: the target $44 = L5C5E, a party member; caster $D0 = 0).  With a party member as the target the C64's
; damage handlers take the monsters' way (ARFI L64D9 -> L6527, the group damage and the breath L669B -> L66B3, the statuses L6672 -> L654A), so FOESPELL does them
; with the ally's name and its monster's rating (fally).  Its other spells (C3, traced 2026-11-21) the C64 runs as a PARTY-SIDE caster with a hero as $44:
; BASK / VOPL give the hero it aims at the bonus (L6ED9, L6F0D), FRFO / FEAR / CURS write group arrays indexed by that hero's slot (L68A2, L6DF4) - an ORIGINAL
; BUG, fixed: they act as a monster's (against the party), and its own-side buffs strengthen the ally itself (foespell.s @buff, FPHBL) ----
ALLYHOST2:
        ldx #1
        stx fally
        jsr FOESPELL
        lda #0
        sta fally
        rts
ALLYCAST:
        pha
        ldx #0
        jsr HEROPTR
        ldy #CH_AHOST
        lda (pH),y
        beq :+
        pla
        jmp ALLYHOST2
:       pla
        cmp #40
        bcc :+
        lda #0
:       tax
        lda AISPELL,x
        tax
        jsr PAGE6
        jsr SPLOADX
        jsr PAGE4
        lda #0
        sta fh
        tax
        jsr HEROPTR
        ldx #<S_CASTS
        ldy #>S_CASTS
        jsr SAYHERO
        ldx spfam
        lda TKIND,x
        cmp #2
        beq :+
        lda gorig                       ; group 0 (its number this round)
        .byte $2C
:       lda #0                          ; (a hero's spell: on itself)
        sta cgrp
        jmp QRUN
