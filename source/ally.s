; The ally (hero slot 0 of the party records, HEROES): one creature that fights on the party's side.  Sources so far: a wandering creature that is allowed to join (wander.s).
; Rules (Z80 combat_foes / select_random_hero / post_combat_cleanup / build_creature_record, cross-checked in NOTES.md):
;  - the record is a hero-format record in slot 0: the monster's name, class $0A (a creature), the monster id in CH_RACE, hit points = one monster's roll (calc_monster_hp), AC = the monster's;
;  - it acts in the initiative order with the foe groups' speed formula (speed * 4 + 0..31); on its turn one of the monster's 4 AI bytes (MONST_MAGIC) is rolled: 0 = it attacks, $FF = nothing, any
;    other value is a spell, which this port cannot cast for a creature yet: it does nothing;
;  - it attacks like a monster: to hit = 2 x rnd(0..7) + 2 + strength / 2 against the target group's armour class, damage = (strength + 1) dice of rnd(1..4); the target is a random foe group;
;  - the foes may pick it as a target like any hero (a 1 in 7 chance each), and it is released when its hit points are gone (cleanup after every round).
; The record stays between fights until it dies; there is only one ally (a new one replaces the old).
; Record layout (the C64's ENEMY record at $CB00, EA4 $6C55): $11-$14 the four AI bytes, $15 the attack spec (strength in bits 0-4), $16 the monster id (0 for a canned ally), $17 the illusion flag,
; class $0A (a creature) or $0B (an illusion), AC at $3F, hit points as a hero's.  Canned allies (SUMMON_T in bank 6: Dummy, Joe the Sword, Thor) come from the summon spells; so do illusions
; (the wizards' WI** spells: the foes get a saving throw against them after every round and release the ally when they see through it).
.segment "FOV"
.pushseg
.segment "BSSF"                         ; (after the fight overlay: the fight overlay's variables, cleared when it comes in - ovl.s OVLIN)
aid:    .res 1
.popseg
; a = monster id: the ally record (slot 0) built for it
ALLYMAKE:
        sta aid
        ldx #0
        jsr HEROPTR
        lda #0
        ldy #$64
@c:     sta (pH),y
        dey
        bpl @c
        jsr BSTART                      ; the name: the monster's singular name, at most 14 letters
        lda aid
        sta iid
        lda #0
        sta tmp4
        jsr APNAME
        ldy #0
@n:     cpy ep
        bcs @nd
        cpy #14
        bcs @nd
        lda ENCBUF,y
        sta (pH),y
        iny
        bne @n
@nd:    ldy #CH_MID
        lda aid
        sta (pH),y
        ldy aid
        lda B4_MSPEC,y
        ldy #CH_SPEC
        sta (pH),y
        lda aid                         ; the AI bytes: MONST_MAGIC[4 * id + 2 .. + 5] (what the C64 reads: EA4 $6135 copies the 5 bytes from $7FDB + 4 * id into the record, the last 4 are the AI bytes)
        asl
        asl
        sta pS
        lda #0
        rol
        sta pS+1
        lda pS
        clc
        adc #<(MMAGIC+2)
        sta pS
        lda pS+1
        adc #>(MMAGIC+2)
        sta pS+1
        jsr PAGE6
        ldy #3
@ai:    lda (pS),y
        sty tmp3
        tax
        ldy #CH_AI
        tya
        clc
        adc tmp3
        tay
        txa
        sta (pH),y
        ldy tmp3
        dey
        bpl @ai
        jsr PAGE4
        ldy #CH_CLASS
        lda #$0A
        sta (pH),y
        lda aid                         ; hit points: flat base + (rnd & spread mask), as the encounter generator rolls them
        tay
        lda B4_MHPAC,y
        lsr
        lsr
        lsr
        lsr
        sta tmp3
        lda B4_MENC,y
        lsr
        lsr
        lsr
        lsr
        tax
        lda B4_RNGMASK,x
        sta stk
        jsr RND
        and stk
        clc
        adc tmp3
        bcc :+
        lda #$FF
:       ldy #CH_COND_LO
        sta (pH),y
        ldy #CH_HITS_LO
        sta (pH),y
        ldy aid
        lda B4_MHPAC,y
        and #$0F                        ; armour class (the Z80 keeps one more bit of the byte: not reproduced)
        ldy #CH_AC
        sta (pH),y
        rts

; the ally is gone (dead, or never there): wipe the record
ALLYCLEAR:
        ldx #0
        jsr HEROPTR
        lda #0
        ldy #$64
@c:     sta (pH),y
        dey
        bpl @c
        rts
; after a round: a dead or stoned ally, or one without hit points, is released (post_combat_cleanup)
ALLYCHECK:
        ldx #0
        jsr HEROPTR
        ldy #0
        lda (pH),y
        beq @r
        ldx #0
        jsr CANHIT
        bcc @r
        jmp ALLYCLEAR
@r:     rts

; the ally's turn: 
ALLYATK:
        ldx #0
        jsr CANACT
        bcc :+
        rts
:       jsr RND                         ; which of its four AI bytes (in its record)
        and #3
        clc
        adc #CH_AI
        tay
        lda (pH),y
        beq :+
        cmp #$FF                        ; nothing; a breath ($4F..$59: impostor.s ALLYBREATH, EA4 L4AC5); else a spell (ALLYCAST, EA4 $4A5D)
        beq @nr
        cmp #$4F
        bcc @sp
        jmp ALLYBREATH
@sp:    jmp ALLYCAST
@nr:    rts
:       jsr ALLYHOST                    ; (impostor.s) turned hostile by the party's blow: at a random party member
        bcs @tg
        ldy #12                         ; a random foe group that still has members
@g:     sty ysave
        jsr RND
        and #3
        tax
        lda GCNT,x
        bne @got
        ldy ysave
        dey
        bne @g
        ldx #0
@f:     lda GCNT,x
        bne @got
        inx
        cpx #4
        bne @f
        rts
@got:   stx ftg
@tg:    ldx #0
        jsr HEROPTR                     ; (pH = the ally: its name is the attacker's)
        ldy #CH_SPEC
        lda (pH),y
        and #$1F
        sta fpick                       ; strength
        jsr TGTAC                       ; target number: the group's armour class, or the party member's
        cmp #$15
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
        lsr
        clc
        adc fa
        cmp tmp3
        php
        jsr AHEAD                       ; "<ally> claws at <target>" - its monster's verbs (EA4 $4B8F)
        plp
        bcs @hit
        lda #CT_MISSES
        jsr APC
        jmp BSHOW
@hit:   lda fpick                       ; damage: (strength + 1) dice of rnd(1..4)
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
        jmp DMGOUT

AHEAD:  ldy #CH_MID
        lda (pH),y
        pha
        jsr BSTART
        jsr APHERO
        pla
        jsr APVERBM
        jmp APTGT
; a canned ally (the summon spells): a = template 0..2 (Dummy, Joe the Sword, Thor)
ALLYCANNED:
        sta aid
        ldx #0
        jsr HEROPTR
        lda #0
        ldy #$64
@c:     sta (pH),y
        dey
        bpl @c
        lda aid                         ; the template: 26 bytes at SUMMON_T + 26 * n
        asl
        tax
        lda #0
        sta pS+1
        lda aid
        asl
        asl
        asl
        sta pS                          ; 8n
        lda aid
        asl
        asl
        asl
        asl
        clc
        adc pS
        sta pS                          ; + 16n = 24n
        lda aid
        asl
        clc
        adc pS
        sta pS                          ; + 2n = 26n
        lda pS
        clc
        adc #<SUMMON_T
        sta pS
        lda #0
        adc #>SUMMON_T
        sta pS+1
        jsr PAGE6
        ldy #14                         ; the name
@n:     lda (pS),y
        sta (pH),y
        dey
        bpl @n
        ldx #0                          ; AI bytes +17..+20 -> $11..$14
@a:     txa
        clc
        adc #17
        tay
        lda (pS),y
        pha
        txa
        clc
        adc #CH_AI
        tay
        pla
        sta (pH),y
        inx
        cpx #4
        bne @a
        ldy #21
        lda (pS),y
        ldy #CH_SPEC
        sta (pH),y
        ldy #23                         ; AC
        lda (pS),y
        ldy #CH_AC
        sta (pH),y
        ldy #24                         ; hit points: (rnd & mask) + base, at most 255
        lda (pS),y
        sta stk
        ldy #25
        lda (pS),y
        sta tmp3
        jsr PAGE4
        jsr RND
        and stk
        clc
        adc tmp3
        bcc :+
        lda #$FF
:       ldy #CH_COND_LO
        sta (pH),y
        ldy #CH_HITS_LO
        sta (pH),y
        ldy #CH_CLASS
        lda #$0A
        sta (pH),y
        rts

; the foes' saving throw against an illusion (party_disbelieve): after a round, if the ally is an illusion, hero 1 acts against group 0 and the illusion holds only on a full effect; else
; "Your foes see through your illusion!" and the ally is released
ALLYDISB:
        ldx #0
        jsr HEROPTR
        ldy #0
        lda (pH),y
        beq @r
        ldy #CH_ILLUS
        lda (pH),y
        beq @r
        ldx #1
        jsr HEROPTR
        lda #0
        sta ftg
        jsr SAVE
        bcs @r                          ; the illusion holds
        jsr ALLYCLEAR
        jsr CLRP
        jsr BSTART
        ldx #<S_SEEN
        ldy #>S_SEEN
        jsr APS6
        jsr BSHOW
@r:     rts
.pushseg
.segment "STRA"                         ; (ANDY &8400: printed through COPY6)
S_SEEN: .byte "Your foes see through your illusion!",0
.popseg
