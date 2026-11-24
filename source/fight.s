; Bard's Tale BBC Master port - combat, part 2: the encounter screen and the melee rounds (fight_or_run, calc_attack_damage, calc_enemy_attack,
; apply_damage, enemies_killed + award_experience, "Oh dear!").  Rules from the Spectrum source (upstream code/), the original bugs fixed
; (the defender's armour class reaches the to-hit test, the strength + weapon bonus is added to damage).  Simplifications of this first version
; (all noted in NOTES.md): commands are only (A)ttack (heroes 1-3) and (D)efend, no spells / songs / items / hiding, no initiative order
; (heroes in turn, then foes), the foes of one group are resolved as a block, spoils are pooled and split evenly.
.segment "CODE2"                        ; (resident: used by the dungeon, the events, the clock)
.pushseg
.segment "BSSD"                         ; (variables in free RAM, page 9: cleared by INIT)
fh: .res 1 ; hero slot 1..6
.popseg
.pushseg
.segment "BSSD"                         ; (variables in free RAM, page 9: cleared by INIT)
fdl: .res 1 ; damage so far (16 bit)
.popseg
.pushseg
.segment "BSSD"                         ; (variables in free RAM, page 9: cleared by INIT)
fdh: .res 1 
.popseg
encon:   .byte 1                        ; random encounters on (the test harness switches them off)
.pushseg
.segment "BSSD"                         ; (variables in free RAM, page 9: cleared by INIT)
fa: .res 1 ; scratch (RND clobbers tmp4); also used by the healing spells outside a fight
.popseg
.pushseg
.segment "BSSD"                         ; (variables in free RAM, page 9: cleared by INIT)
fcnt: .res 1 
.popseg
.segment "FOV"                          ; the fight overlay: copied to &6000 when a fight starts (ovl.s)
.pushseg
.segment "BSSF"                         ; (after the fight overlay: the fight overlay's variables, cleared when it comes in - ovl.s OVLIN)
ftg:     .res 1                        ; target group
gskip:   .res 4                         ; per foe group: it forfeits this round's turn (MAST, HYIM; Z80 GROUP_TURN_SKIP)
gpend:   .res 4                         ; ... queued by a spell cast in this round, takes effect next round (GROUP_SKIP_PENDING)
gdmg:    .res 4                         ; ... how much easier the group is to hit (FRFO; GROUP_DMG_MOD, subtracted from its armour class)
hatk:    .res 7                         ; per hero (BASK, WROV, OGST; the C64's L82FA): added to his to-hit roll AND to his damage, for the fight
hdice:   .res 7                         ; per hero (VOPL, MAGA; L831D): extra d8 dice of damage on every blow, for the fight
spac:    .res 1                        ; the party's armour class bonus from spells (PHBL, INVI, MIMI: the Z80 VAR_SONG_MODIFIER), kept for the whole fight
hac:     .res 7                         ; ... and each hero's own (SOSH, VANI, AIAR: ALLY_STATE[hero])
gacm:    .res 4                         ; ... how much less often it hits (FEAR, CURS; GROUP_AC_MOD, added to the target's armour class)
fmask:   .res 1                        ; die mask
fdice:   .res 1                        ; dice per blow
fblow:   .res 1                        ; blows left
fbon:    .res 1                        ; strength + weapon damage bonus
ftgt:    .res 1                        ; the number the attack roll must reach
fwep:    .res 1                        ; equipped weapon item id (0 = bare hands)
fkill:   .res 4                         ; monsters of each group killed (for the experience)
fkid:    .res 4                         ; ... and their monster ids
fxl:     .res 1                        ; experience pool
fxh:     .res 1
fgl:     .res 1                        ; gold pool
fgh:     .res 1
fhn:     .res 1                        ; living heroes
ffirst:  .res 1                        ; 0 = the opening announcement, 1 = later rounds
fshown:  .res 1                        ; monster id whose picture is on screen
fpick:   .res 1
.popseg

.segment "CODE2"
; ---- hero slot x: able to fight?  carry clear = yes (named, no status, hit points left) ----
CANACT: jsr HEROPTR
        ldy #0
        lda (pH),y
        beq @no
        ldy #CH_STATUS
        lda (pH),y
        bne @no
        ldy #CH_COND_LO
        lda (pH),y
        ldy #CH_COND_HI
        ora (pH),y
        beq @no
        clc
        rts
@no:    sec
        rts
; hero slot x: can be hit?  (named, not dead / stoned, hit points left)
CANHIT: jsr HEROPTR
        ldy #0
        lda (pH),y
        beq @no
        ldy #CH_STATUS
        lda (pH),y
        cmp #3
        beq @no
        cmp #4
        beq @no
        ldy #CH_COND_LO
        lda (pH),y
        ldy #CH_COND_HI
        ora (pH),y
        beq @no
        clc
        rts
@no:    sec
        rts
; z set if no enemy is left
ANYFOE: lda GCNT                        ; (z clear = the fight goes on: a foe group, a (P)arty attack while walking, or a hostile party member - impostor.s HOSTILE, EA4 L5FD1)
        ora pflag
        ora GCNT+1
        ora GCNT+2
        ora GCNT+3
        bne :+
        jmp HOSTILE
:       rts

; ---- append the hero's name (pH) to ENCBUF, trailing spaces trimmed ----
APHERO: ldy #0
@c:     lda (pH),y
        cmp #$80
        bcs @e
        cmp #0
        beq @e
        sta tmp3
        sty cnt
        jsr APCH
        ldy cnt
        iny
        cpy #15
        bcc @c
@e:     ldx ep                          ; trim
@t:     beq @d
        lda ENCBUF-1,x
        cmp #' '
        bne @d
        dex
        jmp @t
@d:     stx ep
        rts
; ---- line builder: BSTART, then AP*, then BSHOW (word-wrapped into the panel) ----
BSTART: jsr BFLUSH
        lda #0
        sta ep
        rts
PRINTZ6:jsr COPY6                       ; (a zero-terminated string in bank 6 / ANDY to OSWRCH)
        jmp PRINTZ
BSHOW:  ldx ep                          ; (ep = 0 afterwards: no line being built - HDIES)
        lda #0
        sta cpend
        sta ep
        sta ENCBUF,x
        lda #<ENCBUF
        sta pS
        lda #>ENCBUF
        sta pS+1
        jsr PSTR
        jmp NEWLINE
.segment "FOV"
; append a 16-bit number fdl/fdh without leading zeros
APN16:  lda fdl
        sta tn
        lda fdh
        sta t2
        jsr PNUM                      ; DBUF = 5 digits
        ldx #0
@z:     cpx #4
        beq @p
        lda DBUF,x
        cmp #'0'
        bne @p
        inx
        bne @z
@p:     lda DBUF,x
        sta tmp3
        stx cnt
        jsr APCH
        ldx cnt
        inx
        cpx #5
        bcc @p
        rts
.segment "CODE2"
APS:    stx pS                          ; append the string at x/y (zero terminated)
        sty pS+1
        jmp APSTR
.segment "FOV"

; ---- the encounter screen: picture of the first group's monster, its name in the header ----
ENCSCREEN:
        lda GMON
        sta fshown
        lda GCNT                        ; no foes (a party attack, or only hostile members left): picture $10 and "Party" (C64 L5BBC)
        bne @mon
        lda #$10
        jsr MONPIC2
        jsr NAMECLR
        lda #<S_PARTY
        sta pS
        lda #>S_PARTY
        sta pS+1
        jmp NAMETXT
@mon:   jsr MONPIC
        jsr NAMECLR
        lda #0
        sta ep
        lda GMON
        sta iid
        ldy #1                          ; plural unless exactly one
        lda GCNT
        cmp #1
        bne @pl
        ldy #0
@pl:    sty tmp4
        jsr APNAME
        ldx ep
        lda #0
        sta ENCBUF,x
        lda #<ENCBUF
        sta pS
        lda #>ENCBUF
        sta pS+1
        jsr NAMETXT
        rts
; the question for this round
ASKTEXT:
        jsr CLRP
        lda ffirst
        bne @again
        jsr PRINTENC                    ; "You face death itself, in the form of: ..."
        jmp @q
@again: lda #13                         ; "You still face:"
        jsr PMAIN
        jsr LISTGROUPS
@q:     jsr NEWLINE
        jsr NEWLINE
        lda #0                          ; "Will your stalwart band (F)ight or (R)un?"
        jmp PMAIN

; ---- escape: carry set = the party got away.  Auto-escape 1 in 8; otherwise only on the surface by day, 1 in 4 (fight_or_run) ----
RUNCHK: lda #1                          ; fight_or_run: first disbelieve_roll = the saving throw with group 0 acting on hero 1; the hero clearly better (a = 0) = away
        sta hb
        lda #0
        sta ftg
        jsr FSAVE
        lda fsav
        beq @ok
        jsr RND                         ; then 1 in 8, and above ground by day 1 in 4
        and #7
        beq @ok
        lda dunder
        bne @no
        lda c_part
        bne @no
        jsr RND
        and #3
        beq @ok
@no:    clc
        rts
@ok:    sec
        rts

; ---- the whole fight: returns with the party alive (carry clear: won or fled) or after the party has been wiped out (carry set) ----
S_PARTY: .byte "Party",0                 ; (C64 $7CDB)
.pushseg
.segment "STRA"                         ; (ANDY &8400: printed through COPY6)
S_DISS:  .byte "There is dissention in your ranks...",0   ; (C64 $83BE + L5092's ".")
.popseg
.pushseg
.segment "STRA"                         ; (ANDY &8400: printed through COPY6)
S_CONT:  .byte "Do you wish to continue? [Y-N]",0      ; (C64 $8451)
.popseg
FIGHT_O:lda #0
        sta fran
        lda #1
        sta incombat                    ; (spells: combat ones may be cast)
        jsr FIGHTPREP                   ; (song.s / foespell.s: the travel song stops, the foes' spell state is cleared)
        jsr GENENC
        ldx #3
        lda #0
@k:     sta fkill,x
        sta fkid,x
        dex
        bpl @k
        sta fxl
        sta fxh
        sta fgl
        sta fgh
        sta ffirst
        sta spac
        sta songdmg                     ; (the songs' bonuses: for the whole fight, stacking)
        sta songhit
        sta songac
        ldx #6
@hz:    sta hac,x
        sta hatk,x
        sta hdice,x
        dex
        bpl @hz
        ldx #3
@gz:    sta gskip,x
        sta gpend,x
        sta gdmg,x
        sta gacm,x
        dex
        bpl @gz
        lda pflag                       ; (P)arty attack while walking (C64 $E1, L4FD8): "There is dissention in your ranks...", no question
        beq :+
        jsr CLRP
        ldx #<S_DISS
        ldy #>S_DISS
        jsr PS6
        jsr ENCSCREEN
        jmp @fight
:       jsr ENCSCREEN
@ask:   jsr HOSTILE                     ; a hostile party member standing: no "(F)ight or (R)un" (EA4 L50A2)
        beq :+
        jmp @fight
:       lda pflag                       ; a party attack, nobody hostile: "Do you wish to continue? [Y-N]" (C64 L4D1A); N ends it - no treasure
        beq @nq
        jsr CLRP
        ldx #<S_CONT
        ldy #>S_CONT
        jsr PS6
@yn:    jsr GETKEY
        and #$DF
        cmp #'Y'
        beq @fight
        cmp #'N'
        bne @yn
        clc
        rts
@nq:    lda GMON                        ; the front group changed (the first one was wiped out): new picture and name
        cmp fshown
        beq @same
        jsr ENCSCREEN
@same:  jsr ASKTEXT
@key:   jsr GETKEY
        and #$DF
        cmp #'F'
        beq @fight
        cmp #'R'
        bne @key
        jsr RUNCHK
        bcs @fled
@fight: lda #1
        sta ffirst
        jsr ROUND
        jsr ANYFOE
        beq @won
        jsr HEROESLEFT
        bne @ask
        jmp @lost
@won:   jsr VICTORY
        clc
        rts
@fled:  lda #1
        sta fran
        clc
        rts
@lost:  jsr DEFEAT
        sec
        rts
; z set if no hero can still fight
HEROESLEFT:
        jmp PARTYALIVE                  ; (impostor.s: EA4 L60BD - poisoned / withered / possessed / insane heroes count, impostors do not)

; ---- one round (battle_hero_loop, start_hero_turns): first every able hero is asked for a command (CMDASK), then the blows are struck in INITIATIVE order, the heroes
; (calc_combat_initiative) and the foe groups (speed * 4 + 0..31) mixed.  As in the original every command is only recorded at entry (option_is_found): the spell, item
; or song happens on the hero's turn (HACT), then "Use these commands? (Y-N)" (confirm_round; N = enter them again).  A hero's attack on a group that was wiped out before
; his turn is lost; a spell at it is paid for and does nothing ("...", deliver_spell_hit).  The original rolls one initiative per monster; here one per group, which then strikes as a block. ----
.pushseg
.segment "BSSF"                         ; (after the fight overlay: the fight overlay's variables, cleared when it comes in - ovl.s OVLIN)
cmd:    .res 7                          ; hero slot -> 0 nothing (defend), 1 attack, 2 cast, 3 use an item, 4 bard song (HERO_ACTION_CODE)
cgrp:   .res 7                          ; ... the target: a group (its number at the start of the round: gorig[] follows the squeezing of empty groups) or a hero slot
carg:   .res 7                          ; ... the spell index / the item's inventory slot / the tune (HERO_ACTION_PARAM)
gorig:  .res 4                          ; current group slot -> its number at the start of the round ($FF = gone)
einit:  .res 11                         ; initiative per actor: heroes 1..6, then the groups by number (0 = not acting)
hic:    .res 1
hie:    .res 1
.popseg
ROUND:  jsr CLRP
        lda #0                          ; (the songs' bonuses last the fight: cleared in FIGHT_O, as the C64's $41 / $40 / $6D / $83 at EA4 $4FB9)
        sta ploss
        ldx #3
@o:     txa
        sta gorig,x
        dex
        bpl @o
@cmds:  ldx #6                          ; (party_fight: N at the confirmation starts here again)
        lda #0
@c:     sta cmd,x
        sta fhide,x                     ; (nobody hidden: C64 L50EF)
        dex
        bpl @c
        ldx #1
@h:     stx fh
        jsr ANYFOE
        beq @go
        ldx fh
        jsr ACTOK                       ; (impostor.s, EA4 $5115: status 0-2 the menu, 6-7 the forced action, else nothing)
        bcs @nx
        beq @menu
        lda #6
        ldx fh
        sta cmd,x
        bne @nx
@menu:  jsr CMDASK                      ; records cmd / cgrp / carg (the original queues nothing for (D)efend)
        jsr NEGCMD                      ; (an impostor: the forced action, EA4 L53C5)
@nx:    ldx fh
        inx
        cpx #7
        bne @h
@go:    jsr ANYFOE
        bne :+
        jmp @end
:       jsr CLRP                        ; confirm_round: "Use these commands? (Y-N)", N = enter them again
        lda #$0A
        jsr PMAIN
        lda #$46
        jsr PMAIN
@yn:    jsr GETKEY
        and #$DF
        cmp #'N'
        beq @cmds
        cmp #'Y'
        bne @yn
        jsr CLRP                        ; (confirm_round clears the panel before the round is fought)
        ldx #9                          ; initiative of everyone who acts
        lda #0
@z:     sta einit,x
        dex
        bpl @z
        ldx #1
@i:     stx fh
        lda cmd,x
        beq @ni
        jsr ACTOK
        bcs @ni
        jsr HINIT
        ldx fh
        sta einit-1,x
@ni:    ldx fh
        inx
        cpx #7
        bne @i
        ldx #0
@gi:    stx ftg
        lda GCNT,x
        beq @ng
        lda GMON,x
        tay
        lda B4_MSPEC,y
        and #$1F
        asl
        asl
        sta hic
        jsr RND
        and #31
        clc
        adc hic
        bcc :+
        lda #$FF
:       ldx ftg
        ldy gorig,x
        sta einit+6,y
@ng:    ldx ftg
        inx
        cpx #4
        bne @gi
        ldx #0                          ; the ally (slot 0): speed * 4 + 0..31, like a foe group
        jsr CANACT
        bcs @act
        ldy #CH_SPEC
        lda (pH),y
        and #$1F
        asl
        asl
        sta hic
        jsr RND
        and #31
        clc
        adc hic
        bcc :+
        lda #$FF
:       sta einit+10
@act:   ldx #0                          ; the actor with the highest initiative
        ldy #0
        stx hic
@f:     lda einit,x
        cmp hic
        bcc :+
        beq :+
        sta hic
        txa
        tay
:       inx
        cpx #11
        bne @f
        lda hic
        beq @end                        ; nobody is left
        lda #0
        sta einit,y
        cpy #10
        beq @ally
        cpy #6
        bcs @grp
        iny                             ; a hero
        sty fh
        jsr ANYFOE
        beq @end
        ldx fh
        jsr ACTOK
        bcs @act
        jsr HACT
        jsr PACE
        jmp @act
@ally:  jsr ANYFOE
        beq @end
        jsr ALLYATK
        jsr PACE
        jmp @act
@grp:   tya
        sec
        sbc #6
        jsr GROUPSLOT
        bcs @act
        stx ftg
        lda gskip,x                     ; a group put to sleep / frozen loses its turn
        bne @act
        jsr FOEATK                      ; (it pauses after every member's action itself, as the C64: EA4 $4EB6)
        jmp @act
@end:   ldx #3                          ; the queued skips take effect next round
@sk:    lda gpend,x
        sta gskip,x
        lda #0
        sta gpend,x
        dex
        bpl @sk
        jsr FOEDISB                     ; (the C64's L6ABC: the party may see through the foes' illusions)
        jsr ALLYDISB                    ; (party_disbelieve: an illusion may be seen through)
        jsr ALLYCHECK                   ; (post_combat_cleanup: a dead ally is released)
        jmp ROSTER                      ; (no key: the C64 goes straight on - each action had its pause, PACE)

; after each action of a round (EA4 L6408): the roster redrawn, then the pause of the combat speed (L1A6B: PDELAY[cspeed] units of about 0.2 s; the C64 starts
; at speed 5).  During it I (the C64's forward key) = "<Faster>", J (left) = "<Slower>", ESCAPE = "[Pausing]" until a key.  Only speeds 0-9 here: the C64's
; table has ten entries and its speed goes up to 15, reading the bytes after the table (ORIGINAL BUG FIXED).
PDELAY: .byte 32,20,16,12,10,8,6,4,2,1
.pushseg
.segment "STRA"                         ; (ANDY: printed through COPY6)
S_FAST: .byte "<Faster>",0
S_SLOW: .byte "<Slower>",0
.popseg
.pushseg
.segment "BSSF"                         ; (after the fight overlay: the fight overlay's variables, cleared when it comes in - ovl.s OVLIN)
pcnt:   .res 1
.popseg
PACE:   jsr BFLUSH                      ; (a spell that said nothing more: "<caster> casts a spell.")
        ldx cspeed                      ; ($FF: no pause - the simulator's tests)
        bmi @r
        jsr SAVECUR                     ; (ROSTER ends with the panel's VDU 28, which homes the cursor: the round's next message goes on below this one - as ROSTERSAFE)
        jsr ROSTER
        jsr RESTCUR
        ldx cspeed
        lda PDELAY,x
        sta pcnt
@l:     lda #$81                        ; INKEY(20): a fifth of a second
        ldx #20
        ldy #0
        jsr OSBYTE
        bcs @n
        txa
        and #$DF
        cmp #'I'
        bne @s
        ldx cspeed
        cpx #9
        bcs @n
        inc cspeed
        ldx #<S_FAST
        ldy #>S_FAST
        bne @say
@s:     cmp #'J'
        bne @e
        ldx cspeed
        beq @n
        dec cspeed
        ldx #<S_SLOW
        ldy #>S_SLOW
@say:   jsr SAYLINE6
        jmp @n
@e:     cmp #27 & $DF
        bne @n
        ldx #<S_PAUSE
        ldy #>S_PAUSE
        jsr SAYLINE6
        jsr OSRDCH                      ; (L1AD2: the clock stands still while paused)
@n:     dec pcnt
        bne @l
@r:     rts

; x = the current slot of the group that was number a at the start of the round; carry set = it is gone (wiped out)
GROUPSLOT:
        ldx #0
@s:     cmp gorig,x
        bne @n
        pha
        lda GCNT,x
        beq @gone
        pla
        clc
        rts
@gone:  pla
        sec
        rts
@n:     inx
        cpx #4
        bne @s
        sec
        rts

; hero fh -> a = his initiative (calc_combat_initiative): rounds won / 2 + (Dexterity - 14) * 8 + 0..31, plus half the level (64 for levels < 130)
; scaled by class: a quarter for the casters (classes 1-4), a half for Rogue and Bard, as is for Warrior / Paladin / Hunter, double for the Monk; saturates, never 0
HINIT:  ldx fh
        jsr HEROPTR
        ldy #$3C
        lda (pH),y
        lsr
        sta hic
        ldy #$11
        lda (pH),y
        and #$1F
        sec
        sbc #14
        bcc @roll
        asl
        asl
        asl
        and #$F8
        clc
        adc hic
        bcs @cap
        sta hic
@roll:  jsr RND
        and #31
        clc
        adc hic
        bcs @cap
        sta hic
        ldy #$22
        lda (pH),y
        bne @flat
        iny
        lda (pH),y
        lsr
        cmp #65
        bcs @cls
@flat:  lda #$40
@cls:   sta hie
        ldy #CH_CLASS
        lda (pH),y
        beq @fin
        cmp #5
        bcc @q
        cmp #7
        bcc @h
        cmp #9
        bcc @fin
        asl hie
        jmp @fin
@q:     lsr hie
@h:     lsr hie
@fin:   lda hie
        clc
        adc hic
        bcc @nz
@cap:   lda #$FF
@nz:    bne @r
        lda #1
@r:     rts

; ---- the per-hero command prompt (battle_options): (A)ttack foes for the front rank (heroes 1-3), (D)efend for everyone.
; (C)ast, (U)se, (B)ard song for those who can.  Records hero fh's command in cmd / cgrp / carg (nothing happens until his turn; (D)efend records nothing) ----
CMDASK: lda #0
        sta fgsel
        jsr CLRP
        ldx fh
        jsr HEROPTR
        jsr BSTART
        jsr APHERO
        ldx #<S_OPTS
        ldy #>S_OPTS
        jsr APS6
        jsr BSHOW
        jsr NEWLINE
        lda fh
        cmp #4
        bcs @d
        jsr BSTART
        ldx #<S_OPTA
        ldy #>S_OPTA
        jsr APS6
        jsr BSHOW
@d:     jsr BSTART
        ldx #<S_OPTP
        ldy #>S_OPTP
        jsr APS6
        jsr BSHOW
        jsr BSTART
        ldx #<S_OPTD
        ldy #>S_OPTD
        jsr APS6
        jsr BSHOW
        jsr HASSP
        beq @nc
        jsr BSTART
        ldx #<S_OPTC
        ldy #>S_OPTC
        jsr APS6
        jsr BSHOW
@nc:    jsr BSTART
        ldx #<S_OPTU
        ldy #>S_OPTU
        jsr APS6
        jsr BSHOW
        jsr ROGUE
        bne @nh
        jsr BSTART
        ldx #<S_OPTH
        ldy #>S_OPTH
        jsr APS6
        jsr BSHOW
@nh:    jsr BARDOK
        bcs @nb
        jsr BSTART
        ldx #<S_OPTB
        ldy #>S_OPTB
        jsr APS6
        jsr BSHOW
@nb:
        jsr NEWLINE
        jsr BSTART
        ldx #<S_SEL
        ldy #>S_SEL
        jsr APS6
        jsr BSHOW
@k:     jsr GETKEY
        and #$DF
        cmp #'D'
        bne :+
        rts                             ; (D)efend: nothing recorded
@ag:    jmp CMDASK
:       cmp #'C'
        bne @u
        jsr HASSP
        beq @k
        jsr SPCAST                      ; in a fight only the checks (known, combat spell, enough points): spi = the spell
        bcs @ag                         ; nothing chosen: the menu again
        jsr QTARGET                     ; its target (select_spell_target); carry set = abandoned
        bcs @ag
        ldy spi
        ldx #2
        bne @set
@u:     cmp #'U'
        bne @b
        jsr USEITEM                     ; in a fight the item is only chosen (spdone = its slot)
        bcs @again
        lda spdone
        sta uslot
        jsr ULOOK                       ; its spell (carry set: none)
        bcs @again
        jsr QTARGET
        bcs @again
        ldy uslot
        ldx #3
        bne @set
@b:     cmp #'H'
        bne @b2
        jsr ROGUE
        bne @k
        jmp HIDE                        ; (decided now: nothing recorded)
@b2:    cmp #'B'
        bne @a
        jsr BARDOK
        bcs @k
        jsr BARDASK                     ; the tune (battle_play_tune)
        bcs @again
        tay
        ldx #4
        bne @set
@a:     cmp #'P'                        ; (P)arty attack (EA4 $534B): which member
        bne @aa
        jsr PASK
        bcs @again
        ldx #5
        bne @set
@aa:    cmp #'A'
        bne @k
        lda fh
        cmp #4
        bcs @k
        jsr NGROUPS
        cmp #2
        bcc :+
        jsr GROUPASK
:       ldx fgsel
        lda gorig,x
        ldx #1
@set:   pha                             ; x = the command, a = the target, y = the argument
        txa
        ldx fh
        sta cmd,x
        pla
        sta cgrp,x
        tya
        sta carg,x
        rts
@again: jmp CMDASK
.segment "CODE"                         ; (the command queue's helpers: resident in MID, called only during a fight - the overlay and bank 6 are full)
.pushseg
.segment "BSSC"                         ; (variables in free RAM, cleared by INIT: mid.s CLRBSS)
uslot: .res 1 
.popseg
; ---- the target of the spell loaded (spfam), chosen at command time: a = a group's number at the start of the round, a hero slot, or 0; carry set = abandoned ----
; TKIND per family: 0 none, 1 a foe group (SPGROUP: asked when there are several), 2 a hero ("Cast on which hero?")
TKIND:  .byte 0,1,1,2,0,0,0,0,0,0, 1,1,1,1,0,0,0,2,2,1, 1,1,1,0,1,0,0,0,0
.pushseg
.segment "FOV"                          ; (only the command menu asks)
QTARGET:ldx spfam
        lda TKIND,x
        beq @none
        lda sptype                      ; the C64's target type (EA4 L62CA: L9606 & 7 = SP_TYPE & 7)
        and #7
        sta pmode
        cmp #2
        beq @grp
        cmp #6
        beq @front                      ; MIBL (type 6): no prompt, the front group (EA4 $6680: $44 = $80)
        jsr MEMASK                      ; 0, 1, 3: a party member (S = the ally), or for 3 a foe group by its letter
        bcs @r
        cmp #$80
        bcs @ok
        tax
        lda gorig,x
@ok:    clc
@r:     rts
@grp:   jsr SPGROUP
        ldx fgsel
        .byte $2C
@front: ldx #0
        lda gorig,x
        clc
        rts
@none:  lda #0
        clc
        rts
.popseg
; ---- on the hero's turn: the target recorded for him -> fgsel (the group's slot now) / hb (sphero = 1: a party member as the target of a spell aimed at foes).
; Carry set = the group is gone ----
.pushseg
.segment "BSSM"                         ; (after the MID code: bt.cfg, cleared by INIT)
sphero: .res 1
.popseg
QPREP:  lda #0
        sta sphero
        ldx spfam
        lda TKIND,x
        beq @ok
        ldx fh
        cmp #2
        beq @hero
        lda cgrp,x
        bpl @grp
        inc sphero
@hero:  lda cgrp,x
        and #$7F
        sta hb
@ok:    clc
        rts
@grp:   jsr GROUPSLOT
        stx fgsel
        rts
; the spell (or light) loaded, its target ready: carry it out.  A group that is gone: "..." (deliver_spell_hit: the cast is spent)
QRUN:   jsr QPREP
        bcc :+
        ldx #<S_DOTS
        ldy #>S_DOTS
        jmp SAYLINE
:       lda sphero
        beq :+
        jmp SPMEMBER                    ; (impostor.s)
:       lda #1
        sta sppre
        jsr SPRUN
        lda #0
        sta sppre
        rts
; ---- the item's spell (use_item / ITEM_SPELL_CODES): uef = its effect byte -> the spell loaded, or the torch / the lamp as light (spfam 5); carry set = none ("not in this version") ----
ULOOK:  lda uef
        and #$7F
        tax
        jsr PAGE6
        lda SP_ISC,x
        sta ucode
        jsr PAGE4
        lda ucode
        cmp #SP_N
        bcc @sp
        cmp #90                         ; the torch (90) and the lamp (91)
        beq @t
        cmp #91
        bne @ny
@t:     sbc #90-6                       ; (carry set by the compare)
        sta spparam
        lda #5
        sta spfam
        clc
        rts
@sp:    tax
        jsr PAGE6
        jsr SPLOADX
        jsr PAGE4
        lda spfam
        beq @ny
        clc
        rts
@ny:    ldx #<S_NYET
        ldy #>S_NYET
        jsr SAYLINE
        jsr ANYKEY
        sec
        rts
.pushseg
.segment "FOV"                          ; (a hero's turn: only in a fight)
; ---- hero fh's turn: what he chose (start_hero_turns -> dispatch_hero_action) ----
HACT:   lda #0
        sta fpv
        ldx fh
        lda cmd,x
        cmp #5
        bne :+
        lda cgrp,x                      ; (P)arty attack (impostor.s)
        jmp PATK
:       cmp #6
        bne :+
        jmp FORCED                      ; the forced action of the possessed / insane / impostors
:       cmp #1
        bne @n1
        lda cgrp,x                      ; attack
        jsr GROUPSLOT                   ; the group's slot now: carry set = it is gone
        bcs @r
        stx fgsel
        lda ploss                       ; MAST / HYIM cast by a foe: the party's blows are lost this round
        bne @r
        jmp HEROATK
@n1:    cmp #4
        bne @n4
        lda carg,x                      ; bard song
        sta ftune
        jsr HEROPTR
        jmp BARDSONG
@n4:    cmp #3
        bne :+
        jmp HUSE
:       cmp #2
        bne @r
        lda carg,x                      ; cast (casts_a_spell): announced, then paid for; too few points left: "but it fizzled!"
        tax
        jsr PAGE6
        jsr SPLOADX
        jsr PAGE4
        ldx fh
        jsr HEROPTR
        jsr CASTOPEN                    ; "<hero> casts a spell " (EA4 L63EF): the spell's own report goes on in the same sentence
        ldy #CH_SP_HI
        lda (pH),y
        bne @pay
        iny
        lda (pH),y
        cmp spcost
        bcs @pay
        ldx #<S_FIZZ                    ; "... casts a spell but it fizzled!"
        ldy #>S_FIZZ
        jsr APS6
        jmp BSHOW
@pay:   ldy #CH_SP_LO
        lda (pH),y
        sec
        sbc spcost
        sta (pH),y
        dey
        lda (pH),y
        sbc #0
        sta (pH),y
        jmp QRUN
@r:     rts
.pushseg
.segment "STRK"                         ; (bank 6: printed through COPY6)
S_FIZZ: .byte "but it fizzled!",0
.popseg
.popseg
; use an item (hero_cast_action, use_and_break_item): the charge is spent on the turn - used up (effect & $7F >= $30) or 1 in 64 broken - then its spell, no spell points
HUSE:   ldx fh
        jsr HEROPTR
        lda carg,x
        sta spdone
        asl
        clc
        adc #CH_INV+1
        tay
        lda (pH),y
        beq @r                          ; (no longer there)
        tax
        lda B4_EFFECT,x
        sta uef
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
@use:   jsr ULOOK
        bcs @r
        ldx fh
        jsr HEROPTR
        ldx #<S_CASTS
        ldy #>S_CASTS
        lda ucode
        cmp #SP_N
        bcc :+
        ldx #<S_MKLIGHT
        ldy #>S_MKLIGHT
:       jsr SAYHERO
        jmp QRUN
@r:     rts
.segment "FOV"
; which foe group to hit when there are several: lists them [a], [b], ... and asks; fgsel = the index
GROUPASK:
        jsr CLRP                        ; several groups: name them [a], [b], ..., then ask
        lda #0
        sta gb
@l:     jsr BSTART
        lda #'['
        sta tmp3
        jsr APCH
        lda gb
        clc
        adc #'a'
        sta tmp3
        jsr APCH
        lda #']'
        sta tmp3
        jsr APCH
        lda #' '
        sta tmp3
        jsr APCH
        ldx gb
        lda GCNT,x
        jsr APNUM
        lda #' '
        sta tmp3
        jsr APCH
        ldx gb
        lda GMON,x
        sta iid
        lda GCNT,x
        ldy #1
        cmp #1
        bne @p
        ldy #0
@p:     sty tmp4
        jsr APNAME
        jsr BSHOW
        inc gb
        jsr NGROUPS
        cmp gb
        bne @l
        jsr NEWLINE
        jsr BSTART
        ldx #<S_WHICH
        ldy #>S_WHICH
        jsr APS6
        jsr BSHOW
@g:     jsr GETKEY
        and #$DF
        sec
        sbc #'A'
        cmp #4
        bcs @g
        sta fgsel
        jsr NGROUPS
        cmp fgsel
        beq @g
        bcc @g
        rts
; z clear if hero fh has spell points left
HASSP:  ldx fh
        jsr HEROPTR
        ldy #CH_SP_HI
        lda (pH),y
        iny
        ora (pH),y
        rts
; a = number of foe groups still standing (groups are kept squeezed to the front)
NGROUPS:ldx #0
@n:     lda GCNT,x
        beq @e
        inx
        cpx #4
        bne @n
@e:     txa
        rts
.pushseg
.segment "STRA"                         ; (ANDY &8400: printed through COPY6)
S_OPTS: .byte " has these options this battle round:",0
.popseg
.pushseg
.segment "STRA"                         ; (ANDY &8400: printed through COPY6)
S_OPTA: .byte "(A)ttack foes",0
.popseg
.pushseg
.segment "STRA"                         ; (ANDY &8400: printed through COPY6)
S_OPTD: .byte "(D)efend",0
.popseg
.pushseg
.segment "STRA"                         ; (ANDY &8400: printed through COPY6)
S_OPTP: .byte "(P)arty attack",0
.popseg
.pushseg
.segment "STRA"                         ; (ANDY &8400: printed through COPY6)
S_OPTC: .byte "(C)ast a spell",0
.popseg
.pushseg
.segment "STRA"                         ; (ANDY &8400: printed through COPY6)
S_OPTU: .byte "(U)se an item",0
.popseg
.pushseg
.segment "STRA"                         ; (ANDY &8400: printed through COPY6)
S_OPTB: .byte "(B)ard song",0
.popseg
.pushseg
.segment "STRA"                         ; (ANDY &8400: printed through COPY6)
S_OPTH: .byte "(H)ide in shadows",0             ; (C64 $853A)
.popseg
.pushseg
.segment "STRA"                         ; (ANDY &8400: printed through COPY6)
S_SEL:  .byte "Select an option.",0
.popseg
.pushseg
.segment "STRA"                         ; (ANDY &8400: printed through COPY6)
S_WHICH:.byte "Attack which group?",0
.popseg
.pushseg
.segment "BSSF"                         ; (after the fight overlay: the fight overlay's variables, cleared when it comes in - ovl.s OVLIN)
fgsel:  .res 1
.popseg

; ---- a hero attacks (calc_attack_damage).  fh = slot ----
; ---- bard songs (play_song / process_bard_song; what each tune does is from the manual, the strength from the Z80: DAYPART_DMG_SCALE[daypart] = 1,1,2,2,2,3,3,4) ----
; As the C64 (EA4 $604D, user's decision 2026-11-18): the effects last the rest of the FIGHT and stack (cleared only when a fight starts):  1 Falkentyne's Fury: + damage to
; every melee blow of the party ($41);  2 The Seeker's Ballad: the party hits more easily ($40);  3 Wayland's Watch: nothing (the C64 adds to L8328, which nothing reads; the Z80-based
; port used to lower the foes' damage);  4 Badh'r Kilnfest: heals the party at once;  5 The Traveller's Tune: the party's armour class + strength ($6D);  6 Lucklaran: the party's
; defence bonus + 2 ($83 = defbon: the heroes' saving-throw rating, shared with ANMA).
.pushseg
.segment "BSSF"                         ; (after the fight overlay: the fight overlay's variables, cleared when it comes in - ovl.s OVLIN)
songdmg: .res 1
songhit: .res 1
songac:  .res 1
ftune:   .res 1                        ; the tune being played (0..5)
.popseg
.pushseg
.segment "STRA"                         ; (ANDY &8400: printed through COPY6)
S_PLAYS: .byte " plays a tune...",0
.popseg
; (BARDOK, SONGSCALE: song.s, resident - the travel songs use them too)
; (B)ard song at command time (battle_play_tune): only the tune.  a = 0..5, carry set = not a tune (the menu again)
BARDASK:jsr CLRP
        lda #1
        jsr PMAIN                       ; "Play tune"
        lda #$44
        jsr PMAIN                       ; "(1-6)"
        jsr GETKEY
        sec
        sbc #'1'
        cmp #6
        rts
.pushseg
.segment "STRA"                         ; (ANDY &8400: printed through COPY6)
S_LOST: .byte " lost his voice!",0
.popseg
; the song on the Bard's turn (process_bard_song): ftune, pH = the Bard.  A magical instrument (effect 5) sings for free, any other uses one of his songs; none left: "lost his voice!"
BARDSONG:
        lda #5
        jsr EQUIPPED
        bne @free
        ldy #CH_BARD
        lda (pH),y
        bne @use
        ldx #<S_LOST
        ldy #>S_LOST
        jmp SAYHERO6
@use:   sec
        sbc #1
        sta (pH),y
@free:  jsr BSTART
        jsr APHERO
        ldx #<S_PLAYS
        ldy #>S_PLAYS
        jsr APS6
        jsr BSHOW
        lda ftune                       ; the tune's combat version; the fight waits for it (EA4 $6041 / $6049)
        jsr MCOMBAT
        ldx c_copy
        lda SONGSCALE,x
        sta tmp3
        ldx ftune
        bne @t1
        clc
        lda songdmg
        adc tmp3
        sta songdmg
        clc
        rts
@t1:    dex
        bne @t2
        clc
        lda songhit
        adc tmp3
        sta songhit
        clc
        rts
@t2:    dex
        bne @t3
        clc                             ; Wayland's Watch: no effect (C64)
        rts
@t3:    dex
        bne @t4
@heal:  lda tmp3                        ; Badh'r Kilnfest: regenerate_hp_sp, as many times as the strength
        pha
        ldx #$30
        jsr REGENALL
        pla
        sta tmp3
        dec tmp3
        bne @heal
        clc
        rts
@t4:    dex
        bne @t5
        clc
        lda songac
        adc tmp3
        sta songac
@done:  clc
        rts
@t5:    lda defbon                      ; Lucklaran: + 2 to the party's defence bonus (C64 EA4 $60AC: $83 += 2, no cap)
        clc
        adc #2
        sta defbon
        clc
        rts
@no:    sec
        rts

HEROATK:
        ldx fh
        jsr HEROPTR
        lda fgsel
        sta ftg                         ; the group chosen at the prompt
        lda #0
        sta fwep
        sta fbon
        ; strength bonus: St = high byte of CH_PARAMS >> 3, only above 15
        ldy #CH_PARAMS
        lda (pH),y
        lsr
        lsr
        lsr
        sec
        sbc #15
        bcs :+
        lda #0
:       sta fbon
        ; equipped weapon (an item of type 1 with state 1)
        ldx #0
@i:     txa
        asl
        clc
        adc #CH_INV
        tay
        lda (pH),y
        cmp #1
        bne @ni
        iny
        lda (pH),y
        beq @ni
        tay
        lda B4_SPEC,y
        and #$0F
        cmp #1
        bne @ni
        sty fwep
        bne @haveweapon
@ni:    inx
        cpx #8
        bne @i
        beq @armour
@haveweapon:
        ldy fwep                        ; weapon bonus (high nibble of WEAPON_BONUS) adds to the damage bonus
        lda B4_WBONUS,y
        lsr
        lsr
        lsr
        lsr
        clc
        adc fbon
        sta fbon
@armour:
        ; target number = armour class of the front group's monster - weapon bonus - class bonus (floor 0), at most 21
        jsr TGTAC                       ; (impostor.s) the AC of the TARGET group's monster (lower by FRFO, higher by its own PHBL ...) - or of a party member ((P)arty attack)
        sta ftgt
        lda fwep
        beq @cls
        tay
        lda B4_WBONUS,y
        lsr
        lsr
        lsr
        lsr
        sta tmp3
        lda ftgt
        sec
        sbc tmp3
        bcs :+
        lda #0
:       sta ftgt
@cls:   ldy #CH_CLASS
        lda (pH),y
        cmp #11
        bcc :+
        lda #0
:       tay
        lda B4_CHIT,y
        sta tmp3
        lda ftgt
        sec
        sbc tmp3
        bcs :+
        lda #0
:       cmp #$15
        bcc :+
        lda #$15
:       sta ftgt
        lda ftgt                        ; The Seeker's Ballad: an easier hit
        sec
        sbc songhit
        bcs :+
        lda #0
:       clc                             ; a foe's FEAR / CURS: a harder hit (the C64's $DF, EA4 $5948; at most 21)
        adc pcurse
        cmp #$15
        bcc :+
        lda #$15
:       sta ftgt
        lda fbon                        ; Falkentyne's Fury: more damage on every blow (this round's, and a travel song's for the whole fight)
        clc
        adc songdmg
        clc
        adc tsdmg
        ldx fh
        adc hatk,x                      ; (BASK, WROV, OGST add to the damage too)
        sta fbon
        ; roll: 2 x rnd(0..7) + 3
        jsr RND
        and #7
        sta tmp3
        jsr RND
        and #7
        clc
        adc tmp3
        adc #3
        ldx fh                          ; BASK, WROV, OGST
        clc
        adc hatk,x
        bcc :+
        lda #$FF
:       cmp ftgt
        bcs @hit
        jsr HHEAD                       ; a miss: "<hero> swings at a <foe>, but misses!" (EA4 $4BD2)
        lda #CT_MISSES
        jsr APC
        jmp BSHOW
@hit:   jsr HHEAD
        ldy #CH_ATT_ROUND               ; "hits <n> times" for more than one blow (EA4 $4BDC)
        lda (pH),y
        sta ftimes
        ; damage: blows = CH_ATT_ROUND + 1, each (dice + 1) dice of (rnd & mask) + 1, plus the bonus
        ldy fwep
        lda B4_WDAM,y
        pha
        lsr
        lsr
        lsr
        lsr
        lsr
        tax
        lda B4_DICE,x
        sta fmask
        pla
        and #$1F
        clc
        adc #1
        sta fdice
        ldy #CH_ATT_ROUND
        lda (pH),y
        clc
        adc #1
        sta fblow
        lda #0
        sta fdl
        sta fdh
@blow:  lda fdice
        sta tmp3
        lda #0
        sta ysave
@die:   jsr RND
        and fmask
        sec                             ; + 1
        adc fdl
        sta fdl
        bcc :+
        inc fdh
:       dec tmp3
        bne @die
        lda fdl                         ; + the bonus
        clc
        adc fbon
        sta fdl
        bcc :+
        inc fdh
:       dec fblow
        bne @blow
        ldx fh                          ; VOPL, MAGA: extra d8 dice, once per attack (C64 EA4 $5A19)
        ldy hdice,x
        beq @nodice
@xd:    sty ysave
        jsr RND
        and #7
        sec
        adc fdl
        sta fdl
        bcc :+
        inc fdh
:       ldy ysave
        dey
        bne @xd
@nodice:jsr CURSDMG                     ; (foespell.s: a foe's FEAR / CURS takes off damage, EA4 $5A37)
        jmp DMGOUT                      ; (impostor.s: APPLYDMG, or a party member's hit points)

; "<hero> swings at <target>" - "chops at" without a weapon (EA4 $4BB2: L5A6E finds no equipped item of type 1)
HHEAD:  lda #CT_VERB0
        ldx fwep
        bne :+
        lda #CT_CHOPS
:       jmp BLOWHEAD
; apply fdl/fdh to the first standing member of group ftg (the line so far: "<attacker><verb> a <foe>" or "<caster> casts a spell at a <foe>")
APPLYDMG:
        jsr GROUPHP                     ; pQ -> hit points of the group
        ldy #0
        lda fdh
        bne @kill                       ; 256 or more kills outright
        lda (pQ),y
        cmp fdl
        beq @kill
        bcc @kill
        sec                             ; wounded
        sbc fdl
        sta (pQ),y
        lda #0
        sta fc8
        clc
        jmp DMGTAIL
@kill:  lda #0
        sta (pQ),y
        sta fc8
        jsr KILLONE
        sec                             ; ", killing it!"
        jsr DMGTAIL
        jmp COMPACT
; append the singular name of the front group's monster
; pQ = GHP + 100 * ftg
GROUPHP:ldx ftg
        lda #<GHP
        clc
        adc G100LO,x
        sta pQ
        lda #>GHP
        adc G100HI,x
        sta pQ+1
        rts
; one member of group ftg has died: its slot takes the last member's hit points, the count drops, the kill is tallied
KILLONE:ldx ftg
        lda GCNT,x
        sec
        sbc #1
        tay                             ; index of the last member
        sta GCNT,x
        lda (pQ),y                      ; (pQ from GROUPHP)
        pha
        lda #0
        sta (pQ),y
        pla
        ldy #0
        sta (pQ),y                      ; the front slot now holds the last member (or 0 if it was the last)
        ldx ftg
        lda GMON,x
        sta fkid,x
        inc fkill,x
        rts
; squeeze empty groups out of the lists (GCNT, GMON, hit points, kill tallies move down)
COMPACT:
        ldx #0
@g:     lda GCNT,x
        bne @nx
        lda GCNT+1,x
        beq @nx
        stx tmp3                        ; move group x+1 down into x
        jsr MOVEGROUP
        ldx #0
        jmp @g
@nx:    inx
        cpx #3
        bne @g
        rts
MOVEGROUP:
        ldx tmp3
        lda GCNT+1,x
        sta GCNT,x
        lda #0
        sta GCNT+1,x
        lda GMON+1,x
        sta GMON,x
        lda gskip+1,x
        sta gskip,x
        lda gpend+1,x
        sta gpend,x
        lda gdmg+1,x
        sta gdmg,x
        lda gacm+1,x
        sta gacm,x
        lda #0
        sta gskip+1,x
        sta gpend+1,x
        sta gdmg+1,x
        sta gacm+1,x
        lda fkill+1,x
        sta fkill,x
        lda #0
        sta fkill+1,x
        lda fkid+1,x
        sta fkid,x
        lda gorig+1,x
        sta gorig,x
        lda #$FF
        sta gorig+1,x
        jsr FMOVEX                      ; (foespell.s: the illusion flag and the group's own armour bonus move too)
        ldx tmp3
        lda G100LO,x
        clc
        adc #<GHP
        sta pQ
        lda G100HI,x
        adc #>GHP
        sta pQ+1
        lda G100LO+1,x
        clc
        adc #<GHP
        sta pS
        lda G100HI+1,x
        adc #>GHP
        sta pS+1
        ldy #0
@c:     lda (pS),y
        sta (pQ),y
        lda #0
        sta (pS),y
        iny
        cpy #100
        bne @c
        rts

; ---- a group strikes back (calc_enemy_attack): each member picks a living hero; roll = rnd7 + rnd7 + 2 + strength/2 against the hero's AC (cap 21) ----
FOEATK: ldx ftg
        lda GMON,x
        tay
        lda B4_MSPEC,y
        sta fpick                       ; the attack spec
        ldx ftg
        lda GCNT,x
        sta fcnt                        ; members still to attack
        lda #0
        sta fmel
@m:     jsr FOEAI                       ; each member rolls one of its monster's four AI bytes (foespell.s): 0 = it attacks, $FF = nothing, else a spell
        beq @melee
        cmp #$FF
        bne :+
        jmp @next
:       jsr FOESPELL
        jmp @pace
@melee: inc fmel
        jsr PICKHERO                    ; hb = target slot, carry set = nobody left
        bcc @t
        jmp @done
@t:     jsr FHEAD                       ; "A <foe> <verb> <hero>" (EA4 L4DEF), the effect (fc8), him / it
        ldy #CH_AC
        lda (pH),y
        bpl :+
        lda #0                          ; negative armour class counts as 0
:       clc                             ; The Traveller's Tune on the road (song.s tsac: part of the C64's armour class, $25)
        adc tsac
        clc                             ; The Traveller's Tune: armour class is a TARGET NUMBER the foe's roll must reach (armour adds to it, calc_ac_worker), so the tune ADDS.
        adc songac                      ; (This port subtracted it until 2026-11-17: the tune made the foes hit more often.)
        bcc :+
        lda #$FF
:       clc                             ; spells: the party's and this hero's own bonus for the fight
        adc spac
        bcc :+
        lda #$FF
:       ldx hb
        clc
        adc hac,x
        bcc :+
        lda #$FF
:       sec                             ; a foe's FRFO: the party's armour class lower (the C64's $3F, EA4 $42D2; not below 0)
        sbc pfrfo
        bcs :+
        lda #0
:       ldx ftg                         ; FEAR / CURS: the group's attacks are less likely to hit (its armour class modifier is added)
        clc
        adc gacm,x
        bcc :+
        lda #$FF
:       cmp #$15
        bcc :+
        lda #$15
:       sta tmp3
        jsr RND
        and #7
        sta fa
        jsr RND
        and #7
        clc
        adc fa
        adc #2
        sta fa
        lda fpick
        and #$1F
        lsr
        clc
        adc fa
        ldx ftg                         ; the group's own BASK / WROV / OGST
        clc
        adc gatk,x
        bcc :+
        lda #$FF
:       cmp tmp3
        bcs :+
        lda #CT_MISSES                  ; "..., but misses!"
        jsr APC
        jsr BSHOW
        jmp @pace
:
        lda fpick                       ; damage: (strength + 1) dice of rnd(0..3) + 1
        and #$1F
        clc
        adc #1
        sta fa
        lda #0
        sta fdl
        sta fdh
@d:     jsr RND
        and #3
        sec
        adc fdl
        sta fdl
        bcc :+
        inc fdh
:       dec fa
        bne @d
        jsr HURTHERO                    ; hb = hero, fdl/fdh = damage
        ldy #CH_STATUS                  ; dead: ", killing him!"; else its effect (FOEFX)
        lda (pH),y
        cmp #3
        bne :+
        lda #0
        sta fc8
        sec
        bcs @tl
:       jsr FOEFX
@tl:    jsr DMGTAIL
@pace:  jsr PACE                        ; (the C64 pauses after every member's action: EA4 $4EB6)
@next:  dec fcnt
        beq @done
        jmp @m
@done:  rts
; "A <foe> <verb> <hero>" for the blow of group ftg's member at hb: pH = the hero, fgen, fc8 = the monster's effect (its spec's top three bits, EA4 $5B1D)
FHEAD:  ldx hb
        jsr HEROPTR
        jsr BSTART
        lda #CT_CAP_A
        jsr APC
        ldx ftg
        lda GMON,x
        sta iid
        lda #0
        sta tmp4
        jsr APNAME
        lda iid
        jsr APVERBM
        jsr APHERO
        lda #8
        sta fgen
        lda hb
        bne :+
        ldy #CH_MID                     ; (the ally: "him" or "it" by its monster)
        lda (pH),y
        jsr MGEN
:       lda fpick
        lsr
        lsr
        lsr
        lsr
        lsr
        sta fc8
        rts
; a random living hero (slot in hb); carry set if there is none
.segment "CODE2"                        ; (resident since 2026-11-19: the dungeon traps pick one hero outside a fight)
; ---- the monsters' choice of a party member (C64 EA4 L5BFC, also the traps' through $088D; L5C5E = PICKANY).  A random slot (rnd and the mask: 3 = the ally
; and heroes 1-3, the front; PICKANY makes it 7 until the next successful pick), then the slots in turn - after slot 3 (or 6) comes slot 0 - for 7 tries in all.
; A slot is taken if it holds someone, is not hidden (H)ide in shadows), not dead or stoned (status 3 / 4) and, for the ally, not hostile (CH_AHOST; the C64 also
; skips an illusion ally the foes have seen through, $89 - the port's monsters never cast DISB).  hb = the slot, carry clear; carry set = nobody (the C64 then
; takes hero 1) ----
; a foe's spell picks its hero with the front pick (C64 L5BFC, $4DC0); the hostile ally's with any slot (L4A76: L5C5E) - foespell.s
FPICK:  lda fally
        beq PICKHERO
        bne PICKANY
pmask:  .byte 3
PICKANY:lda #7
        sta pmask
PICKHERO:
        lda #7
        sta ptries
        jsr RND
        and pmask
        tax
        cmp #7
        beq @nx
@t:     stx hb
        jsr HEROPTR
        ldy #0
        lda (pH),y
        beq @nx
        cpx #0
        bne @h
        ldy #$10                        ; (impostor.s CH_AHOST)
        lda (pH),y
        bne @nx
@h:     lda fhide,x
        bne @nx
        ldy #CH_STATUS
        lda (pH),y
        cmp #3
        beq @nx
        cmp #4
        beq @nx
        lda #3
        sta pmask
        clc
        rts
@nx:    inx
        dec ptries
        beq @no
        cpx #4
        beq @w
        cpx #7
        bcc @t
@w:     ldx #0
        beq @t
@no:    sec
        rts
; (H)ide in shadows (C64 EA4 $5376, command 5 - offered to Rogues, class 5, L5182): decided at once, nothing happens on the hero's turn.  Hidden if he carries an
; item with effect 6 (L72A9: any state), else if a random byte is below his hiding skill (+$46).  The monsters do not pick a hidden hero (PICKHERO); the flags
; are cleared when the round's commands are entered again (L50EF) and after a victory (L5C91) ----
ROGUE:  ldx fh                           ; z set = hero fh is a Rogue (class 5)
        jsr HEROPTR
        ldy #CH_CLASS
        lda (pH),y
        cmp #5
        rts
HIDE:   ldx fh
        lda #0
        sta fhide,x
        jsr HEROPTR
        ldy #CH_INV+1
@i:     lda (pH),y
        tax
        lda B4_EFFECT,x
        cmp #6
        beq @y
        iny
        iny
        cpy #CH_INV+16
        bcc @i
        jsr RND
        ldy #CH_HIDE
        cmp (pH),y
        bcs @r
@y:     ldx fh
        lda #1
        sta fhide,x
@r:     rts
.pushseg
.segment "BSSC"                         ; (variables in free RAM, cleared by INIT: mid.s CLRBSS)
fhide:  .res 7                          ; per slot: hidden this round (C64 L8316)
ptries: .res 1
.popseg
.segment "CODE2"
; hero hb takes fdl/fdh damage; at 0 hit points the hero is dead
HURTHERO:
        ldx hb
        jsr HEROPTR
        ldy #CH_COND_HI
        lda fdh
        bne @dead
        lda (pH),y                      ; current hit points (16 bit: hi at CH_COND_HI)
        bne @sub
        iny
        lda (pH),y
        cmp fdl
        beq @dead
        bcc @dead
        sec
        sbc fdl
        sta (pH),y
        rts
@sub:   iny
        lda (pH),y
        sec
        sbc fdl
        sta (pH),y
        dey
        lda (pH),y
        sbc #0
        sta (pH),y
        rts
@dead:  ldy #CH_COND_HI
        lda #0
        sta (pH),y
        iny
        sta (pH),y
        ldy #CH_HOST                    ; (EA4 L5680: death ends a hostility too)
        sta (pH),y
        ldy #CH_STATUS
        lda #3
        sta (pH),y
        jmp HDIES
S_TREAS: .byte "Treasure!",0
.segment "FOV"
; ---- victory: spoils (enemies_killed + award_experience), pooled and shared by the living heroes ----
VICTORY:
        jsr CLRP
        ldx #6                          ; (nobody hidden any more: C64 L5C91)
        lda #0
@hz:    sta fhide,x
        dex
        bpl @hz
        sta chestf
        sta itemn
        lda farea
        beq :+
        jsr CHEST                       ; an area fight: the chest first (a trap still set / the chest left = no gold, no items)
        jsr CLRP
:       lda #$19                        ; collect_loot: the picture PIC_GRAVE and the caption "Treasure!" (the Z80 text id $92, lost from the dump)
        jsr SHOW_PIC
        lda #<S_TREAS
        sta pS
        lda #>S_TREAS
        sta pS+1
        jsr NAMETXT
        jsr CLRP
        ldx #3
@g:     stx ftg
        lda fkill,x
        beq @nx
        lda fkid,x
        tay
        lda B4_XPM,y
        sta tn
        lda #0
        sta t2
        cpy #$10                        ; ids >= $10 are worth 256 times as much
        bcc @xp
        lda tn
        sta t2
        lda #0
        sta tn
@xp:    ldx ftg
        lda fkill,x
        sta tmp3
@add:   jsr RND                         ; 1 kill in 8 may drop an item
        and #7
        bne :+
        inc itemn
:       lda fxl
        clc
        adc tn
        sta fxl
        lda fxh
        adc t2
        sta fxh
        bcc :+
        lda #$FF                        ; (saturate)
        sta fxl
        sta fxh
:       dec tmp3
        bne @add
        jsr PURSE
@nx:    ldx ftg
        dex
        bpl @g
        lda fgh                         ; a victory is always worth at least 14 gold
        bne :+
        lda fgl
        cmp #14
        bcs :+
        lda #14
        sta fgl
:       ; share by the living heroes
        lda #0
        sta fhn
        ldx #1
@c:     stx fh
        jsr CANACT
        bcs @cn
        inc fhn
@cn:    ldx fh
        inx
        cpx #7
        bne @c
        lda fhn
        bne :+
        inc fhn
:       ; per head: pool / n (repeated subtraction)
        lda #0
        sta fdl
        sta fdh
@dx:    lda fxh
        bne @dsub
        lda fxl
        cmp fhn
        bcc @dxe
@dsub:  lda fxl
        sec
        sbc fhn
        sta fxl
        lda fxh
        sbc #0
        sta fxh
        inc fdl
        bne @dx
        inc fdh
        jmp @dx
@dxe:   lda fdl
        ora fdh
        bne :+
        inc fdl                         ; at least 1
:       lda fdl
        pha
        lda fdh
        pha
        jsr PURSEDIV
        ; message
        jsr BSTART
        ldx #<S_EACH
        ldy #>S_EACH
        jsr APS6
        pla
        sta fdh
        pla
        sta fdl
        jsr APN16
        ldx #<S_XP
        ldy #>S_XP
        jsr APS6
        lda gsh
        sta fdl
        lda gsh+1
        sta fdh
        jsr APN16
        ldx #<S_GOLD
        ldy #>S_GOLD
        jsr APS6
        jsr BSHOW
        jsr ITEMDROP
        ; award: experience (BCD, 12 digits at CH_EXP) and gold (CH_GOLD) to each living hero
        ldx #1
@a:     stx fh
        jsr CANACT
        bcs @an
        ldx fh
        jsr HEROPTR
        jsr GIVEXP
@an:    ldx fh
        inx
        cpx #7
        bne @a
        jsr ANYKEY
        jmp ROSTER
gsh:    .word 0
; one purse for the group (gold = (rnd & hi mask) * 256 + (rnd & lo mask), the masks by daypart)
PURSE:  lda chestf
        beq :+
        rts                             ; the chest was left or its trap not dealt with: no gold
:       ldx c_copy
        jsr RND
        and B4_GOLDLO,x
        sta fa
        ldx c_copy
        jsr RND
        and B4_GOLDHI,x
        sta tmp3
        lda fa
        ora tmp3
        bne :+
        lda #7                          ; (a purse is never empty)
        sta fa
:       lda fgl
        clc
        adc fa
        sta fgl
        lda fgh
        adc tmp3
        sta fgh
        rts
; gold per head = pool / living heroes -> gsh
PURSEDIV:
        lda fgl
        sta tmp3
        lda fgh
        sta tmp4
        lda #0
        sta gsh
        sta gsh+1
@l:     lda tmp4
        bne @s
        lda tmp3
        cmp fhn
        bcc @e
@s:     lda tmp3
        sec
        sbc fhn
        sta tmp3
        lda tmp4
        sbc #0
        sta tmp4
        inc gsh
        bne @l
        inc gsh+1
        jmp @l
@e:     rts
; add fdl/fdh experience and gsh gold to the hero at pH (the digit strings are 12 BCD digits, one per byte)
GIVEXP: lda fdl
        sta tn
        lda fdh
        sta t2
        jsr PNUM
        ldx #4
        ldy #CH_EXP+11
        jsr ADDDIG
        lda gsh
        sta tn
        lda gsh+1
        sta t2
        jsr PNUM
        ldx #4
        ldy #CH_GOLD+11
        jmp ADDDIG
; add the five ASCII digits of DBUF to the digit bytes ending at (pH),y, carrying up through all 12
ADDDIG: lda #0
        sta tmp3                        ; carry
        stx cnt                         ; x = index of the last DBUF digit
@l:     lda (pH),y
        clc
        adc tmp3
        sta tmp4
        lda #0
        sta tmp3
        ldx cnt
        bmi @nodig
        lda DBUF,x
        sec
        sbc #'0'
        clc
        adc tmp4
        sta tmp4
        dec cnt
@nodig: lda tmp4
        cmp #10
        bcc @ok
        sbc #10
        inc tmp3
@ok:    sta (pH),y
        dey
        tya
        sec
        sbc #CH_EXP-1
        cmp #12
        bcs @l
        rts

; ---- defeat ("Oh dear! Your gang hath ceased to be..."): the party is put back on its feet at the start ----
; DEFEAT (the party is lost): walk.s, resident
.pushseg
.segment "STRA"                         ; (ANDY &8400: printed through COPY6)
S_PTS:   .byte " point",0
.popseg
.pushseg
.segment "STRA"                         ; (ANDY &8400: printed through COPY6)
S_OFDMG: .byte " of damage",0
.popseg
; " point(s) of damage." for the number in fdl/fdh (the C64's " point/\s\ of damage": no "s" for 1, EA4 $86E7)
APPTS:  ldx #<S_PTS
        ldy #>S_PTS
        jsr APS6
        lda fdh
        bne @s
        lda fdl
        cmp #1
        beq @o
@s:     lda #'s'
        jsr APCH
@o:     ldx #<S_OFDMG
        ldy #>S_OFDMG
        jmp APS6
.pushseg
.segment "STRA"                         ; (ANDY &8400: printed through COPY6)
S_EACH:  .byte "Each character receives ",0
.popseg
.pushseg
.segment "STRA"                         ; (ANDY &8400: printed through COPY6)
S_XP:    .byte " experience points and ",0
.popseg
.pushseg
.segment "STRA"                         ; (ANDY &8400: printed through COPY6)
S_GOLD:  .byte " pieces of gold.",0
.popseg
; test entry (tools/fight_test.py, fight_sheet.py): the roster first, as on the street, then the fight
FIGHTDEMO:
        jsr ROSTER
        jsr FIGHT_O
        rts
