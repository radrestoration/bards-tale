; The wandering creature (the level's hook_gamecycle = handle_wandering_creature, Z80 levels/level_NN/code/*handle_wandering_creature.asm), dungeons only: while the party stands idle
; (no key for a while) a creature appears: its kind = (rnd & mask) + add by daypart (the encounter tables), picture and name, then (A)llow it to join (it becomes the ally, ally.s),
; (F)ight it - one foe of that kind - or (L)eave it in peace.  Resident stub: WANDER (ovl.s); the dungeon calls it through DWANDER.
.segment "FOV"
.pushseg
.segment "BSSF"                         ; (after the fight overlay: the fight overlay's variables, cleared when it comes in - ovl.s OVLIN)
wcid:    .res 1
.popseg
WANDER_O:
        ldx c_copy
        lda B4_DPADD,x
        cmp #$50                        ; (the original's quirk: an add value of $50 is taken as $51)
        bne :+
        clc
        adc #1
:       sta stk
        lda B4_DPMASK,x
        sta tmp3
        jsr RND
        and tmp3
        clc
        adc stk
        bne :+
        lda #1
:       sta wcid
        lda #0                          ; show the creature as the only group (picture and name)
        ldx #3
@z:     sta GCNT,x
        sta GMON,x
        dex
        bpl @z
        lda wcid
        sta GMON
        lda #1
        sta GCNT
        jsr ENCSCREEN
        jsr CLRP
        ldx #<S_WANDER                  ; (two strings in ANDY: COPY6's buffer holds 96 bytes)
        ldy #>S_WANDER
        jsr PS6
        ldx #<S_WAND2
        ldy #>S_WAND2
        jsr PS6
@k:     jsr GETKEY
        and #$DF
        cmp #'L'
        beq @leave
        cmp #'A'
        beq @join
        cmp #'F'
        bne @k
        lda wcid
        sta fforce
        jmp FIGHT_O
@join:  lda wcid                        ; (clean_ally_memory, calc_monster_hp, build_creature_record: the old ally is replaced)
        jsr ALLYMAKE
        jsr ROSTER                      ; the ally's row replaces the key legend now
        ldx #0                          ; (ROSTER leaves pH at the last hero: the message names the ally)
        jsr HEROPTR
        lda #0
        sta GCNT
        jsr CLRP
        jsr BSTART
        jsr APHERO
        ldx #<S_JOINS
        ldy #>S_JOINS
        jsr APS6
        jsr BSHOW
        jsr ANYKEY
        clc
        rts
@leave: lda #0
        sta GCNT
        clc
        rts
.pushseg
.segment "STRA"                         ; (ANDY &8400: printed through COPY6)
S_JOINS:.byte " joins your party!",0
.popseg
.pushseg
.segment "STRA"                         ; (ANDY: printed through COPY6)
S_WANDER:.byte "A wandering creature offers to join your party. You can",13,13,0
S_WAND2:.byte "(A)llow it to join",13,"(F)ight it",13,"(L)eave in peace",0
.popseg
